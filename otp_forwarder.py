#!/usr/bin/env python3
"""
Penerus OTP — Pantau notifikasi WhatsApp di Android lewat ADB, teruskan OTP GoPay otomatis

Cara pakai:
  1. Pastikan ADB sudah terhubung ke perangkat Android/emulator: adb devices
  2. Edit OTP_URL dan AUTH di bawah sesuai alamat orchestrator kamu
  3. python3 otp_forwarder.py

Penting: Notifikasi WhatsApp jangan dibuka/dibaca, kalau tidak ADB tidak bisa menangkap
"""
import subprocess
import re
import time
import json
import urllib.request
import sys

# ─── Konfigurasi ───
OTP_URL = "http://127.0.0.1:8800/otp"  # Alamat orchestrator
AUTH = ""  # Jika auth_token diisi, tulis "Bearer token_kamu"
ADB = "adb"  # Path ABD, kalau tidak di PATH tulis path lengkap

# ─── Opsi A: Pantau logcat real-time (disarankan) ───
def run_logcat():
    print("[Penerus OTP] Mulai mode pantau logcat...")
    print(f"[Penerus OTP] Tujuan: {OTP_URL}")
    print("[Penerus OTP] Tekan Ctrl+C untuk berhenti\n")

    proc = subprocess.Popen(
        [ADB, "logcat", "-s", "NotificationService:I", "StatusBarNotification:I"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
    )

    otp_terkirim = set()
    for line in proc.stdout:
        if "whatsapp" not in line.lower() and "com.whatsapp" not in line.lower():
            continue
        match = re.search(r'\b(\d{6})\b', line)
        if not match:
            continue
        otp = match.group(1)
        if otp in otp_terkirim:
            continue
        otp_terkirim.add(otp)
        if len(otp_terkirim) > 20:
            otp_terkirim.pop()

        print(f"[{time.strftime('%H:%M:%S')}] Tangkap OTP: {otp}")
        kirim_otp(otp)


# ─── Opsi B: Polling notifikasi dumpsys (cadangan) ───
def run_poll():
    print("[Penerus OTP] Mulai mode polling (cek notifikasi tiap 2 detik)...")
    print(f"[Penerus OTP] Tujuan: {OTP_URL}")
    print("[Penerus OTP] Tekan Ctrl+C untuk berhenti\n")

    otp_terkirim = set()
    while True:
        try:
            out = subprocess.check_output(
                [ADB, "shell", "dumpsys", "notification", "--noredact"],
                text=True, timeout=5
            )
            in_wa = False
            for line in out.splitlines():
                if "com.whatsapp" in line:
                    in_wa = True
                elif "pkg=" in line and "com.whatsapp" not in line:
                    in_wa = False
                if in_wa:
                    match = re.search(r'\b(\d{6})\b', line)
                    if match:
                        otp = match.group(1)
                        if otp not in otp_terkirim:
                            otp_terkirim.add(otp)
                            print(f"[{time.strftime('%H:%M:%S')}] Tangkap OTP: {otp}")
                            kirim_otp(otp)
        except Exception as e:
            print(f"[{time.strftime('%H:%M:%S')}] Error: {e}")
        time.sleep(2)


def kirim_otp(otp):
    """Kirim OTP ke orchestrator"""
    try:
        data = json.dumps({"otp": otp}).encode()
        headers = {"Content-Type": "application/json"}
        if AUTH:
            headers["Authorization"] = AUTH
        req = urllib.request.Request(OTP_URL, data=data, headers=headers)
        with urllib.request.urlopen(req, timeout=5) as r:
            resp = json.loads(r.read())
            print(f"  → Berhasil dikirim: {resp}")
    except Exception as e:
        print(f"  → Gagal kirim: {e}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "logcat"
    try:
        if mode == "poll":
            run_poll()
        else:
            run_logcat()
    except KeyboardInterrupt:
        print("\n[Penerus OTP] Dihentikan")
