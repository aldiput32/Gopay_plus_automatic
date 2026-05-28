#!/usr/bin/env python3
"""
GoPay Plus Pengatur Utama — HTTP API
======================================
POST /subscribe  {"session_token": "eyJ...", "phone_number": "opsional, ganti nomor default"}
POST /otp        {"otp": "123456"}  → Kirim OTP manual (mode manual)
GET  /health

Mode OTP (config.json → otp.mode):
  - manual:   Tunggu POST /otp dari luar (input manual atau teruskan dari ADB)
  - sms_api:  Polling otomatis ke API platform SMS (contoh: HeroSMS) untuk dapat OTP
  - whatsapp: Panggil gRPC ke modul to_whatsapp untuk dapat OTP dari WhatsApp
"""
import json
import logging
import re
import sys
import time
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from pathlib import Path

import grpc

# Muat proto stubs
sys.path.insert(0, str(Path(__file__).parent / "plus_gopay_links"))
import payment_pb2
import payment_pb2_grpc

# ─── Konfigurasi ───
CONFIG_PATH = Path(__file__).parent / "config.json"

def load_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)

CFG = load_config()
GOPAY_CFG = CFG.get("gopay", {})
ORCH_CFG = CFG.get("orchestrator", {})
OTP_CFG = CFG.get("otp", {})

