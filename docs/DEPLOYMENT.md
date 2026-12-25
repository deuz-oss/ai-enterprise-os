# Panduan Deployment Produksi

Target arsitektur: satu VPS (2 vCPU / 4 GB RAM cukup untuk mulai) menjalankan
Docker Compose dengan **Caddy** (TLS otomatis Let's Encrypt) → frontend statis
(nginx) + backend (uvicorn) → PostgreSQL & MinIO internal.

```
Internet ──> :80/:443 Caddy ──┬── /api/*  ──> backend:8000 (uvicorn)
                              └── lainnya    ──> frontend:80 (SPA)
backend ──> postgres (volume pgdata) ; minio (volume minio)
```

## 1. Prasyarat

1. VPS Ubuntu 22.04+/Debian 12 dengan Docker Engine + compose plugin:
   `curl -fsSL https://get.docker.com | sh`
2. DNS: A record `aeos.example.com` → IP publik VPS, **dan** `files.aeos.example.com` → IP yang sama (link unduhan CV/dokumen/kontrak/selfie/rekaman interview dilayani MinIO lewat Caddy; tanpa record ini semua tombol unduh gagal).
3. Port 80 & 443 terbuka; port database/storage TIDAK diekspos.
4. Repo di-clone ke server, mis. `/opt/ai-enterprise-os`.

## 2. Konfigurasi

```bash
cp .env.production.example .env.production
# WAJIB diisi: SECRET_KEY, ADMIN_PASSWORD, POSTGRES_PASSWORD,
# STORAGE_ACCESS_KEY/SECRET_KEY, PLATFORM_ADMIN_PASSWORD, DOMAIN, CORS_ORIGINS
nano .env.production
chmod 600 .env.production
```

Generate secret:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

`CORS_ORIGINS` harus persis `https://<DOMAIN>` (tanpa trailing slash).

## 3. Deploy pertama

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production build
docker compose -f docker-compose.prod.yml --env-file .env.production up -d
```

Backend otomatis: `scripts/migrate.py` (alembic upgrade / stamp head) →
bootstrap (tenant default + admin dari env) → uvicorn.

Verifikasi:

```bash
curl -s https://<DOMAIN>/health/live          # {"status":"ok"}
docker compose -f docker-compose.prod.yml ps   # semua healthy/up
docker compose -f docker-compose.prod.yml logs -f backend
```

Login pertama di `https://<DOMAIN>` memakai `ADMIN_EMAIL`/`ADMIN_PASSWORD`.
Buat user tim lewat menu Pengguna; provisioning tenant baru via
`POST /api/v1/platform/tenants` (akun platform admin).

## 4. Update rilis

```bash
git pull
docker compose -f docker-compose.prod.yml --env-file .env.production build
docker compose -f docker-compose.prod.yml --env-file .env.production up -d
```

Entrypoint migrasi bersifat idempoten. Untuk database berisi data yang belum
pernah pakai Alembic (tanpa tabel `alembic_version`), skemanya dicocokkan dulu:

- lengkap → di-stamp `head`;
- hanya kurang `tenant_id` di tabel tarif → di-stamp `d0f6b2c4e5a7`, lalu di-upgrade;
- kurang yang lain → backend **tidak start** dan log menampilkan tabel/kolom yang
  kurang. Backup dulu, tentukan revisi yang cocok, lalu jalankan
  `docker compose -f docker-compose.prod.yml --env-file .env.production run --rm backend alembic stamp <revisi>`
  dan `up -d` lagi.

Rollback aplikasi (tanpa DB): checkout tag sebelumnya lalu ulangi build+up.
Rollback skema: `docker compose ... run --rm backend alembic downgrade <rev>`
(**backup dulu**).

## 5. Backup harian

Cron (sebagai root):

```cron
0 2 * * * cd /opt/ai-enterprise-os && POSTGRES_USER=... POSTGRES_DB=... STORAGE_BUCKET=... ./deploy/backup.sh >> /var/log/aeos-backup.log 2>&1
```

Isi folder backup per timestamp: `postgres.dump` (format custom,
`pg_restore`) + salinan bucket MinIO. Retensi default 14 hari
(`BACKUP_KEEP_DAYS`).

Uji restore berkala (disarangan bulanan):

```bash
./deploy/restore.sh /var/backups/aeos/<timestamp>
```

## 5a. Server baru: checklist & skrip penyiapan

Belum punya server? Urutan paling cepat:

1. **Sewa VPS Ubuntu 22.04/24.04 dengan IP publik** (bukan PaaS seperti
   Railway/Render/Vercel -- interview suara butuh port UDP langsung).
   Spesifikasi: tanpa interview suara 2 vCPU / 4 GB; **dengan interview
   suara di CPU minimal 4 vCPU / 8 GB**, disk 50 GB. GPU NVIDIA opsional
   (jeda agen ~1-2 dtk vs ~10 dtk di CPU). Data kandidat (termasuk rekaman
   suara) tunduk UU PDP -- utamakan pusat data di Indonesia.
2. **DNS** (A record ke IP server): `<DOMAIN>`, `files.<DOMAIN>`, dan
   `livekit.<DOMAIN>` bila interview suara dipakai. Tunggu sampai resolve
   sebelum langkah 4 (Caddy perlu DNS untuk menerbitkan TLS).
3. **Firewall di panel provider** (security group): buka 22, 80, 443, dan
   bila interview suara: 7881/tcp, 50000-50100/udp, 3478/udp, 40000-40100/udp.
4. **Jalankan skrip penyiapan** di server:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/deuz-oss/ai-enterprise-os/main/deploy/setup-vps.sh -o setup-vps.sh
   sudo bash setup-vps.sh
   ```

   Skrip menginstal Docker, mengatur ufw, meng-clone repo ke `/opt/aeos`,
   membuat `.env.production` dengan secret acak (tidak menimpa yang ada), lalu
   build & menjalankan stack (+ profile `voice` / override GPU bila dipilih).
   Repo privat: clone manual dulu dengan deploy key, lalu jalankan skrip dari
   `/opt/aeos` (skrip memakai repo yang sudah ada).
5. **Isi `AI_BASE_URL` / `AI_API_KEY`** di `/opt/aeos/.env.production`, lalu
   ulangi perintah `up -d` yang dicetak skrip.
6. **Uji dari jaringan luar**: login `https://<DOMAIN>`, buat template mode
   suara, undang kandidat uji, dan lakukan panggilan dari HP dengan data
   seluler (bukan dari server / jaringan yang sama).

## 5b. Interview suara AI (opsional)

Mode "suara real-time" AI Interview butuh 3 layanan tambahan (LiveKit, STT
whisper, agen) yang ada di profile `voice` -- deploy biasa tidak menjalankannya.

**Prasyarat**

1. DNS record `livekit.<DOMAIN>` -> IP server (Caddy menerbitkan TLS-nya).
2. Buka port di firewall server/cloud (selain 80/443):

   | Port | Protokol | Fungsi |
   |---|---|---|
   | 7881 | TCP | WebRTC cadangan (jaringan yang blokir UDP) |
   | 50000-50100 | UDP | media WebRTC |
   | 3478 | UDP | TURN (kandidat di balik NAT ketat) |
   | 40000-40100 | UDP | relai TURN |

3. Server dengan IP publik langsung (LiveKit mendeteksinya lewat STUN,
   `deploy/livekit.yaml` -> `use_external_ip`). Di balik NAT/load balancer,
   IP yang diiklankan harus disesuaikan -- tanpa IP yang bisa dijangkau
   browser, panggilan kandidat tidak pernah tersambung.
4. `.env.production`: isi `LIVEKIT_URL=ws://livekit:7880`,
   `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` (>= 32 karakter),
   `STT_BASE_URL=http://stt-server:8000/v1`, `AI_BASE_URL`/`AI_API_KEY`
   (LLM + TTS OpenAI), disarankan `AI_AGENT_MODEL=gpt-4.1-mini`.

**Menjalankan**

```bash
# CPU (jalan di server mana pun; jeda agen ~10 dtk setelah kandidat bicara)
docker compose -f docker-compose.prod.yml --env-file .env.production --profile voice up -d --build

# GPU NVIDIA (butuh NVIDIA Container Toolkit; jeda ~1-2 dtk, bisa model whisper lebih besar)
docker compose -f docker-compose.prod.yml -f docker-compose.prod.gpu.yml \
  --env-file .env.production --profile voice up -d --build
```

Unduhan model whisper pertama (~480 MB untuk `small`) terjadi saat
transkripsi pertama dan disimpan di volume `stt_model_cache`.

**Verifikasi**

```bash
docker compose -f docker-compose.prod.yml logs livekit | grep "starting LiveKit"   # nodeIP = IP publik server
docker compose -f docker-compose.prod.yml logs ai-interview-agent | grep "registered worker"
```

Lalu buat template mode "Suara real-time", undang kandidat uji, dan lakukan
panggilan dari browser di jaringan LUAR server (mis. HP dengan data seluler)
-- uji dari dalam server/jaringan Docker tidak membuktikan konektivitas
kandidat (pelajaran uji 2026-09-26).

**Catatan**: rekaman suara kandidat adalah data biometrik (UU PDP) -- agen
menolak merekam bila `LIVEKIT_URL` mengarah ke LiveKit Cloud; tetap self-host.
Konfigurasi GPU belum diuji di mesin GPU sungguhan.

## 5c. Tugas terjadwal (cron)

Backend sengaja tidak punya scheduler di dalam proses (keputusan Fase 28).
Endpoint internal di bawah dipicu cron OS; semuanya **idempoten**.

Produksi menjalankan billing secara bawaan (`APP_MODE=commercial`,
`BILLING_RENEWAL_ENFORCEMENT=true`), sehingga cron **renewal** dan
**auto-reload** wajib dipasang: tanpa `run-renewals`, langganan yang lewat
masa bayar ditandai menunggak dan aksesnya terkunci tanpa pernah ditagih.

| Endpoint | Jadwal saran | Isi | Bila cron tidak jalan |
|---|---|---|---|
| `POST /api/v1/platform/internal/run-renewals` | harian 01:00 | **wajib di produksi** -- invoice H-7, tagih metode bayar tersimpan, retry H+1/H+3/H+7 | tenant terkunci setelah masa bayar habis |
| `POST /api/v1/platform/internal/run-auto-reload` | tiap 15 menit | **wajib di produksi** -- isi ulang saldo saat di bawah ambang & retry charge | hanya jalur reaktif saat aksi metered |
| `POST /api/v1/platform/internal/run-cycle-charge` | harian 00:30 | tutup siklus anggaran & debit snapshot | ditutup saat request tenant berikutnya |
| `POST /api/v1/platform/internal/run-weekly-digest` | Senin 07:00 | digest kepatuhan kontrak & BPJS ke admin/HR | dibuat saat admin/HR pertama membuka aplikasi minggu itu |

Tenant yang tidak boleh ditagih (mis. tenant milik operator sendiri) diberi
`billing_mode=internal` lewat `PATCH /platform/tenants/{id}/billing-mode`.
Migrasi `b2d4f6a8c0e1` sudah melakukannya untuk semua tenant lama yang belum
berlangganan saat migrasi dijalankan.

Semuanya butuh JWT **platform admin**, yang kedaluwarsa setelah
`ACCESS_TOKEN_EXPIRE_MINUTES` (default 480) -- jangan simpan token statis di
crontab; login di setiap eksekusi:

```bash
#!/bin/sh
# /etc/cron.d: 0 7 * * 1 root /opt/aeos/run-weekly-digest.sh
BASE=https://<DOMAIN>/api/v1
TOKEN=$(curl -fsS -X POST "$BASE/auth/login" -H 'Content-Type: application/json'   -d "{\"email\":\"$PLATFORM_ADMIN_EMAIL\",\"password\":\"$PLATFORM_ADMIN_PASSWORD\"}"   | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -fsS -X POST "$BASE/platform/internal/run-weekly-digest" -H "Authorization: Bearer $TOKEN"
```

## 6. Catatan operasional

- **Skema**: sumber kebenaran = Alembic. Di production `create_all`
  sengaja dimatikan; bootstrap data awal dilindungi advisory lock agar aman
  untuk beberapa worker uvicorn.
- **File**: dokumen tersimpan di MinIO (bucket `documents`). Mode disk lokal
  tetap bisa dipakai (kosongkan `STORAGE_*`) dengan menambah volume untuk
  `<DATA_DIR>/uploads` pada service backend — tapi MinIO direkomendasikan.
- **AI/TTE**: fitur nonaktif sampai `AI_BASE_URL` / `ESIGN_PROVIDER=privy`
  diisi. Webhook TTE membutuhkan URL publik:
  `https://<DOMAIN>/api/v1/esign/webhook`.
- **Role database**: runtime backend memakai role terbatas `aeos_app`
  (bukan pemilik tabel) agar Row Level Security efektif. Skrip
  `deploy/pg/init-roles.sh` hanya berjalan saat **inisialisasi volume
  pertama**; untuk volume lama, jalankan isinya manual sekali:
  `docker compose -f docker-compose.prod.yml exec -T postgres bash < deploy/pg/init-roles.sh`
  (dengan env `APP_DB_PASSWORD` terisi). Lihat [SECURITY.md](SECURITY.md).
- **Rate limit login / reset password**: aktif default (5 gagal/5 menit,
  429 + Retry-After); counter per proses — lihat [SECURITY.md](SECURITY.md).
