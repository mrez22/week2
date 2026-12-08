# Device Hub — Teltonika FMB920 (Codec 8 / 8E)

Pipeline: **FMB920 ──TCP──▶ parsing ──▶ controller ──▶ service ──▶ repository ──▶ SQLite (Prisma)**

Stack: Python, FastAPI (pola model–controller–service–repository), uvicorn, Prisma ORM, SQLite.

```
index.py                 entry point (DB connect + TCP server + REST API)
config/                  Config (.env), Prisma connector, Server (TCP + uvicorn)
protocol/teltonika.py    parser Codec 8 / 8E + CRC-16 (tanpa dependensi DB)
controller/tcp.py        handler koneksi tracker: login IMEI -> paket AVL -> ACK
controller/tracking.py   REST API baca data
service/tracking.py      mapping AVL IO -> kolom DB, logika bisnis
repository/tracking.py   akses database (Prisma)
model/tracking.py        pydantic model + model Prisma
prisma/schema.prisma     tabel `tracking` (1 kolom per parameter)
tools/                   builder paket & simulator tracker
tests/                   unit test (unittest)
```

## Setup

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

prisma generate
prisma migrate dev --name init      # membuat prisma/database.db
python index.py
```

- TCP tracker : `0.0.0.0:50000`
- REST / docs : `http://localhost:8000/docs`

## Konfigurasi FMB920 (Teltonika Configurator)

- **Server**: Domain/IP server, Port `50000`, Protocol `TCP`
- **Codec**: `Codec 8` atau `Codec 8 Extended`
- Aktifkan AVL ID yang dipakai (tab I/O): Total Odometer, Battery Voltage, External Voltage, GSM Signal, Movement, Ignition, Ignition On Counter (Features → Ignition On Counter / Scenarios)

## Data yang disimpan (tabel `tracking`)

| Kolom | Sumber | Satuan |
|---|---|---|
| imei | login packet | – |
| device_time | timestamp record (UTC) | – |
| latitude, longitude | GPS element | derajat |
| altitude | GPS element | m |
| angle | GPS element | derajat |
| speed | GPS element | km/h |
| odometer | AVL 16 Total Odometer | m |
| hourmeter | lihat catatan | jam |
| battery_voltage | AVL 67 Battery Voltage | mV |
| power_input | AVL 66 External Voltage | mV |
| operate_status | AVL 240 Movement | 0/1 |
| gsm_signal | AVL 21 GSM Signal | 0–5 |
| ignition_on_counter | AVL 449 Ignition On Counter | detik |

Mapping IO ID bisa diubah lewat `.env` (`IO_*`) tanpa mengubah kode.

**Catatan asumsi (mohon dicek):**
- **hourmeter** — FMB920 tidak punya engine hours native (butuh CAN/OBD). Secara default dihitung dari
  Ignition On Counter ÷ 3600. Jika ada sumber lain, isi `IO_HOURMETER` dan `HOURMETER_DIVISOR`.
- **operate_status** — diasumsikan *Movement* (AVL 240). Jika maksudnya *Ignition*, set `IO_OPERATE_STATUS=239`.
- Record tanpa GPS fix dikirim tracker dengan lat/lon `0` dan tetap disimpan.

## Perilaku ACK (penting)

Server membalas tracker dengan jumlah record yang **berhasil tersimpan**. CRC salah atau DB gagal → ACK `0`,
sehingga tracker mengirim ulang. Retransmisi tidak menggandakan data (unique `imei + device_time`).
Codec selain 8/8E (mis. Codec 12 respon command) diabaikan tanpa ACK.

## Test

```bash
python -m unittest discover -s tests -t . -v     # tanpa hardware

python index.py                                   # terminal 1
python -m tools.simulate_device --codec 8e --records 3   # terminal 2
curl "http://localhost:8000/api/tracking?limit=5"
curl "http://localhost:8000/api/tracking/latest/356307042441013"
```

## Push ke repository pribadi & invite collaborator

```bash
git init
git add .
git commit -m "feat: device hub teltonika FMB920 (codec 8/8E)"
git branch -M main

# GitHub CLI (otomatis buat repo private + push)
gh repo create device-hub --private --source=. --push

# invite collaborator
gh api -X PUT repos/<username-kamu>/device-hub/collaborators/marchennn -f permission=push
```

Tanpa `gh`: buat repo private di GitHub, lalu `git remote add origin <url> && git push -u origin main`,
dan invite lewat **Settings → Collaborators → Add people → `marchennn`**.
`.env`, `venv/`, dan `*.db` sudah masuk `.gitignore`.