PAYMENT_ADDR = "127.0.0.1:50051"
HTTP_PORT = int(ORCH_CFG.get("port", 8800))
OTP_TIMEOUT = int(ORCH_CFG.get("otp_timeout", 90))
AUTH_TOKEN = ORCH_CFG.get("auth_token", "")
OTP_MODE = OTP_CFG.get("mode", "manual")  # manual | sms_api | whatsapp

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(Path(__file__).parent / "orchestrator.log"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("orchestrator")

# ═══════════════════════════════════════════════════════════
# Penyedia OTP (tiga mode)
# ═══════════════════════════════════════════════════════════

# ─── Mode Manual: Tunggu POST /otp dari luar ───
# Mendukung isolasi OTP per nomor telepon (cegah salah kirim saat banyak sekaligus)
_otp_lock = threading.Lock()
_otp_inbox = []  # [{"otp": "123456", "ts": unix, "phone": "opsional"}]
_otp_event = threading.Event()

def push_otp(otp_code: str, phone: str = ""):
    with _otp_lock:
        _otp_inbox.append({"otp": otp_code, "ts": int(time.time()), "phone": phone})
        while len(_otp_inbox) > 20:
            _otp_inbox.pop(0)
    _otp_event.set()

def _wait_manual_otp(issued_after: int, timeout: int, phone: str = "") -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with _otp_lock:
            for i, item in enumerate(_otp_inbox):
                if item["ts"] >= issued_after:
                    # Jika nomor ditentukan, cocokkan dulu; kalau tidak ambil yang terbaru
                    if phone and item.get("phone") and item["phone"] != phone:
                        continue
                    _otp_inbox.pop(i)
                    return item["otp"]
        _otp_event.clear()
        remaining = deadline - time.time()
        if remaining <= 0:
            break
        _otp_event.wait(timeout=min(remaining, 2.0))
    return ""


# ─── Mode SMS API: Polling platform SMS ───
def _wait_sms_api_otp(phone: str, issued_after: int, timeout: int) -> str:
    """Polling API platform SMS untuk dapat OTP.
    
    Implementasi umum: polling endpoint {base_url}/get_sms, ambil 6 digit angka.
    Beda platform tinggal ubah format URL dan parsing respons.
    
    Format API yang didukung:
      Request: GET {base_url}?action=get_sms&api_key={key}&phone={phone}
      Respons: teks/JSON apapun yang mengandung 6 digit angka
    
    Jika format platform kamu beda, edit pembentukan URL dan parsing respons di bawah.
    """
    import urllib.request, urllib.error
    
    sms_cfg = OTP_CFG.get("sms_api", {})
    api_key = sms_cfg.get("api_key", "")
    base_url = sms_cfg.get("base_url", "").rstrip("/")
    poll_interval = int(sms_cfg.get("poll_interval_sec", 3))
    
    if not api_key or not base_url:
        log.error("Konfigurasi sms_api tidak lengkap (kurang api_key atau base_url)")
        return ""
    
    deadline = time.time() + timeout
    log.info("SMS API: polling untuk phone=***%s timeout=%ds", phone[-4:], timeout)
    
    while time.time() < deadline:
        try:
            # ═══ Bentuk URL request ═══
            # Format umum (sesuaikan dengan platform kamu):
            url = f"{base_url}?action=get_sms&api_key={api_key}&phone={phone}&country=id"
            
            # Kirim request
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                body = resp.read().decode(errors="replace")
            
            # ═══ Parsing respons, ambil OTP 6 digit ═══
            # Coba parse JSON
            try:
                data = json.loads(body)
                # Nama field umum: sms, text, code, message, otp
                text = str(
                    data.get("sms") or data.get("text") or 
                    data.get("code") or data.get("message") or
                    data.get("otp") or body
                )
            except (json.JSONDecodeError, ValueError):
                text = body
            
            # Ambil 6 digit angka
            match = re.search(r"\b(\d{6})\b", text)
            if match:
                otp = match.group(1)
                log.info("SMS API: dapat OTP %s", otp)
                return otp
            
            # Belum dapat, tunggu putaran berikutnya
            # Respons umum "belum terima": WAITING, NO_SMS, kosong
            
        except urllib.error.HTTPError as e:
            if e.code == 404:
                pass  # Belum terima SMS, normal
            else:
                log.warning("SMS API HTTP %d", e.code)
        except Exception as e:
            log.warning("SMS API error: %s", e)
        
        time.sleep(poll_interval)
    
    log.warning("SMS API: timeout setelah %ds", timeout)
    return ""


# ─── Mode WhatsApp: gRPC ke to_whatsapp ───
def _wait_whatsapp_otp(issued_after: int, timeout: int) -> str:
    """Panggil modul to_whatsapp lewat gRPC (OtpService.WaitForOtp)."""
    wa_cfg = OTP_CFG.get("whatsapp", {})
    grpc_addr = wa_cfg.get("grpc_addr", "127.0.0.1:50056")
    
    try:
        # Muat OTP proto stubs secara dinamis
        otp_proto_dir = Path(__file__).parent / "to_whatsapp" / "proto"
        stub_dir = Path(__file__).parent / "_otp_stubs"
        stub_dir.mkdir(exist_ok=True)
        
        if not (stub_dir / "otp_pb2.py").exists():
            import subprocess
            subprocess.run([
                sys.executable, "-m", "grpc_tools.protoc",
                f"-I{otp_proto_dir}",
                f"--python_out={stub_dir}",
                f"--grpc_python_out={stub_dir}",
                str(otp_proto_dir / "otp.proto"),
            ], check=True)
        
        sys.path.insert(0, str(stub_dir))
        import otp_pb2
        import otp_pb2_grpc
        
        channel = grpc.insecure_channel(grpc_addr)
        stub = otp_pb2_grpc.OtpServiceStub(channel)
        req = otp_pb2.WaitForOtpRequest(
            purpose="gopay",
            timeout_seconds=timeout,
            issued_after_unix=issued_after,
        )
        resp = stub.WaitForOtp(req, timeout=timeout + 10)
        channel.close()
        
        if resp.found:
            return resp.otp
        return ""
    except Exception as e:
        log.error("Panggilan gRPC WhatsApp gagal: %s", e)
        return ""


# ─── Pintu masuk OTP terpadu ───
def get_otp(phone: str, issued_after: int, timeout: int) -> str:
    """Pilih cara ambil OTP sesuai OTP_MODE."""
    if OTP_MODE == "sms_api":
        return _wait_sms_api_otp(phone, issued_after, timeout)
    elif OTP_MODE == "whatsapp":
        return _wait_whatsapp_otp(issued_after, timeout)
    else:
        # Mode manual: tunggu POST /otp (phone untuk isolasi banyak sekaligus)
        return _wait_manual_otp(issued_after, timeout, phone=phone)


# ═══════════════════════════════════════════════════════════
# Panggilan gRPC
# ═══════════════════════════════════════════════════════════

def call_start_gopay(session_token: str, phone: str = "", pin: str = "") -> dict:
    channel = grpc.insecure_channel(PAYMENT_ADDR)
    stub = payment_pb2_grpc.PaymentServiceStub(channel)
    req = payment_pb2.StartGoPayRequest(
        session_token=session_token,
        country_code=GOPAY_CFG.get("country_code", "62"),
        phone_number=phone or GOPAY_CFG.get("phone_number", ""),
        pin=pin or GOPAY_CFG.get("pin", ""),
        proxy_url=CFG.get("proxy", ""),
    )
    try:
        resp = stub.StartGoPay(req, timeout=120)
        return {
            "success": resp.success,
            "error_message": resp.error_message,
            "flow_id": resp.flow_id,
            "snap_token": resp.snap_token,
            "issued_after_unix": resp.issued_after_unix,
        }
    except grpc.RpcError as e:
        return {"success": False, "error_message": f"gRPC: {e.code()} {e.details()}"}
    finally:
        channel.close()

def call_complete_gopay(flow_id: str, otp: str) -> dict:
    channel = grpc.insecure_channel(PAYMENT_ADDR)
    stub = payment_pb2_grpc.PaymentServiceStub(channel)
    req = payment_pb2.CompleteGoPayRequest(flow_id=flow_id, otp=otp)
    try:
        resp = stub.CompleteGoPay(req, timeout=60)
        return {
            "success": resp.success,
            "error_message": resp.error_message,
            "charge_ref": resp.charge_ref,
        }
    except grpc.RpcError as e:
        return {"success": False, "error_message": f"gRPC: {e.code()} {e.details()}"}
    finally:
        channel.close()

def call_cancel_gopay(flow_id: str):
    try:
        channel = grpc.insecure_channel(PAYMENT_ADDR)
        stub = payment_pb2_grpc.PaymentServiceStub(channel)
        stub.CancelGoPay(payment_pb2.CancelGoPayRequest(flow_id=flow_id), timeout=10)
        channel.close()
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════
# Alur langganan
# ═══════════════════════════════════════════════════════════

def run_subscribe(session_token: str, phone: str = "", pin: str = "") -> dict:
    """Jalankan langganan otomatis. phone/pin opsional, ganti nilai default config."""
    t0 = time.time()
    use_phone = phone or GOPAY_CFG.get("phone_number", "")
    use_pin = pin or GOPAY_CFG.get("pin", "")
    log.info("mulai langganan phone=***%s mode=%s", use_phone[-4:], OTP_MODE)

    # Langkah 1: StartGoPay
    log.info("langkah 1: StartGoPay")
    r1 = call_start_gopay(session_token, phone=use_phone, pin=use_pin)
    if not r1["success"]:
        return {"ok": False, "error": "start_gopay_gagal",
                "detail": r1["error_message"], "elapsed_ms": int((time.time()-t0)*1000)}

    flow_id = r1["flow_id"]
    issued_after = r1["issued_after_unix"]
    log.info("langkah 1 selesai: flow_id=%s", flow_id[:8])

    # Langkah 2: Ambil OTP (pilih mode otomatis)
    log.info("langkah 2: ambil OTP (mode=%s, timeout=%ds)", OTP_MODE, OTP_TIMEOUT)
    otp = get_otp(use_phone, issued_after, OTP_TIMEOUT)
    if not otp:
        call_cancel_gopay(flow_id)
        return {"ok": False, "error": "otp_timeout",
                "detail": f"timeout menunggu OTP setelah {OTP_TIMEOUT}s (mode={OTP_MODE})",
                "elapsed_ms": int((time.time()-t0)*1000)}

    log.info("langkah 2 selesai: otp=%s", otp)

    # Langkah 3: CompleteGoPay
    log.info("langkah 3: CompleteGoPay")
    r3 = call_complete_gopay(flow_id, otp)
    elapsed = int((time.time()-t0)*1000)

    if r3["success"]:
        log.info("langganan BERHASIL dalam %dms", elapsed)
        return {"ok": True, "charge_ref": r3["charge_ref"], "elapsed_ms": elapsed}
    else:
        log.error("CompleteGoPay gagal: %s", r3["error_message"])
        return {"ok": False, "error": "complete_gagal",
                "detail": r3["error_message"], "elapsed_ms": elapsed}


# ═══════════════════════════════════════════════════════════
# HTTP Server
# ═══════════════════════════════════════════════════════════

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

class Handler(BaseHTTPRequestHandler):
    def _auth_ok(self):
        if not AUTH_TOKEN:
            return True
        return self.headers.get("Authorization", "") == f"Bearer {AUTH_TOKEN}"

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._json(200, {"ok": True, "service": "gopay-plus", "otp_mode": OTP_MODE})
            return
        self._json(404, {"error": "tidak ditemukan"})

    def do_POST(self):
        if self.path == "/otp":
            # Kirim OTP manual (mode manual + pintu cadangan semua mode)
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length)) if length else {}
            raw = str(body.get("otp", "") or body.get("text", "") or "")
            phone = str(body.get("phone", "") or body.get("phone_number", "") or "")
            match = re.search(r"\d{6}", raw)
            if match:
                otp_code = match.group(0)
                push_otp(otp_code, phone=phone)
                log.info("OTP diterima via /otp: %s (phone=%s)", otp_code, phone[-4:] if phone else "*")
                self._json(200, {"ok": True, "otp": otp_code})
            else:
                self._json(400, {"ok": False, "error": "OTP 6 digit tidak ditemukan"})
            return

        if self.path == "/subscribe":
            if not self._auth_ok():
                self._json(401, {"error": "tidak terotorisasi"})
                return
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length)) if length else {}
            token = body.get("session_token", "").strip()
            if not token or len(token) < 100:
                self._json(400, {"ok": False, "error": "token_buruk"})
                return
            # Parameter opsional: ganti nomor dan PIN default
            phone = body.get("phone_number", "").strip()
            pin = body.get("pin", "").strip()
            result = run_subscribe(token, phone=phone, pin=pin)
            self._json(200, result)
            return

        self._json(404, {"error": "tidak ditemukan"})

    def log_message(self, fmt, *args):
        log.info("HTTP %s %s", self.address_string(), fmt % args)

def main():
    log.info("orchestrator berjalan di :%d  otp_mode=%s", HTTP_PORT, OTP_MODE)
    server = ThreadedHTTPServer(("0.0.0.0", HTTP_PORT), Handler)
    server.serve_forever()

if __name__ == "__main__":
    main()
