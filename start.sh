#!/bin/bash
# Satu klik jalankan semua layanan
# Cara pakai: ./start.sh [otp_mode]
# otp_mode: manual(bawaan) | sms_api | whatsapp

set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo "=== GoPay Plus Otomatis Berlangganan ==="

# Cek config.json
if [ ! -f config.json ]; then
    echo "❌ config.json tidak ada, silakan copy dan edit dulu:"
    echo "   cp config.example.json config.json"
    exit 1
fi

# Cek dependensi Python
python3 -c "import curl_cffi, grpc" 2>/dev/null || {
    echo "❌ Dependensi Python belum diinstall, jalankan:"
    echo "   pip install -r requirements.txt"
    exit 1
}

# Hentikan proses lama
pkill -f "payment_server.py" 2>/dev/null || true
pkill -f "orchestrator.py" 2>/dev/null || true
pkill -f "node.*to_whatsapp" 2>/dev/null || true
sleep 1

# Jalankan inti pembayaran
echo "→ Menjalankan plus_gopay_links (gRPC :50051)..."
cd "$DIR/plus_gopay_links"
python3 payment_server.py --config "$DIR/config.json" --listen :50051 &
PID1=$!
cd "$DIR"

sleep 2

# Jalankan pengatur utama
echo "→ Menjalankan orchestrator (:8800)..."
python3 orchestrator.py &
PID2=$!

# Jika mode whatsapp, jalankan relay
OTP_MODE=$(python3 -c "import json; print(json.load(open('config.json')).get('otp',{}).get('mode','manual'))")
if [ "$OTP_MODE" = "whatsapp" ]; then
    echo "→ Menjalankan to_whatsapp (gRPC :50056)..."
    cd "$DIR/to_whatsapp"
    if [ ! -d node_modules ]; then
        echo "  Install dependensi npm..."
        npm install --production
    fi
    node index.js &
    PID3=$!
    cd "$DIR"
    echo "✅ Tiga layanan sudah jalan (PID: $PID1, $PID2, $PID3)"
else
    echo "✅ Dua layanan sudah jalan (PID: $PID1, $PID2)"
    echo "   Mode OTP: $OTP_MODE"
fi

echo ""
echo "Tes: curl http://localhost:8800/health"
echo "Langganan: curl -X POST http://localhost:8800/subscribe -H 'Content-Type: application/json' -d '{\"session_token\": \"eyJ...\"}'"
echo ""
echo "Tekan Ctrl+C untuk hentikan semua layanan"

# Tunggu keluar
trap "kill $PID1 $PID2 ${PID3:-} 2>/dev/null; echo 'Dihentikan'" EXIT
wait
