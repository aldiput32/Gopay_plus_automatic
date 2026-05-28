# GoPay Plus Otomatis Berlangganan

[![GitHub](https://img.shields.io/badge/GitHub-Gopay__plus__automatic-blue?logo=github)](https://github.com/ywnd1144/Gopay_plus_automatic)
[![Stars](https://img.shields.io/github/stars/ywnd1144/Gopay_plus_automatic?style=social)](https://github.com/ywnd1144/Gopay_plus_automatic)

> Repository: <https://github.com/ywnd1144/Gopay_plus_automatic>

Alat otomatis berlangganan ChatGPT Plus. Dengan satu `access_token` ChatGPT, proyek ini akan menyelesaikan langganan bulan pertama Rp 0 dalam **sekitar 20 detik** melalui jalur pembayaran tokenisasi Stripe → Midtrans → GoPay.

> ⚠️ **Proyek ini tidak akan diperbarui lagi, hanya untuk riset, hiburan, belajar. Yang mampu silakan kembangkan sendiri.**

**Peringatan**: Penulis proyek tidak terkait dengan pihak manapun dan tidak melakukan layanan terkait. Proyek ini hanya untuk berbagi open source, riset hanya hobi pribadi. Proyek ini **gratis open source**, yang menjual silakan jaga diri. Pertanyaan kirim ke email `links-to@outlook.com`. Penulis tidak bertanggung jawab atas perilaku pengguna, proyek ini hanya untuk belajar.

**Tidak disarankan untuk pengguna tanpa dasar**. Gunakan model tinggi GPT / Claude untuk bantu deploy, dan sesuaikan dengan skenario. Jika hanya ingin lihat hasilnya, disarankan coba mode `manual` dulu untuk satu nomor, pastikan jalur berfungsi baru bicara batch.

---

## Daftar Isi

1. [Apa yang bisa dilakukan](#apa-yang-bisa-dilakukan)
2. [Status anti-fraud saat ini (WAJIB BACA)](#status-anti-fraud-saat-ini-wajib-baca)
3. [Persiapan sebelum pakai](#persiapan-sebelum-pakai)
4. [Penjelasan arsitektur](#penjelasan-arsitektur)
5. [Langkah install (dari nol)](#langkah-install-dari-nol)
6. [Penjelasan konfigurasi](#penjelasan-konfigurasi)
7. [Cara pakai](#cara-pakai)
8. [Tiga skema terima OTP](#tiga-skema-terima-otp)
9. [Deploy produksi (systemd otomatis)](#deploy-produksi-systemd-otomatis)
10. [FAQ](#faq)
11. [Struktur proyek](#struktur-proyek)
12. [Disclaimer](#disclaimer)

---

## Apa yang bisa dilakukan

- Input satu `access_token` ChatGPT
- Otomatis buat pesanan langganan IDR (Rupiah)
- Otomatis bayar lewat Stripe + Midtrans + GoPay tokenization
- Otomatis terima dan isi kode verifikasi OTP
- Otomatis input PIN GoPay
- Otomatis verifikasi status langganan
- Hasil: akun jadi ChatGPT Plus (bulan pertama Rp 0)

Seluruh proses sekitar 20 detik, tanpa campur tangan manusia (setelah dikonfigurasi). Mendukung debug nomor tunggal, batch banyak nomor, langganan paralel.

---

## Status anti-fraud saat ini (WAJIB BACA)

Bagian ini wajib dibaca dulu, kalau tidak saat jalan kena anti-fraud kamu akan kira ini bug kode.

### 1. "There's a technical error" dari CDN

Saat muncul `There's a technical error. Don't worry, we're working on it. Please try again.` — ini Cloudflare melakukan rate limit ke endpoint Midtrans linking.

**Cara lewati**: Folder `429/` di root proyek menyediakan script bypass berbasis browser fingerprint Chrome (jalankan linking langsung dari browser, hindari fingerprint SDK). Bisa juga dengan **klik retry berkali-kali** untuk trigger CDN memberi jalan.

> Catatan: Script itu bukan bagian alur utama, hanya alat cadangan.

### 2. Midtrans anti-fraud (fraud_status=deny)

Saat langganan mengembalikan `charge: fraud_status=deny` atau muncul `Failed to proceed to GoPay. Please place your order again`:

- Ini **pemblokiran anti-fraud Midtrans untuk nomor virtual / linking berulang dalam waktu singkat oleh pengguna sama**
- Setelah terpicu, **nomor ini tidak bisa lagi dipakai bayar GoPay**, ganti nomor
- Penggunaan normal (satu nomor satu langganan) tidak akan terpicu
- Fase debug yang jalankan nomor sama berulang akan terpicu, tunggu beberapa jam ~ 1 hari bisa pulih

### 3. Satu nomor banyak binding sudah dibatasi

Per 2026-05-12, satu nomor GoPay binding beberapa Plus sudah tidak bisa. Saat ini teruji maksimal 1~3 akun. Dua strategi:

- **Satu nomor satu binding (disarankan)**: Setiap nomor GoPay hanya bind satu akun ChatGPT, tidak perlu WhatsApp, cukup pakai SMS
- **Satu nomor banyak binding**: Dalam masa aktif nomor virtual (biasanya 10~60 menit) bisa beberapa kali terima kode, atau daftar WhatsApp pakai OTP WhatsApp, tapi risiko WhatsApp diblokir besar

### 4. Persyaratan IP keluar

- **Harus** IP keluar Jepang (teruji 100% lolos verifikasi wilayah ChatGPT) atau Taiwan
- Proxy wilayah lain tidak bisa dapat langganan Plus

### 5. Persyaratan email akun

Jenis email yang sudah diketahui bisa dapat Plus:

- Outlook / Hotmail
- Email domain (syarat: subdomain harus ditambah prefix `edu`, contoh domain asli `abc.com`, harus pakai email `edu.abc.com`)

### 6. Akun GoPay / Gojek harus daftar sendiri

Proyek ini **tidak** mengotomatiskan pendaftaran GoPay/Gojek (terlalu sulit diotomatisasi). Kamu perlu:

1. Beli nomor virtual Indonesia dari platform SMS (HeroSMS / 5sim / sms-activate dll)
2. Daftar Gojek / GoPay manual (atau pakai emulator)
3. Atur PIN 6 digit
4. Dapatkan "nomor telepon + PIN" sebagai input proyek ini

### 7. Status jalur pembayaran

- **Jalur pembayaran 100% berfungsi**, sudah diverifikasi berkali-kali di produksi.
- Kegagalan pembayaran (bukan error script) hampir selalu: nomor dalam kondisi abnormal, IP kena anti-fraud, sisi akun trigger anti-fraud.

---

## Persiapan sebelum pakai

- **Server Linux**: Disarankan Debian / Ubuntu, 1 core 1GB cukup
- **Python**: 3.10 ke atas (`apt install python3 python3-pip`)
- **Node.js**: 18+ (hanya untuk mode `whatsapp`)
- **Proxy SOCKS5**: IP keluar **Jepang**
- **Akun GoPay**: Nomor Indonesia + PIN 6 digit (**wajib sudah aktifkan PIN**, kalau tidak tidak bisa bayar)
- **ChatGPT access_token**: Kredensial akun yang mau di-langgani

### Cara dapat access_token

1. Login di <https://chatgpt.com> pakai browser
2. Buka <https://chatgpt.com/api/auth/session> di address bar
3. Halaman mengembalikan JSON, cari field `accessToken`
4. Copy nilainya (mulai `eyJ`, biasanya 1000+ karakter)
5. Itu `access_token`

> `access_token` berlaku sekitar 24 jam, habis harus ambil lagi.

### Cara daftar akun GoPay

1. Beli nomor Indonesia dari platform SMS (HeroSMS / 5sim / sms-activate dll)
2. Download Gojek APP (atau pakai emulator MuMu / LDPlayer dll)
3. Daftar akun Gojek dengan nomor Indonesia itu
4. Saat daftar akan terima kode SMS (ambil dari platform SMS)
5. Di APP atur PIN GoPay (6 digit; **sangat disarankan semua nomor pakai PIN sama**, untuk kemudahan batch)
6. Catat: `nomor telepon + PIN`

Untuk langganan batch, ulangi langkah di atas, siapkan beberapa pasang `nomor telepon + PIN`.

---

## Penjelasan arsitektur

Proyek terdiri dari 3 layanan:

```
                    Permintaan pengguna
                       |
                       v
+--------------------------------------------------+
|  orchestrator (pengatur utama)    listen :8800   |
|  Terima request /subscribe, koordinasi alur     |
+--------------------------------------------------+
           |                           |
           v                           v
+-------------------+        +-------------------+
| plus_gopay_links  |        | Sumber OTP        |
| Inti pembayaran   |        | (pilih salah satu)|
| (gRPC)            |        |                   |
| listen :50051     |        |  1. manual        |
| Jalankan alur     |        |  2. sms_api       |
| pembayaran lengkap|        |  3. whatsapp      |
+-------------------+        +-------------------+
```

Kamu tidak perlu peduli proses internal, cukup:

1. Isi `config.json`
2. Jalankan dua layanan (mode WhatsApp satu lagi)
3. Panggil `/subscribe` lewat HTTP

---

## Langkah install (dari nol)

### Langkah 1: Siapkan server

```bash
# Login root di Linux
apt update && apt upgrade -y

# Install Python
apt install -y python3 python3-pip curl git

# Opsional: hanya mode whatsapp yang butuh
curl -fsSL https://deb.nodesource.com/setup_18.x | bash -
apt install -y nodejs
```

### Langkah 2: Clone proyek

```bash
cd /opt
git clone https://github.com/ywnd1144/Gopay_plus_automatic.git gopay-plus
cd gopay-plus
```

### Langkah 3: Install dependensi Python

```bash
pip install -r requirements.txt
```

Error `externally-managed-environment`? Pakai ini:

```bash
pip install --break-system-packages -r requirements.txt
```

### Langkah 4: Install dependensi Node.js (hanya mode WhatsApp)

```bash
cd to_whatsapp && npm install && cd ..
```

### Langkah 5: Copy template konfigurasi

```bash
cp config.example.json config.json
nano config.json     # atau vim / vi
```

Penjelasan field ada di bab berikutnya.

### Langkah 6: Jalankan

Script satu klik (Linux):

```bash
chmod +x start.sh
./start.sh
```

Atau manual (untuk debug):

```bash
# Terminal 1: Inti pembayaran
cd plus_gopay_links
python3 payment_server.py --config ../config.json --listen :50051

# Terminal 2: Pengatur utama
cd /opt/gopay-plus
python3 orchestrator.py

# Terminal 3 (hanya mode whatsapp): WhatsApp Relay
cd to_whatsapp
WA_PAIRING_PHONE=62xxxxxxxxxx WA_PROXY_URL=socks5://127.0.0.1:1080 WA_GRPC_PORT=50056 node index.js
```

### Langkah 7: Cek kesehatan

```bash
curl http://localhost:8800/health
# {"ok": true, "service": "gopay-plus", "otp_mode": "manual"}
```

---

## Penjelasan konfigurasi

Buka `config.example.json`, **copy jadi `config.json`** baru diedit (edit example tidak bisa jalan).

> JSON tidak mendukung komentar, di `config.json` asli jangan sertakan baris `//` di bawah.

```jsonc
{
  "gopay": {
    "country_code": "62",
    // Kode negara Indonesia, tetap 62

    "phone_number": "81234567890",
    // Nomor HP GoPay default (tanpa kode negara)
    // Saat mode batch, isi nomor placeholder; setiap /subscribe bisa kirim phone_number untuk override

    "pin": "123456",
    // PIN 6 digit default, disarankan seragam untuk batch

    "browser_locale": "zh-CN",
    "pin_locale": "id",

    "otp_channel": "whatsapp",
    // "whatsapp"(default) | "sms"
    // Pilih "sms" saat pakai platform SMS, script tunggu hitung mundur lalu ganti ke kanal SMS
    // Wajib "sms" kalau pakai sms_api, kalau tidak platform SMS tidak akan terima

    "sms_switch_countdown_sec": 30,
    // Detik tunggu sebelum ganti ke SMS (hitung mundur tombol GoPay web)

    "sms_switch_endpoint": "",
    // HTTP endpoint ganti kanal, kosong pakai default bawaan
    // Jika GoPay ubah antarmuka, capture HAR (saat klik tombol "gunakan SMS") lalu isi URL-nya

    "sms_switch_body_extra": {}
    // Field body tambahan untuk request ganti kanal, kosong pakai default
  },

  "proxy": "socks5://127.0.0.1:1080",
  // Proxy SOCKS5, harus IP keluar Jepang

  "orchestrator": {
    "port": 8800,
    "otp_timeout": 90,
    // Detik maksimum tunggu OTP; mode sms_api disarankan >= 120
    "auth_token": "my-secret-token-123"
    // String acak bebas, saat panggil /subscribe perlu Authorization: Bearer ***
  },

  "otp": {
    "mode": "manual",
    // "manual" | "sms_api" | "whatsapp"

    "sms_api": {
      "provider": "herosms",
      "api_key": "",
      "base_url": "https://api.herosms.com",
      "country": "id",
      "service": "gopay",
      "poll_interval_sec": 3,
      "poll_timeout_sec": 90
    },

    "whatsapp": {
      "grpc_addr": "127.0.0.1:50056"
    }
  }
}
```

---

## Cara pakai

### Langganan sekali (dasar)

```bash
curl -X POST http://localhost:8800/subscribe \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer my-sec...123" \
  -d '{"session_token": "eyJhbG...NiIs..."}'
```

Berhasil:

```json
{"ok": true, "charge_ref": "A1xxxxxxxxxxxxxxxxxxxxxxx", "elapsed_ms": 19928}
```

Gagal:

```json
{"ok": false, "error": "otp_timeout", "detail": "timeout menunggu OTP setelah 90s", "elapsed_ms": 91000}
```

### Banyak nomor (beda nomor/PIN setiap kali)

```bash
curl -X POST http://localhost:8800/subscribe \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer my-sec...123" \
  -d '{
    "session_token": "eyJ...",
    "phone_number": "82222222222",
    "pin": "123456"
  }'
```

`phone_number` / `pin` keduanya opsional, tidak dikirim pakai nilai default `config.json`.

### Langganan paralel

Orchestrator mendukung paralel, langsung kirim beberapa request `/subscribe` bersamaan (masing-masing beda `session_token` + `phone_number`).

> Mode `manual` paralel, OTP dari beberapa request berbagi inbox yang sama, gampang salah kirim. Untuk batch pakai `sms_api`.

---

## Tiga skema terima OTP

GoPay linking mengirim kode 6 digit ke HP pemilik nomor. Ada tiga cara kembalikan OTP ke alat ini.

### Skema 1: Mode `manual` (manual / ADB)

Paling simpel, cocok untuk debug dan sedikit pemakaian.

Cara kerja: Kamu (atau script) lihat kode verifikasi, kirim HTTP kasih tahu orchestrator OTP-nya.

Konfigurasi: `otp.mode` = `"manual"` di `config.json`.

Alur:

```
1. POST /subscribe
2. ~10 detik kemudian GoPay kirim kode ke HP (default WhatsApp)
3. Setelah lihat kodenya, dalam 90 detik jalankan:
   curl -X POST http://server:8800/otp \
     -H "Content-Type: application/json" \
     -d '{"otp": "123456"}'
4. orchestrator terima lalu lanjutkan alur
5. Kembalikan hasil langganan
```

Punya emulator Android (MuMu / LDPlayer dll)? Pakai `otp_forwarder.py` untuk otomatis teruskan:

```bash
# Edit bagian atas script:
#   OTP_URL = "http://server_kamu:8800/otp"
#   AUTH    = "Bearer my-secret-token-123"

adb connect 127.0.0.1:7555    # atau port ADB emulator kamu
adb devices

python3 otp_forwarder.py      # biarkan jendela terbuka
```

> **Penting**: Jangan buka pesan notifikasi WhatsApp, kalau tidak ADB tidak bisa menangkap.

### Skema 2: Mode `sms_api` (platform SMS otomatis)

Cocok untuk produksi batch, full otomatis tanpa jaga.

Cara kerja: GoPay kirim kode verifikasi via **SMS** ke nomor virtual, orchestrator otomatis panggil API platform SMS untuk ambil kode.

**Syarat penting: GoPay linking default kirim OTP ke WhatsApp, platform SMS tidak terima.** Harus atur sekaligus:

1. `otp.mode` = `"sms_api"`
2. `gopay.otp_channel` = `"sms"` (supaya script ganti kanal SMS setelah consent)
3. `orchestrator.otp_timeout` >= **120** (karena tunggu hitung mundur 30 detik + SMS sampai)

Field penting (ringkasan gabungan):

```json
{
  "gopay": {
    "otp_channel": "sms",
    "sms_switch_countdown_sec": 30,
    "sms_switch_endpoint": ""
  },
  "orchestrator": { "otp_timeout": 120 },
  "otp": {
    "mode": "sms_api",
    "sms_api": {
      "api_key": "kunci_kamu",
      "base_url": "https://api.platform_kamu.com"
    }
  }
}
```

> `sms_switch_endpoint` kosong pakai default. Jika GoPay ubah antarmuka, capture HAR (saat klik tombol "gunakan SMS" di web GoPay), isi URL ke `sms_switch_endpoint`, field tambahan ke `sms_switch_body_extra`.

Integrasi platform SMS:

Orchestrator default request:

```
GET {base_url}?action=get_sms&api_key={kunci}&phone={nomor}&country=id
```

Lalu otomatis ambil 6 digit angka dari teks respons (`\b\d{6}\b`).

Jika platform kamu format URL-nya beda, edit fungsi `_wait_sms_api_otp` di `orchestrator.py`, parsing respons bersifat umum.

Platform umum referensi:

```
HeroSMS:
  GET https://api.herosms.com/api/get_sms?api_key=***&phone=PHONE
  Respons: {"sms": "Your verification code is 123456"}

5sim:
  GET https://5sim.net/v1/user/check/{order_id}
  Header: Authorization: Bearer ***
  Respons: {"sms": [{"text": "123456 is your code"}]}

sms-activate:
  GET https://api.sms-activate.org/stubs/handler_api.php?api_key=***&action=getStatus&id=ORDER_ID
  Respons: STATUS_OK:123456
```

Contoh alur batch:

```
1. Beli nomor Indonesia dari platform SMS (misal 81234567890)
2. Daftar GoPay di Gojek dengan nomor ini, set PIN 123456
3. curl -X POST http://localhost:8800/subscribe \
     -H "Authorization: Bearer my-sec...123" \
     -d '{"session_token":"eyJ...","phone_number":"81234567890","pin":"123456"}'
4. Orchestrator otomatis ambil kode dari platform SMS, selesaikan langganan
5. Ganti ke pasangan nomor + access_token berikutnya, lanjut
```

> Penulis belum menguji semua platform SMS satu-satu, tapi prinsipnya sama (ambil SMS, ambil 6 digit), pengguna perlu sesuaikan sedikit sesuai platform yang dibeli.

### Skema 3: Mode `whatsapp` (WhatsApp otomatis)

Cocok untuk satu nomor GoPay tetap dipakai lama.

Cara kerja: Login WhatsApp di server pakai Baileys, pantau pesan dari GoPay.

Konfigurasi: `otp.mode` = `"whatsapp"` di `config.json`.

Pairing pertama kali:

```bash
cd to_whatsapp
export WA_PAIRING_PHONE=62xxxxxxxxxx   # Nomor WhatsApp utama (dengan 62)
export WA_PROXY_URL=socks5://127.0.0.1:1080
export WA_GRPC_PORT=50056
node index.js
```

Terminal akan tampilkan kode pairing 8 digit, misal `WN2XQNLB`.

Di HP kamu:

1. Buka WhatsApp
2. Titik tiga kanan atas → Perangkat tertaut → Tautkan perangkat
3. Masukkan kode 8 digit itu

Setelah pairing berhasil, layanan berjalan terus, otomatis terima kode verifikasi GoPay.

**Masalah diketahui**: WhatsApp **perangkat tertaut** mungkin memblokir pesan keuangan (seperti OTP GoPay) (`MASK_LINKED_DEVICES`), sehingga server tidak terima. Kalau kena ini, ganti ke `manual` atau `sms_api`.

### Perbandingan tiga skema

- **manual**: Butuh input manual / ADB | Mendukung banyak nomor | Tidak ada biaya tambahan | Stabilitas tergantung orang/ADB | Cocok untuk debug/sedikit
- **sms_api**: Full otomatis | Mendukung banyak nomor | Biaya platform SMS | Stabilitas tinggi | Cocok untuk produksi batch
- **whatsapp**: Full otomatis | Hanya satu nomor | Tidak ada biaya tambahan | Mungkin diblokir | Cocok untuk nomor tetap jangka panjang

---

## Deploy produksi (systemd otomatis)

Buat layanan auto-start saat boot, otomatis bangun saat crash:

```bash
# 1. Inti pembayaran
cat > /etc/systemd/system/plus-gopay-links.service << 'EOF'
[Unit]
Description=Layanan Pembayaran GoPay
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/gopay-plus
ExecStart=/usr/bin/python3 plus_gopay_links/payment_server.py --config config.json --listen :50051
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

# 2. Pengatur utama
cat > /etc/systemd/system/gopay-orchestrator.service << 'EOF'
[Unit]
Description=Orchestrator GoPay
After=plus-gopay-links.service

[Service]
Type=simple
WorkingDirectory=/opt/gopay-plus
ExecStart=/usr/bin/python3 orchestrator.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

# Aktifkan dan jalankan
systemctl daemon-reload
systemctl enable --now plus-gopay-links gopay-orchestrator

# Lihat status / log
systemctl status plus-gopay-links
systemctl status gopay-orchestrator
journalctl -u gopay-orchestrator -f
```

---

## FAQ

### Q: Kembalikan `otp_timeout`

Kode verifikasi tidak diterima dalam batas `otp_timeout`. Cek:

- `manual`: Apakah POST `/otp` dalam batas waktu?
- `sms_api`: Konfigurasi `api_key` / `base_url` benar? `gopay.otp_channel` sudah `"sms"`? Nomor masih dalam jendela "aktif" platform SMS?
- `whatsapp`: Relay jalan? Kena `MASK_LINKED_DEVICES`?

### Q: Kembalikan `start_gopay_failed`

Biasanya `access_token` tidak valid atau sudah kedaluwarsa. Ambil baru dari `https://chatgpt.com/api/auth/session`.

Kasus jarang: fase Stripe confirm kena anti-fraud (IP/fitur akun trigger), ganti nomor atau IP.

### Q: Verifikasi PIN gagal / dibatasi

- PIN bukan 6 digit angka → edit `config.json`
- Nomor sama terlalu banyak coba PIN salah → GoPay batasi sementara, cooldown sekitar 1 jam
- Pastikan PIN di config jumlah digitnya benar (pernah ada kasus 6 digit jadi 7 digit karena salah salin)

### Q: Midtrans charge mengembalikan `fraud_status=deny`

Nomor sama terlalu banyak linking dalam waktu singkat, trigger anti-fraud Midtrans. Nomor ini hangus, ganti nomor. Skenario satu nomor satu langganan tidak akan kena.

### Q: Mengembalikan `midtrans linking exhausted retries: account already linked`

Nomor GoPay ini baru-baru ini sudah bind akun ChatGPT lain. Berdasarkan batasan satu nomor banyak binding, mungkin sudah sampai batas; ganti nomor.

### Q: Langganan banyak akun sekaligus?

Kirim beberapa `/subscribe` paralel. Perhatian mode `manual` inbox OTP-nya sharing, paralel gampang salah kirim. Untuk batch pakai `sms_api`.

### Q: Persyaratan proxy

- Protokol SOCKS5
- IP keluar Jepang (atau Taiwan), wilayah lain tidak bisa dapat Plus
- Tidak boleh IP yang sudah diblokir GoPay / Midtrans
- Disarankan self-hosted / residential proxy

### Q: Bisa jalan di Windows lokal?

`start.sh` script Bash, pengguna Windows bisa jalan di WSL, atau manual jalankan dua proses Python.

---

## Struktur proyek

```
Gopay_plus_automatic/
├── README.md                # File ini
├── config.example.json      # Template konfigurasi (copy jadi config.json)
├── requirements.txt         # Dependensi Python atas
├── start.sh                 # Satu klik jalankan (Linux / WSL)
├── orchestrator.py          # Orchestrator HTTP API + tiga mode OTP
├── otp_forwarder.py         # Penerus OTP ADB otomatis (script bantuan mode manual)
├── .gitignore
├── plus_gopay_links/        # Inti pembayaran
│   ├── gopay.py             # Alur pembayaran lengkap Stripe / Midtrans / GoPay
│   ├── payment_server.py    # Wrapper gRPC
│   ├── requirements.txt
│   ├── proto/
│   │   ├── payment.proto
│   │   └── otp.proto
│   ├── payment_pb2.py / payment_pb2_grpc.py
│   └── otp_pb2.py / otp_pb2_grpc.py
└── to_whatsapp/             # Penerima OTP WhatsApp (modul opsional)
    ├── index.js             # Klien Baileys
    ├── package.json
    ├── wa_relay.py          # Wrapper proses Node
    └── proto/otp.proto
```

---

## Disclaimer

Proyek ini hanya untuk riset dan pembelajaran. Pengguna bertanggung jawab atas risiko sendiri, patuhi syarat layanan terkait, jangan melanggar ketentuan OpenAI dan hukum yang berlaku. Menggunakan proyek ini berarti pengguna mengetahui dan menyetujui: semua konsekuensi ditanggung pengguna, bukan penulis.

---

## Star History

[![Star History Chart](https://api.star-history.com/svg?repos=ywnd1144/Gopay_plus_automatic&type=Date)](https://star-history.com/#ywnd1144/Gopay_plus_automatic&Date)
