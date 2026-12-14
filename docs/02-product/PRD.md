# Product Requirements Document (PRD)

**Produk:** AI Enterprise OS — operating system untuk perusahaan outsourcing &
workforce umum (portofolio aplikasi modular, model bisnis ala Mekari)
**Pemilik Produk:** Brian — Head of Business & Operations
**Versi:** 3.2 · **Status:** Approved — Opsi G (subscription + saldo credit), Talent-Centric
**Terakhir diperbarui:** 2026-10-30

> **Dokumen ini adalah gabungan (reconciled) dari PRD v1.4 + patch v2.0/v2.1/
> v3.0/v3.1** yang sebelumnya tersimpan sebagai file terpisah
> (`PRD-v2.0-Internal-First.md`, `PRD-v2.1-Revisi.md`, `PRD-v3.0.md`,
> `PRD-v3.1-Revisi.md`) dan tidak pernah digabung balik ke sini. File-file
> patch itu tetap disimpan sebagai arsip sejarah keputusan, tapi PRD.md ini
> yang jadi rujukan status implementasi terkini.

> **Changelog**
> - **v3.2 (2026-10-30)** — **Sinkronisasi status dengan kode**, tanpa
>   perubahan kebutuhan produk. Sumber: `CHANGELOG.md` s/d Fase 73 dan
>   git s/d commit `96b5374`. Changelog ini sebelumnya berhenti di
>   2026-09-08 (Fase 34-35). Yang belum tercatat di sini: **Fase 36-48**
>   (ESS shift & geocoding, audit UI/UX & a11y, pola dashboard, CRM
>   gap-fill) — ✅ selesai, detail sudah ada di §5. **Fase 49-58** (RBAC
>   absensi, profil karyawan & perpanjangan kontrak, validasi rekening
>   bank, Sprint 1-4 audit desain 2026-09-15 + DES-015, audit backend &
>   uang `Decimal`, redesign Chat) — ✅ selesai, ringkasan baru di §5.
>   **Fase 59-66 AI Interview** — ✅ selesai, detail di §5, plus perbaikan
>   interview suara 2026-10-29/30 (halusinasi Whisper, suara latar,
>   rekaman saat kandidat menutup panggilan, gerbang energi STT, batas
>   durasi). **Fase 67 PoC avatar video** — 🧪 PoC, wiring CPU teruji,
>   GPU belum. **Fase 67-73 audit 2026-10-08 Phase 0-6** + putaran
>   lanjutan (10 peluang AI, cabut token saat ganti password, lock
>   dependensi) — ✅ selesai, ringkasan baru di §5. Koreksi status usang:
>   catatan "Opsi G belum diimplementasikan" di §4, header Fase 11 tanpa
>   status, header Fase 28 & 30, dan stack suara "Kokoro" di §14 (TTS OpenAI
>   sejak 2026-09-02). Heading §6 Saltab yang hilang sejak commit
>   `95cdfb7` dipulihkan. **Bagian baru §15 Backlog Terbuka.**
> - **2026-09-08** — **Fase 34-35** (lihat §5): **Geofencing absensi**
>   — radius per lokasi klien (`ClientSite`, 1 klien bisa banyak
>   cabang), `Employee.site_id` kosong = bebas/terisi = wajib dalam
>   radius, fail-open kalau site dihapus — ✅ selesai. **Klien: halaman
>   detail bertab** (Ringkasan+edit, Jobs, Karyawan, Dokumen, Portal &
>   Lokasi, Riwayat) menggantikan panel inline lama + kolom Jobs count
>   di list, dibandingkan langsung ke referensi MyOHRIS — ✅ selesai.
>   Field MyOHRIS yang di luar cakupan (Client Reference/Code/Type/
>   Industry, Fee Settings, Team) sengaja tidak ditambahkan.
> - **2026-09-07** — **Fase 29-33** (lihat §5): **Black Lists kandidat**
>   (request→approve, dari shortlist MyOHRIS item #3) — ✅ selesai.
>   **AI Interview Fase 2 percakapan suara real-time** (self-hosted
>   LiveKit+faster-whisper, TTS OpenAI setelah kualitas self-hosted
>   ditolak) — kode ditulis & wiring Docker end-to-end terverifikasi,
>   **performa masih belum divalidasi** (butuh akses server ber-GPU),
>   supersede catatan "implementasi belum dimulai" di entri 2026-09-02 di
>   bawah. **Portal ESS clock-in/out (GPS+selfie) dapat UI web** + **alur
>   pengajuan lembur karyawan** (submit→approve→rekap otomatis) — ✅
>   selesai. **Portal Klien** — link monitoring kehadiran/lembur read-only
>   tanpa akun AEOS, token persisten (beda dari token sekali-pakai
>   payroll/onboarding) — ✅ selesai. **Pipeline penempatan
>   disederhanakan** 13→11 tahap (kirim/screening klien digabung
>   `submitted`, diusulkan/disetujui klien digabung `offering`) + **celah
>   email surat penawaran/kontrak/undangan onboarding ditutup** (dokumen
>   HR sekarang benar-benar terkirim email ke kandidat, bukan cuma
>   tersimpan) — ✅ selesai. **Item #1/2/4/5 shortlist MyOHRIS** (Document
>   Center terpusat, Import Payroll batch, Email Automation per-tahap,
>   Talent Owner+reference code) **DI-DROP (keputusan eksplisit Brian,
>   2026-09-07)** — tidak jadi dieksekusi, ditutup sebagai riset tanpa
>   tindak lanjut.
> - **2026-09-02** — **AI Interview mode async teks selesai** (Fase 19,
>   lihat §5) — template+kriteria, undang kandidat, sesi publik via token,
>   skor AI + gate review manusia wajib. **Keputusan baru untuk Fase 2**
>   (percakapan suara real-time): setelah dievaluasi ulang terhadap 3 vendor
>   voice-AI (Vapi/Retell/Tavus — semua punya biaya per-menit + risiko
>   dukungan Bahasa Indonesia), diputuskan **bangun sendiri self-hosted**
>   (LiveKit+Whisper+Kokoro) — membalik rekomendasi "beli" di riset
>   arsitektur awal Fase 19, khusus untuk kapabilitas voice, bukan reversal
>   strategi AI tenant secara umum (Fase 17 tetap berlaku untuk fitur AI
>   berbasis teks). Implementasi belum dimulai.
> - **v3.1 (2026-09-01)** — **5 patch atas v3.0** (audit gap + riset arsitektur
>   pembanding, detail keputusan di `PRD-v3.1-Revisi.md`): **AI Usage
>   Metering** (`ai_usage_events`, instrumentasi sentral di `core/llm.py`,
>   16 titik panggil dilabeli `feature`) — ✅ selesai, AI sudah live pakai
>   provider berbayar (keputusan bisnis: performa dulu, biaya ditagih ke
>   klien + margin, bukan lagi self-hosted gratis). **Recruitment Pipeline
>   13-tahap** (`PlacementStatus` sourced→...→onboarded, `requires_ojt`,
>   `InterviewSchedule.interview_type`) — ✅ selesai. **Job Order field
>   tambahan** (request_id, request_date+alert 30 hari, area,
>   contract_duration, gross_salary, business_status, upload dokumen+AI
>   auto-fill) — ✅ selesai. **Job Portal** (lamaran publik guest-apply per
>   `{tenant_slug}`, `is_public`/`public_client_label` biar identitas klien
>   tersamar) — ✅ selesai. **AI Interview** (template+kriteria terpisah dari
>   instance, gate approval manusia wajib, mode async dulu bukan voice
>   real-time) — ❌ **baru riset arsitektur + desain skema, belum ada
>   kode sama sekali.** Juga (di luar 5 patch, ditemukan lewat audit
>   terpisah): 4 perbaikan accounting — reversal/void jurnal posted, hapus
>   jurnal memorial, AP aging, cek penyusutan otomatis di close checklist —
>   semuanya ✅ selesai.
> - **v3.0 (2026-08-30)** — **Restrukturisasi jadi 4 SKU metered + Foundation**
>   (menggantikan model bundle 6-aplikasi v2.0/v2.1, lihat §4): **Talent
>   Cloud** (Rp 15k/talent aktif + Rp 2k/match, AI Matching native 0-100+
>   explain, bukan add-on lagi), **Workforce Cloud** (Rp 10k/employee,
>   asuransi one-to-many `employee_insurances`, BPJS +status+kartu+valid_until),
>   **Revenue Cloud** (Rp 5k/invoice + Rp 8k/faktur, e-Faktur DJP lengkap:
>   NPWP lawan, DPP, kode transaksi, no seri unik/tenant/tahun, QR, flow
>   batal/pengganti), **Govern Cloud** (flat Rp 5-7jt, accounting Accurate.id
>   lokal — tetap §8, tidak berubah). Mode operasi per-tenant
>   (`tenants.billing_mode inherit|internal|commercial`) supaya deployment
>   yang sama bisa jalan internal & komersial berbarengan. Overview 9 widget
>   cross-bundle. Sales CRM: klien `prospek→aktif` otomatis saat placement
>   pertama. Mobile dapat tab Chat baru. Semua ✅ selesai & sinkron kode.
> - **v2.1 & v2.0 (2026-08-27/28)** — draft transisi menuju struktur v3.0 di
>   atas (bundle 6-aplikasi awal, lisensi per-app) — **digantikan penuh**
>   oleh v3.0, tidak ada sisa konten yang perlu dipertahankan terpisah.
> - **v1.4 (2026-08-25)** — **Talent Pool & CV Standardization**: setiap CV yang
>   di-upload otomatis diproses (ekstraksi teks/OCR + LLM ke skema tetap)
>   menghasilkan profil kandidat terstruktur dan **dokumen CV standar bertemplate**
>   dengan branding per tenant, melalui tahap review recruiter. Termasuk dukungan
>   OCR untuk CV hasil scan/foto sejak awal.
> - **v1.3 (2026-08-25)** — Fitur **Chat Workspace ala Slack**, gratis di semua
>   paket: channel/DM/thread/mention/notifikasi interaktif, channel otomatis per
>   entitas (job order, payrol, onboarding), dan **karyawan outsourcing ikut dengan
>   hak akses ter-scope per proyek** (hanya bisa berkomunikasi dengan sesama karyawan
>   proyek + tim Ops proyek; tidak dapat menemukan/menyebut user di luar scope).
>   Gelombang 2 = AI kolaborasi (@AEOS, rangkuman thread, digest).
> - **v1.2 (2026-08-25)** — Modul **Finance & Accounting mengadopsi konsep Accurate**
>   secara lengkap: bagan akun dinamis + template, jurnal memorial/terposting,
>   mesin auto-journal berbasis rule, modul kas-bank/pembelian/aset tetap,
>   periode & tutup buku, dimensi analisis klien/proyek, laporan lengkap —
>   plus **AI Layer akuntansi** sebagai pembeda (§8.8).
> - **v1.1 (2026-08-25)** — Repositioning dari web internal menjadi **portofolio
>   aplikasi modular yang dijual terpisah maupun paket** (model bisnis ala Mekari);
>   arah UI **Notion-style** dengan app launcher; pemisahan **payrol internal vs
>   payrol proyek**; modul **absensi** harian; **Saltab digital** (pengganti Excel
>   salary tabulasi); workflow **approval klien ber-token** dan **Payment Request (PR)**;
>   integrasi **BPJS dua sisi** (perusahaan → ditagihkan ke klien, karyawan → potongan).
> - **v1.0 (2026-08-23)** — Web internal end-to-end untuk satu perusahaan
>   outsourcing; Fase 1–6 + platform (multi-tenant, TTE, BPJS recap, ESS, mobile).

---

## 1. Ringkasan Eksekutif

Sistem operasional end-to-end untuk perusahaan outsourcing yang mencakup seluruh
siklus bisnis: **presales (sourcing calon klien → quotation → agreement) →**
akuisisi klien → onboarding & dokumen legalitas → rekrutmen (job order,
kandidat, placement) → HRD → payrol & PPh21 → finance & akunting.

**Arah v4.0 (multi-industri, direncanakan):** arsitektur modular monolith dan
model data yang ada sejak awal dirancang generik per-domain (bukan hardcode
ke industri outsourcing), sehingga produk berpotensi dipakai perusahaan di
industri lain dengan alur bisnis serupa (presales → deal → operasional).
Logika yang spesifik-industri (mis. kalkulasi PPh21/BPJS) sudah terisolasi di
modul `rates` sebagai config bertahun, bukan tertanam di kode inti — ini
memudahkan generalisasi di masa depan. Scope dokumen ini tetap fokus ke
kebutuhan outsourcing dulu; perluasan lintas-industri adalah keputusan
roadmap terpisah, bukan perubahan arsitektur mendadak.

Mulai v1.1, produk diposisikan sebagai **portofolio aplikasi modular** (model ala
Mekari):

1. Setiap aplikasi **dapat dipakai dan dijual secara mandiri** (stand-alone).
2. Saat beberapa aplikasi dipasang bersama, mereka **terintegrasi tanpa
   sinkronisasi manual** karena berbagi satu database dan satu model data.
3. Dijual **per aplikasi, dalam bundle, maupun full package**, dengan satu akun
   dan satu billing per tenant.
4. Fondasi teknis telah siap: modular monolith (modul per domain) + multi-tenant
   SaaS (`tenant_id` pada semua tabel bisnis).

## 2. Masalah yang Diselesaikan

| # | Masalah saat ini | Dampak |
|---|------------------|--------|
| 1 | Pipeline calon klien dicatat manual di spreadsheet | Prospek bocor, tidak ada visibilitas status |
| 2 | Dokumen legalitas tersebar di email/drive pribadi | Sulit diaudit, versi dokumen tidak jelas |
| 3 | Rekrutmen tanpa sistem terpusat | SLA pengiriman kandidat lambat, database kandidat tidak terpakai ulang |
| 4 | Kontrak & dokumen HR tidak terstruktur | Risiko kepatuhan saat audit klien/Disnaker |
| 5 | Payrol manual di Excel **Saltab** (salary tabulasi): impor absensi, prorata manual, komponen gaji–potongan manual | Rawan salah rumus/salin-tempel, tidak ada jejak revisi |
| 6 | Approval payrol proyek via email file Saltab ke klien; eksekusi via email Payment Request ke atasan (di PT Sinergi Performa Cipta: COO) | Lambat, status tidak terlacak, bukti approval tersebar |
| 7 | Absensi hanya rekap bulanan manual | Selisih jam kerja/lembur baru ketahuan saat payrol |
| 8 | *(baru)* Sourcing calon klien manual (cold call/email tanpa data kontak terstruktur per departemen); quotation & agreement dibuat manual di Word/Excel, dikirim via email tanpa jejak versi/approval | Waktu presales lama, tidak ada visibilitas siapa yang sudah di-approach, risiko quotation terkirim tanpa approval harga/term |
| 9 | *(baru)* Detail Job Order (benefit, jam kerja) numpang di teks bebas `description`/`requirements`, tidak ada dokumen JO ter-generate dari sistem, jadwal interview tidak tersinkron ke kalender kandidat/rekruter | Detail JO gampang terlewat/salah kutip ke offering letter, double-booking jadwal interview, kandidat lupa jadwal karena tidak ada reminder kalender |
| 10 | *(baru)* Role Operations tidak bisa akses modul karyawan sama sekali (bukan cuma dibatasi ke eksternal); tidak ada pencatatan riwayat surat peringatan; pengiriman Saltab ke klien manual tanpa jejak sistem | Ops harus minta HR tiap butuh data karyawan eksternal untuk kerja sehari-hari; riwayat SP karyawan tidak terpusat; tidak ada audit trail kapan/ke siapa Saltab dikirim |
| 11 | *(baru)* Dibanding tool existing SPC (MYOHRIS): field Job Order & Talent Pool kurang detail (klasifikasi posisi/level, riwayat kerja terstruktur, dst.), kontrak karyawan masih upload manual tanpa template, halaman Employee belum ada riwayat mutasi/vaksin/kontak darurat, dan belum ada program referral karyawan | Data kandidat/karyawan kurang terklasifikasi untuk pelaporan, pembuatan kontrak lambat & rawan salah kutip, riwayat karyawan tersebar/tidak tercatat, sourcing kandidat kehilangan jalur rujukan internal |
| 12 | *(baru)* Model bundle-gating (Opsi F) menghambat UX (tenant harus commit beli sebelum coba) dan development frontend (cek lisensi per-Cloud tersebar di banyak halaman); Govern Cloud di-price 15-20x lebih mahal dari produk acuannya sendiri (Accurate Online) tanpa validasi pasar | Adopsi produk lambat, kompleksitas kode tidak perlu, risiko ditolak calon klien yang familiar harga pasar akunting |

## 3. Pengguna & Peran

| Peran | Deskripsi | Fitur utama |
|-------|-----------|-------------|
| Admin | Owner / IT | Semua modul + manajemen user + lisensi aplikasi |
| Business Dev | Sales/presales | Sourcing & kelola kontak lead (multi-kontak per perusahaan: procurement/HR/trade marketing), pipeline, data klien, generate & kirim quotation (approval wajib sebelum terkirim), generate agreement, upload dokumen legalitas |
| Recruiter | Tim rekrutmen | Job order, kandidat, onboarding karyawan |
| HR | Personalia | **Karyawan internal**: kontrak, dokumen pegawai, absensi internal, **payrol internal** |
| Operations | Operasional proyek | **Karyawan outsourcing**: monitoring penempatan, absensi outsourcing, **Saltab/payrol proyek**, approval klien, **Payment Request proyek** |
| Finance | Keuangan | Eksekusi PR, invoice, pajak, aging/overdue, cash flow |
| Management | Direksi | Overview ringkasan + **approver rantai PR** (configurable per tenant; contoh: COO) |
| Karyawan (ESS) | Internal & outsourcing | Portal Saya: slip gaji, absensi/cuti, profil, **chat ter-scope proyek** |
| Tenant Admin *(baru)* | Pemilik/admin perusahaan outsourcing pelanggan SaaS | Kelola lisensi aplikasi, user, billing tenant sendiri |

**Pembatasan proses payrol (aturan bisnis inti v1.1):**

```
Karyawan INTERNAL                    Karyawan OUTSOURCING (proyek)
dihitung oleh HR                     dihitung oleh Operations
  → Payrol Internal                   → Payrol Proyek per klien
  → PR diajukan HR                    → approval kalkulasi oleh KLIEN
  → approve atasan → Finance          → PR diajukan Ops → approve atasan → Finance
```

HR tidak otomatis melihat payrol proyek, dan sebaliknya (RBAC per jenis run).

## 4. Portofolio Aplikasi & Packaging — 4 Cloud Metered *(v3.0, menggantikan bundle 6-aplikasi v1.4/v2.0/v2.1)* ✅

> **⚠️ DIGANTIKAN OLEH OPSI G (§4.4), keputusan 2026-09-04 —
> diimplementasikan lewat Fase 28 (2026-09-05, ADR-0007); sebagian item
> pembayaran masih terbuka (§15).** Guard lisensi per-SKU sudah diganti
> `require_active_subscription()` (`core/security.py`). Mode operasi
> §4.1 (`billing_mode`) tetap dipakai: tenant `internal` melewati guard
> langganan. Gate & tarif per-Cloud di §4.3 tidak berlaku lagi dan
> dipertahankan sebagai catatan model sebelumnya (Opsi F). *(Status
> diperbarui 2026-10-30; teks lama menyebut Opsi G "belum
> diimplementasikan" dan §4.1-4.3 "berjalan di production sekarang".)*

Sejak v3.0 (2026-08-30), packaging direstrukturisasi dari 7 aplikasi berlisensi
independen menjadi **Foundation gratis + 4 SKU metered ("Cloud") + AI Add-on**
— lebih dekat ke model konsumsi (bayar sesuai pakai) daripada kursi/lisensi
statis, dan lebih jujur secara bisnis: Talent Cloud menagih per record kandidat
yang tenant SIMPAN + per klik Match yang tenant JALANKAN (bukan jualan
kandidat — kandidat tetap milik tenant, di-upload sendiri via `POST
/talentpool/intake`).

### 4.1 Mode Operasi — Internal vs Komersial per Tenant

Satu deployment yang sama bisa melayani tenant internal (semua fitur aktif
tanpa cek lisensi) dan tenant SaaS berbayar (lisensi per SKU) berbarengan:

| Level | Config | Efek |
|---|---|---|
| Global default | `APP_MODE=internal\|commercial` (`.env`, `backend/app/core/config.py`) | Fallback kalau tenant tidak override |
| Per-tenant override | `tenants.billing_mode: inherit\|internal\|commercial` (`PATCH /platform/tenants/{id}/billing-mode`, platform_admin saja) | `internal` → bypass guard lisensi walau `APP_MODE=commercial` global; `commercial` → tetap enforce walau global `internal` |

Urutan guard (`core/security.py`): `billing_mode=internal` menang duluan →
baru `billing_mode=commercial` → baru fallback `APP_MODE` global. Tenant
`default` (dev/demo) di-seed `internal` (full akses tanpa lisensi).

### 4.2 Foundation — Gratis, Selalu Aktif (semua tenant)

| Kapabilitas | Isi |
|---|---|
| Overview | `GET /overview` (+ `/overview/personal` role-aware) — 9 widget lintas Cloud, lihat §8 |
| Chat Workspace | Channel/DM/thread ala Slack (§9) — gratis di semua paket, platform capability untuk engagement |
| Pages | Notion-style docs (`/pages`) |

### 4.3 Empat SKU Metered

| Cloud | Modul kode (`apps.py`) | Isi utama | Skema tagihan | Bergantung ke |
|---|---|---|---|---|
| 🎯🧲 **Talent Cloud** | `sales_crm` + `recruitment` | Pipeline lead, klien (auto `prospek→aktif` saat placement pertama), Job Order (pipeline 13-tahap §5), Talent Pool + CV standar, **AI Matching native 0-100+explain** (bukan add-on lagi), Job Portal publik, jadwal interview, offering (esign), onboard, **Quotation generator (template visual, gratis)**, **Agreement generator (template visual, gratis)** | Rp 15rb / talent aktif / bulan + Rp 2rb / eksekusi match **+ Rp 8rb / e-signature request (Privy, khusus agreement klien — pass-through cost + margin)** | — (standalone) |
| 💼 **Workforce Cloud** | `people_ops` | Karyawan, kontrak, dokumen legal, BPJS (no+status+kartu+`valid_until`), **asuransi one-to-many** (`employee_insurances`: provider/no polis/status/valid_until/kartu), absensi, ESS portal, TTE | Rp 10rb / employee aktif / bulan | — (standalone) |
| 📊 **Revenue Cloud** | `payroll` + `finance` | Payrol dua jalur (saltab, BPJS dual-side, PPh21, bukti potong), invoice, **e-Faktur DJP lengkap** (NPWP lawan, DPP, kode transaksi, no seri unik/tenant/tahun, QR, flow kirim/batal/pengganti), aging, cash flow, Payment Request | Rp 5rb / invoice + Rp 8rb / faktur DJP + base Rp 1jt/bulan | `workforce` |
| 🏛️ **Govern Cloud** | `accounting` | Setara Accurate.id: bagan akun dinamis, jurnal memorial→posted, mesin auto-journal, kas-bank, pembelian, aset tetap, periode & tutup buku, laporan lengkap + AI akuntansi (§8) | Flat Rp 5-7jt / bulan | `revenue` |
| ✨ **AI Add-on** | `ai_addon` | `@AEOS` lintas app, RAG kontrak, forecast (matching sudah native di Talent, bukan di sini lagi) | Rp 300 / 1.000 token (diukur nyata via `ai_usage_events`, lihat Fase 17 §5) | — |

**Contoh tagihan** (80 talent aktif, 80 employee, 5 invoice, 5 faktur/bulan):

| Paket | SKU included | Estimasi/bulan |
|---|---|---|
| Starter | Foundation + Workforce | ~Rp 800rb |
| Growth | Starter + Talent | ~Rp 2,02jt |
| Scale | Growth + Revenue | ~Rp 3,09jt |
| Enterprise | Scale + Govern | ~Rp 10,09jt |

Trial 14 hari per SKU (base Rp 1jt untuk Revenue Cloud tetap berlaku saat trial). Upsell in-product: nav menyembunyikan Cloud nonaktif, halaman menampilkan ajakan install/trial.

### 4.4 Opsi G — Model Komersial Baru *(keputusan 2026-09-04, diimplementasikan Fase 28; lanjutan 2026-10-31 — backend + UI tenant, lihat §15)*

**Masalah dengan Opsi F (§4.1-4.3) yang memicu perubahan ini:** (1)
bundle-gating menghambat UX — tenant harus commit beli dulu sebelum
bisa coba; (2) menghambat development frontend — hampir tiap
halaman/komponen perlu logic "apakah Cloud ini dilisensikan"; (3)
Govern Cloud di-price flat Rp5-7jt/bulan padahal produk acuannya
sendiri (Accurate Online) dijual retail ~Rp300rb/bulan — gap 15-20x
yang belum pernah diuji pasar.

**Prinsip inti:** semua fitur di semua kategori (§4.4.2) terbuka
penuh untuk tenant `commercial` — **tidak ada lagi gate per-SKU**.
Monetisasi lewat **saldo credit** dari subscription bulanan + top-up
manual, mirip pola Claude Pro/Max.

#### 4.4.1 Tiga Tier Subscription

| Tier | Subscription/bulan | Saldo credit/bulan | Akunting |
|---|---|---|---|
| 1 | Rp 500rb | Rp 500rb | Tidak termasuk — Rp 300rb/user tambahan bila diminta |
| 2 | Rp 2jt | Rp 2jt | Gratis 1 user |
| 3 | Rp 5jt | Rp 5jt | Gratis s.d. 5 user — user ke-6 dst. Rp 300rb/user |

Rp 300rb/user = harga retail asli Accurate Online (pass-through,
tidak di-markup — margin dari value tambahan AI & integrasi
lintas-modul). "Gratis" hanya berlaku untuk **akses dasar** akunting
(CoA, jurnal, laporan) — fitur AI di dalamnya (OCR, rekonsiliasi,
asisten tutup buku, NL→SQL, narasi eksekutif, prediksi pembayaran,
deteksi anomali) tetap motong saldo credit yang sama, tarif token
sama dengan AI Add-on (Rp 300/1k token, §4.3).

Saldo dari subscription **reset tiap bulan** (tidak rollover). Saldo
dari **top-up manual TIDAK reset**, disimpan terpisah. Prinsip harga:
pay-per-metered di baliknya untuk semua tier — tier cuma menentukan
saldo awal & bonus, bukan tarif metered dasar.

**Auto-reload**: Rp 100rb per trigger, **tanpa `monthly_reload_cap`**
(unlimited) — keputusan sadar, tidak ada titik otomatis yang memaksa
cek manual pemakaian tak wajar.

#### 4.4.2 Restrukturisasi Kategori — Hilangkan Branding "Cloud"

Nama "Talent/Workforce/Revenue/Govern Cloud" **dihapus dari UI**
(nama modul kode `apps.py` TIDAK berubah — murni perubahan label &
pengelompokan tampilan). Diganti 5 kategori berdasarkan fungsi nyata:

| Kategori baru | Isi | Asal (§4.3 lama) |
|---|---|---|
| **CRM** | Pipeline, Klien, Quotation, Agreement, Lead Sourcing | Talent Cloud (sebagian) |
| **Recruitment** | Job Orders, Talent Pool (termasuk tab Candidates per-JO), AI Interview, Black Lists | Talent Cloud (sebagian) |
| **Workforce** | Karyawan, kontrak, BPJS+asuransi, Absensi, ESS, TTE, **Payroll** (Saltab, PPh21) | Workforce Cloud + Payroll dari Revenue Cloud |
| **Finance & Accounting** | Invoice, e-Faktur, Kas-Bank, Pembelian, Aset Tetap, Payment Request + Tutup Buku, Jurnal, Laporan, Tanya-Laporan AI | Sisa Revenue Cloud + seluruh Govern Cloud |
| **Administration** | Settings, **Rate Configuration** (rename dari "Tarif & Rate": tarif PPh21/BPJS/bank) | Settings lama + Tarif&Rate dari Revenue Cloud |

Asumsi kerja (koreksi bila salah): Chat tetap top-level di luar 5
kategori; dashboard saldo credit (§4.4.4) masuk Administration.

#### 4.4.3 Dampak ke Frontend & Desain

Detail lengkap sudah diterapkan ke `docs/design/design.md` §7. Inti:
checklist "cek lisensi per-Cloud" di setiap halaman **dihapus**
seluruhnya. Yang tersisa cuma 2 kategori state: permission-denied
(RBAC, tidak berubah) dan indikator saldo credit (BARU, wajib —
header + halaman detail, 3 state Normal/Peringatan/Habis).

#### 4.4.4 Model Data Baru

```
TenantSubscription: tier, monthly_fee, included_budget, cycle_start_day, auto_renew
TenantBudgetCycle (reset bulanan): included_budget, consumed, remaining
TenantCreditAccount (TIDAK reset): balance, auto_reload_enabled,
  auto_reload_threshold, auto_reload_amount(=100rb), monthly_reload_cap(=null/unlimited)
CreditTransaction (ledger): type, amount, ref_event, balance_after
```
Urutan potong saat event metered: `TenantBudgetCycle.remaining` →
`TenantCreditAccount.balance` → trigger auto-reload → kalau semua
buntu, blokir transaksi metered berikutnya.

Halaman detail billing: breakdown **per-fitur** (Quotation Rp X,
E-signature Rp Y, AI OCR Rp Z), bukan per-kategori.

#### 4.4.5 Halaman Pembayaran & Payment Gateway

Self-service (tenant urus sendiri, bukan manual oleh Sales/Ops Aeos).
**Gateway: Xendit** (untuk sementara — produk Subscriptions bawaan
cocok untuk fixed+usage-based billing sekaligus, dunning/retry lebih
matang dari Midtrans).

**Kendala teknis**: auto-reload cuma jalan untuk tenant dengan
kartu/GoPay ter-tokenisasi — QRIS/VA/e-wallet lain sekali-bayar,
tidak mendukung penarikan otomatis. Tenant QRIS/VA-only harus top-up
manual tiap kali habis; UI wajib jelaskan syarat ini di depan.

**Kebijakan kegagalan pembayaran (2 skenario beda keparahan):**

| Skenario | Kondisi | Efek |
|---|---|---|
| Subscription jatuh tempo gagal | Perpanjangan bulanan ditolak | **Berhenti total** — tanpa akses sampai dibayar |
| Auto-reload gagal | Subscription masih aktif, cuma kuota ekstra gagal ditarik | **Cuma fitur metered diblokir** — data & fitur dasar tetap bisa diakses |

Opsi bayar tahunan dengan diskon: perlu ada (besaran diskon belum
diputuskan — sengaja ditunda, bukan blocker). Kwitansi format resmi
diperlukan (kewajiban pajak Aeos sendiri sebagai penjual jasa SaaS,
beda dari e-Faktur yang untuk klien Aeos menagih ke klien MEREKA).
Platform admin melihat status pembayaran semua tenant dengan
**memperluas `PlatformTenants.tsx` yang sudah ada**, bukan halaman baru.

## 5. Ruang Lingkup per Fase

Fase 1–6 (MVP presales → akunting, AI layer) dan platform awal (multi-tenant,
TTE sandbox PrivyID, rekap BPJS, ESS, kerangka mobile) — **✅ selesai**; detail
lihat [FEATURE_ROADMAP](FEATURE_ROADMAP.md). Lanjutan:

### Fase 7 — Platform Multi-App & UI Notion — ✅ Selesai (2026-08-25)

**Entitlement & lisensi**
- App registry: daftar aplikasi + metadata + grafik dependensi (single source of truth). ✅ `backend/app/core/apps.py`
- Lisensi per tenant di modul `platform`: status `trial/active/expired` per app,
  aktivasi trial mandiri, perpanjangan/upgrade dari dalam produk. ✅ Trial 14 hari sekali per app (`POST /apps/{key}/trial`);
  pengaturan langganan oleh platform admin via editor lisensi halaman Tenant.
  *Catatan perilaku: tenant hasil provisioning baru mulai tanpa lisensi; tenant default/dev full package.*
- Guard backend: endpoint app tanpa lisensi → `403`; guard frontend: nav dinamis +
  halaman upsell "Tambah aplikasi". ✅ Guard via `include_router(dependencies=...)`;
  webhook e-sign tetap terbuka. *Catatan arsitektur (ADR menyusul): `/payroll` & `/bpjs`
  sementara di-guard utuh ke HR & Payroll — Fase 9 memecah guard per `run_type`.*
- App Launcher (grid aplikasi ala Mekari) sebagai gerbang navigasi. ✅ Halaman "🚀 Aplikasi".

**Design system Notion-style**
- Token desain: Inter; teks hangat `#37352F`; border/hover sangat halus; radius 4–6px;
  sidebar abu lembut; dark mode paralel. ✅ CSS variables + retro-fit kelas lama.
- Shell baru: sidebar (workspace switcher, grup aplikasi, page tree), topbar
  breadcrumb, judul halaman emoji besar, properti metadata, view tabel/papan,
  callout block, **command palette ⌘K** lintas aplikasi. ✅ kecuali page tree
  (ditunda — belum ada konsep page user-generated) dan emoji besar baru di sebagian halaman.
- Aksen warna per aplikasi di atas satu design system yang sama. ✅
- View tabel/papan: ✅ Pipeline (kanban + pindah tahap); *(catatan usang: rencana "Kandidat menyusul" di sini superseded 2026-09-05 — jadi tab "Candidates" di JobOrderDetail, bukan halaman/board terpisah, lihat §13)*
- Callout block ✅ · Properti metadata ✅ (detail lead & karyawan terpilih).
- Referensi visual: `docs/design/mockup-notion-ui.html` (mockup statis, dihapus
  dari repo setelah implementasi selesai — sudah tidak diperlukan sebagai
  referensi, desain final ada di kode `frontend/src/`).

### Fase 8 — Absensi — ✅ Selesai (2026-08-25)

- Model harian `AttendanceRecord`: tanggal, clock-in/out, jam lembur, status
  `hadir/terlambat/izin/sakit/cuti/alpa/libur/dinas-luar`, sumber `manual/impor/mobile`.
- Sumber prioritas: **impor CSV mesin fingerprint** (template + laporan baris gagal);
  input manual; mobile GPS+selfie menyusul (memanfaatkan app Flutter); pengajuan
  cuti/izin yang di-approve di ESS otomatis menjadi record absensi.
- Rekap bulanan (`AttendanceSummary`) menjadi **artefak agregasi otomatis**, bukan tempat input.
- Validasi dua jalur: internal → **HR**; outsourcing → **Operations**.
  Rekap tervalidasi menjadi masukan Saltab.

### Fase 9 — Payrol Dua Jalur, Saltab Digital, PR & Invoice — ✅ Selesai (2026-08-26)

- `Employee.employment_type` = `internal | eksternal`; `PayrollRun.run_type` =
  `internal | proyek`; run proyek **per klien per periode**. ✅
- State machine payrol proyek:
  `DRAFT → SUBMITTED_TO_CLIENT → CLIENT_REJECTED (→DRAFT) → CLIENT_APPROVED → FINANCE_PROCESSING → FINALIZED`
  Payrol internal: `DRAFT → FINANCE_PROCESSING → FINALIZED`. ✅
- Approval klien via **link ber-token** (tanpa akun): ringkasan Saltab per klien,
  tombol approve/reject + nama & catatan, kedaluwarsa token, tercatat di audit.
  Export Excel/PDF tetap tersedia sebagai lampiran email (fallback proses lama). ✅
- **Saltab digital** grid editable + ekspor Excel/PDF/CSV; BPJS dua sisi. ✅
- **Payment Request (PR)** di modul finance dengan **rantai approval multi-level
  configurable per tenant** (`GET|PUT /payment-requests/approval-chain`) — tiap tahap
  user spesifik atau peran; jejak keputusan per tahap; tanpa rantai = management/
  admin mana pun. Detail §7. ✅
- Invoice proyek otomatis saat `CLIENT_APPROVED` (rincian §6). ✅
- Jurnal otomatis saat `FINALIZED` via mesin auto-journal Fase 10
  (internal: beban gaji/BPJS; proyek: piutang ke klien). ✅

### Fase 10 — Finance & Accounting ala Accurate — ✅ Selesai (2026-08-26)

Menggantikan modul akunting minimal dengan konsep setara Accurate Online,
ditambah dimensi analisis dan AI layer sebagai pembeda. Spesifikasi penuh di §8;
ringkas:

- Bagan akun dinamis (tabel + template default jasa outsourcing, CRUD per tenant). ✅
- Jurnal umum dengan status memorial → terposting; semua modul membentuk jurnal
  lewat mesin auto-journal berbasis rule config (idempoten per dokumen sumber). ✅
- Modul transaksi: kas & bank (rekonsiliasi), pembelian (bill vendor),
  aset tetap (penyusutan bulanan otomatis); penjualan = invoice; payroll dari Fase 9. ✅
- Periode akuntansi bulanan + tutup buku (lock, jurnal ikhtisar, audit bila dibuka ulang). ✅
- Dimensi analisis klien/proyek pada baris jurnal → **laba rugi per kontrak**. ✅
- Laporan: buku besar, neraca saldo bulanan, laba rugi (bulan/YTD/per klien),
  neraca, arus kas tidak langsung, aging piutang, mutasi aset tetap. ✅
- **AI akuntansi (pembeda)**: auto-kategori + OCR, rekonsiliasi bank cerdas,
  asisten tutup buku, tanya-laporan natural language, narasi eksekutif otomatis,
  prediksi pembayaran klien, deteksi anomali/kepatuhan (§8.8). ✅

### Fase 11 — Chat Workspace ala Slack *(gratis)* — ✅ Selesai (2026-08-25); presence/typing indicator menyusul (lihat §15 butir 7), scale-out Redis pub/sub opsional

Real-time chat untuk seluruh pengguna — pendorong kolaborasi sekaligus engagement.
Spesifikasi penuh di §9; ringkas:

- Channel publik/private, DM & group DM, **broadcast channel** (khusus
  pengumuman: hanya tim Ops yang bisa posting), thread reply, emoji reaction,
  mention (@user/@channel/@here), edit/hapus pesan, unread badge, pencarian.
- **Channel otomatis per entitas**: job order (`#jo-…`), payrol per periode
  (`#payroll-{bulan}`, thread per klien), onboarding karyawan baru.
- **Notifikasi interaktif**: event sistem menjadi pesan dengan tombol aksi —
  approval PR, approve/reject klien, alert SLA job order — aksi divalidasi ulang
  di server saat ditekan.
- **Karyawan outsourcing ikut, dengan hak akses ter-scope** (detail §9.2):
  hanya channel proyeknya + DM dengan sesama karyawan se-proyek dan tim Ops
  proyek tersebut; tidak dapat menemukan/menyebut/menghubungi siapa pun di
  luar scope (Finance, Direktur, dst.) — dipaksakan di server, bukan hanya UI.
- Keanggotaan channel proyek tersinkron otomatis dari data placement.

### Fase 12 — AI Kolaborasi — ✅ Selesai (2026-08-26)

Setelah dasar chat stabil: asisten **@AEOS** via DM (RAG lintas aplikasi),
rangkuman thread panjang, digest harian channel, slash command (`/pr`, `/cuti`,
`/jo`), routing pertanyaan ke tim/peran yang tepat. Detail §9.6.

### Fase 13 — Talent Pool & CV Standardization — ✅ Selesai (2026-08-26)

Semua kandidat ("talent pool") distandarkan otomatis agar informasi seragam,
bisa dicari/difilter, dan siap dikirim ke klien dengan format konsisten.
Spesifikasi penuh di §10; ringkas:

- Upload CV (PDF/DOCX/**hasil scan/foto via OCR**) → ekstraksi + LLM ke
  **skema tetap** → draft profil terstruktur + **dokumen CV standar**.
- Dokumen CV dirender dari template dengan **branding per tenant**
  (logo, warna, footer) — nilai profesional saat submission ke klien.
- **Review step wajib**: field ber-confidence rendah ditandai; recruiter
  koreksi → finalize. File asli selalu tersimpan untuk audit.
- Screening & matching AI yang sudah ada beralih memakai data terstruktur
  (lebih akurat dan lebih murah daripada mengirim teks CV mentah).

### Fase 14 — Restrukturisasi 4-Cloud Metered (v3.0) — ✅ Selesai (2026-08-30)

Detail bisnis penuh di §4. Highlight teknis:

- **AI Matching native** 0-100+explain, native di Talent Cloud (bukan add-on
  lagi): `POST /recruitment/job-orders/{jo_id}/match` — embedding cosine +
  rules (domisili, readiness, expected salary) + LLM rerank, sumber dari
  `CvIntake.extracted` terstruktur (bukan teks CV mentah).
- **Asuransi one-to-many** (`employee_insurances`: provider, no polis,
  status, `valid_until`, kartu+polis object key) menggantikan field asuransi
  tunggal lama; BPJS tambah `status`+`card_key`+`valid_until` per jenis.
- **e-Faktur DJP lengkap**: `tax_invoice_no`, status faktur (`belum_buat` →
  `draft` → `menunggu_approval` → `terkirim_djp` → `approved`/`ditolak` →
  `dibatalkan`/`pengganti`), NPWP+nama+alamat lawan transaksi, DPP, kode
  transaksi, no seri unik per tenant per tahun, QR, payload TEXT tersimpan;
  simulasi lokal tanpa hit DJP kalau `efaktur_provider` kosong.
- **Overview 9 widget** lintas Cloud + `GET /overview/personal`
  role-aware; **Mode Operasi per-tenant** (§4.1); klien `prospek→aktif`
  otomatis saat placement pertama (idempoten, audit).
- **Mobile**: tab Chat baru di aplikasi Flutter (talent tetap desktop-only).

### Fase 15 — Recruitment Pipeline 13-Tahap + Job Order Field Tambahan — ✅ Selesai (2026-09-01)

Detail keputusan bisnis di `PRD-v3.1-Revisi.md` Patch 2+3 (patch v3.1
sekarang tergabung di sini). Alasan: pipeline rekrutmen v3.0 ("3 action:
interview/offering/onboard") terlalu kasar dibanding alur operasional nyata.

- `PlacementStatus` (bukan `CandidateStatus` — satu kandidat bisa dikejar
  untuk >1 JO sekaligus dengan tahap berbeda) diperluas 4→13 nilai:
  `sourced → screening → interview_rekruter → disubmit → dikirim_ke_klien →
  screening_klien → interview_klien → ojt → proposed → accepted → onboarded`
  (+ `rejected`/`cancelled` terminal dari tahap manapun).
- `JobOrder.requires_ojt` (per-JO, bukan per-klien — posisi klien yang sama
  bisa beda kebijakan OJT); UI skip tahap OJT kalau `False`.
- `InterviewSchedule.interview_type` (internal/klien) — 1 kandidat bisa
  punya jadwal internal & klien yang jelas beda perannya.
- **Job Order — field operasional tambahan**: `request_id` (auto-generate
  `JO/{tahun}/{urutan}` kalau klien tidak kasih), `request_date` + alert
  stale ≥30 hari masih `open`, `area`, `contract_duration_months`,
  `gross_salary` (field baru, terpisah dari `salary_min/max` yang tetap
  dipakai AI Matching), `business_status` (Open/OnHold/Cancel/Filled —
  konsep terpisah dari status pipeline di atas, bukan pengganti).
- **Upload dokumen Job Order** ("Manpower Requisition" fisik) → AI
  auto-fill field JO (pola sama seperti CV Intake); dokumen sumber
  tersimpan, bisa dilihat lagi lewat klik Request ID di tabel JO.

### Fase 16 — Job Portal: Lamaran Publik — ✅ Selesai (2026-09-01)

Detail di `PRD-v3.1-Revisi.md` Patch 5. Sumber sourcing kandidat baru selain
Talent Pool internal: kandidat apply sendiri ke lowongan yang di-post publik.

- Guest-apply tanpa akun (kandidat AEOS tidak pernah punya akun `User`) via
  `invite_token`-style link, ke `JobOrder` yang ditandai `is_public=True`.
- Portal per-tenant (`/careers/{tenant_slug}`) — sejalan sifat white-label
  AEOS, bukan satu marketplace gabungan lintas-tenant.
- `public_client_label` menyamarkan nama klien asli di lowongan publik
  (kebutuhan nyata: dokumen Job Order internal SPC eksplisit mensyaratkan
  identitas klien disembunyikan dari lowongan publik).
- Screening question custom per JO mengurangi beban tahap `screening`
  manual (Fase 15) untuk lamaran yang masuk lewat jalur ini.
- Reuse penuh pipeline `CvIntake` (ekstraksi CV) yang sudah ada — tidak ada
  duplikasi logic ekstraksi antara jalur staf dan jalur publik.

### Fase 17 — AI Usage Metering — ✅ Selesai (2026-09-01)

Detail di `PRD-v3.1-Revisi.md` Patch 1. Prasyarat wajib sebelum fitur AI
apa pun ditambah lagi (termasuk Fase berikutnya, AI Interview) — SKU **AI
Add-on** (§4.3) sudah dijanjikan harga per-token sejak v3.0, tapi sampai
sebelum fase ini tidak ada satu pun mekanisme yang benar-benar menghitung
pemakaian token per tenant.

- Tabel `ai_usage_events` (tenant, feature, model, token in/out, status,
  `cost_idr` best-effort/nullable) diinstrumentasi **sentral** di satu
  titik pemanggilan AI (`core/llm.py`), bukan manual di tiap titik panggil
  — 16 titik panggil AI di 8 modul otomatis ikut terinstrumen, tak satu
  pun bisa lupa.
- Token mentah jadi sumber kebenaran (harga vendor berubah-ubah; dihitung
  ulang jadi Rupiah kapan saja tanpa migrasi data).
- Konsekuensi langsung: AI sekarang genuinely aktif di lingkungan produksi
  (pakai model berbayar/frontier — keputusan bisnis eksplisit: performa
  dulu, biaya ditagih ke klien + margin, bukan lagi self-hosted gratis).

### Fase 18 — Accounting: Reversal, Hapus Memorial, AP Aging, Cek Penyusutan — ✅ Selesai (2026-09-01)

Bukan bagian dari patch v3.1 manapun — ditemukan lewat audit terpisah
terhadap 8 area accounting, disatukan di sini karena masing-masing kecil.
Detail teknis di §8 (accounting tetap §8 v1.4, keempat fixed ini
melengkapinya):

- **Reversal/void jurnal posted** (`POST /journal/{id}/reverse`) — gap
  prioritas tertinggi: sebelumnya tidak ada cara membalik jurnal `posted`
  selain koreksi manual tanpa jejak. Jurnal asli TIDAK pernah diedit/dihapus
  (higiene akuntansi standar) — reversal selalu entri BARU dengan
  debit/kredit tertukar per baris.
- **Hapus jurnal memorial** (`DELETE /journal/{id}`) — draft yang batal
  sekarang bisa dibersihkan; jurnal `posted` tetap ditolak (pakai reversal).
- **AP aging** (`GET /cashbank/bills/aging`) — utang vendor jatuh tempo per
  bucket 1-30/31-60/>60, mencerminkan aging piutang (§8.7) yang sudah lama
  ada di sisi AR.
- **Cek penyusutan otomatis** — checklist tutup buku (§8.8 #3) sekarang
  memperingatkan aset tetap yang belum disusutkan periode berjalan
  (severity warning, tidak memblokir closing); plus endpoint batch
  `POST /assets/depreciate-period` supaya tidak perlu klik aset satu-satu.

### Fase 19 — AI Interview, Mode Async Teks — ✅ Selesai (2026-09-02)

Kapabilitas penilaian kandidat berbasis AI di bawah Talent Cloud, pelengkap
`InterviewSchedule` manual yang sudah ada. Detail keputusan di
`PRD-v3.1-Revisi.md` Patch 4.

- 2 entitas: `AIInterviewTemplate` (definisi: pertanyaan bertipe + kriteria
  penilaian) terpisah dari `AIInterviewResponse` (instance per kandidat,
  akses via token tanpa akun — pola sama seperti Job Portal).
- **Mode async teks**: kandidat baca pertanyaan → ketik jawaban di halaman
  publik tanpa login (`/ai-interview/session/{token}`) → submit → AI menilai
  otomatis begitu submit (skor per-kriteria + narasi), tercatat di
  `ai_usage_events` (Fase 17) seperti fitur AI lain.
- Skor AI **wajib** direview manusia (`review_status`) sebelum final —
  tidak pernah otomatis jadi keputusan hire/reject, mengikuti prinsip
  `CONFIDENCE_THRESHOLD` yang sudah dipakai di CV Intake.
- Sisi staf (`/ai-interview`): CRUD template, builder pertanyaan/kriteria,
  undang kandidat (email otomatis), panel review skor.

**Belum termasuk** (lihat "Berikutnya" di bawah): mode rekaman
audio/video dan percakapan suara real-time — keduanya cuma nilai enum
`mode` yang disiapkan, belum ada implementasi.

### Fase 59 — AI Interview: Fondasi Kepatuhan (Fase 0 roadmap) — ✅ Selesai (2026-09-24)

Prasyarat wajib sebelum fitur rekaman suara (roadmap AI Interview Fase 2–3).
Dasar: UU No. 27/2022 (PDP) -- rekaman suara berpotensi **data biometrik**
(data pribadi spesifik, butuh persetujuan khusus) -- dan EU AI Act yang
melarang pengenalan emosi di konteks kerja/rekrutmen sejak Feb 2025.

- **Persetujuan kandidat**: halaman sesi publik menampilkan ketentuan
  (versi `CONSENT_VERSION` di `ai_interview/service.py`) sebelum interview.
  Backend menolak start/jawab/submit/voice (403) sampai
  `POST /ai-interview/session/{token}/consent` dipanggil; waktu & versi
  disimpan per respons (`consent_given_at`, `consent_version`) + audit log.
  **Teks ketentuan berubah = naikkan `CONSENT_VERSION`.**
- **Penarikan persetujuan**: `POST .../withdraw-consent` menghapus jawaban,
  transkrip, skor & narasi AI, catatan review; link terkunci (410); staf
  tidak bisa menilai/mereview data yang sudah dihapus (409).
- **Retensi**: `ai_interview_settings.retention_days` per tenant (default
  180, rentang 30–730, ubah = role management). Pembersihan berjalan
  otomatis setiap daftar respons dibuka + `POST /ai-interview/retention/run`.
  Baris & status respons tetap ada sebagai jejak proses (`data_purged_at`,
  `purge_reason`). **Fase rekaman nanti WAJIB ikut menghapus objek audio di
  `_purge_content()`.**
- **Batas keras: AI hanya menilai ISI jawaban.** Tidak ada skor dari emosi,
  nada suara, intonasi, aksen/logat, kefasihan/kecepatan bicara, jeda,
  ekspresi, atau bahasa tubuh. Ditegakkan di dua tempat: kriteria template
  yang menyebut sinyal tersebut ditolak saat disimpan
  (`FORBIDDEN_CRITERIA_TERMS` di `schemas.py`), dan prompt penilaian
  melarangnya eksplisit. Alasan: dilarang EU AI Act, dan metrik cara bicara
  mendiskriminasi penutur daerah & penyandang gangguan bicara.

### Fase 60 — AI Interview: Turn Detector, Rubrik Berbukti, Review (Fase 1 roadmap) — ✅ Selesai (2026-09-24)

- **Turn detector lokal** di agen suara (`agent/main.py`):
  `inference.TurnDetector(version="v1-mini")` -- model audio in-process
  (mendukung "id", ±28 ms/prediksi di CPU, terbukti jalan `--network none`).
  `version` WAJIB dipaksa: default library memilih "v1" yang lewat gateway
  LiveKit Cloud di mode dev. Endpointing dilonggarkan untuk interview
  (`min_delay` 0.8 / `max_delay` 6.0 dtk) supaya jeda berpikir kandidat tidak
  dipotong. STT dipaksa `language="id"`. Dependensi dipin `~=1.7.1`.
  Kalibrasi endpointing **belum diuji dengan kandidat sungguhan**.
- **Rubrik + kutipan bukti** (`RUBRIC_VERSION` di `ai_interview/service.py`):
  AI wajib menyertakan kutipan persis jawaban kandidat per kriteria; server
  memverifikasi tiap kutipan (≥3 kata, ada di jawaban -- di mode suara hanya
  baris "Kandidat:") dan membuang yang karangan. Kriteria tanpa bukti sah =
  tidak dihitung. **Skor total dihitung server** (rata-rata berbobot
  kriteria yang didukung bukti), angka "overall" dari AI diabaikan.
  Snapshot label/bobot/versi rubrik disimpan per item.
- **Model penilai terpisah** `AI_SCORING_MODEL` (opsional) untuk uji A/B
  Sahabat-AI/SEA-LION; model yang dipakai tercatat per respons.
- **Tampilan review**: kartu per kriteria (bar skor, alasan, kutipan,
  "tanpa bukti — tidak dihitung", jumlah kutipan dibuang), jawaban kandidat
  mode teks kini terlihat (dulu tidak ada sama sekali), label "Bukti tidak
  cukup" saat tak satu pun kriteria berbukti.
- Diverifikasi dengan LLM sungguhan (gpt-4o-mini): 6/6 kutipan lolos
  verifikasi; kriteria yang tidak pernah ditanyakan (skor 0 dari AI) tidak
  lagi menurunkan skor total kandidat.

### Fase 61 — AI Interview: Rekaman Sesi, Transkrip Rapi, Auth Agent (Fase 2 roadmap) — ✅ Selesai (2026-09-24)

- **Rekaman sesi suara** direkam agent memakai perekam bawaan LiveKit Agents
  (`record={"audio": True, ...}` -> `session_directory/audio.ogg`, ogg/opus
  2 kanal: 0 = kandidat, 1 = pewawancara AI), diunggah ke backend
  (`POST .../voice/recording`), disimpan di object storage, salinan lokal
  agent dihapus (juga saat upload gagal 3x). **Bukan LiveKit Egress**: tanpa
  service/Redis tambahan. Agent MENOLAK merekam bila `LIVEKIT_URL` =
  `*.livekit.cloud` atau `LIVEKIT_OBSERVABILITY_URL` diisi (perekam bawaan
  akan mengunggah audio ke LiveKit Cloud).
- **Interview yang diputus kandidat** kini tetap terkirim: shutdown callback
  agent mengirim transkrip parsial (dulu hilang total bila `end_interview`
  tidak sempat dipanggil).
- **Auth agent (celah keamanan)**: `voice/context` & `voice/complete` dulu
  cukup invite_token -- yang juga dipegang kandidat -> kandidat bisa
  mengirim transkrip karangan & membaca kriteria/bobot. Sekarang wajib
  `X-Agent-Signature` = HMAC-SHA256(`LIVEKIT_API_SECRET`, token); secret
  kosong = tertutup (fail-closed).
- **Pemutar rekaman** (WaveSurfer.js) di halaman review: 2 lajur gelombang
  berlabel; dimuat saat diklik (link 15 menit, akses dicatat audit log,
  `Cache-Control: no-store` supaya tidak tertinggal di cache browser).
- **Transkrip ganda**: `transcript_text` (mentah) tetap satu-satunya dasar
  penilaian & kutipan bukti; `transcript_clean` (dirapikan LLM, tanpa kata
  pengisi) hanya untuk dibaca, bisa di-toggle ke versi asli.
- **Penghapusan**: retensi/penarikan persetujuan/forget kandidat menghapus
  objek audio di storage (terverifikasi: objek hilang dari MinIO).
- **Bug infrastruktur (berdampak ke SEMUA unduhan file)**: presigned URL
  ditandatangani untuk host internal `http://minio:9000` -> tidak bisa
  dibuka browser (CV, dokumen, kontrak, selfie, rekaman; 20 titik). Setting
  baru `STORAGE_PUBLIC_ENDPOINT` (dev: `http://localhost:9000`, prod:
  `https://files.<DOMAIN>` via Caddy -> MinIO, butuh DNS record).
- Consent dinaikkan ke `2026-09-24.2` (menyebut rekaman). Migrasi
  `7a8b9c0d1e2f`. Percakapan suara end-to-end dgn LiveKit sungguhan belum
  diuji (butuh infra voice); jalur agent diuji lewat harness di image agent
  dan simulasi agent dari container backend.

### Fase 62 — AI Interview: Mode Rekaman Jawaban (Fase 3 roadmap) — ✅ Selesai (2026-09-25)

Mode template baru `async_recording`: kandidat merekam jawaban suara per
pertanyaan di browser, **tanpa** LiveKit/agent. Cocok untuk kandidat dengan
koneksi lemah atau yang lebih nyaman menjawab tanpa lawan bicara langsung.

- **Perekaman di browser**: `MediaRecorder` (webm/opus, fallback mp4/ogg,
  32 kbps), satu pertanyaan per layar, meter level suara (`AnalyserNode`),
  berhenti otomatis di batas durasi (default 3 menit), bisa didengar ulang
  sebelum dikirim. Rekaman dengan suara terdeteksi < 1,5 detik ditolak di
  browser (cek RMS sederhana; `@ricky0123/vad-web` dari roadmap tidak dipakai
  karena butuh model ONNX + WASM hanya untuk cek "ada suara").
- **Unggah & transkripsi**: `POST /ai-interview/session/{token}/answers/{qid}/audio`
  (body mentah, 202) -> disimpan di object storage -> ditranskripsi di
  background lewat STT OpenAI-compatible (`STT_BASE_URL`, model `STT_MODEL`,
  default `Systran/faster-whisper-small`, bahasa `id`). Status per jawaban:
  `processing` / `ready` / `failed` (transkrip kosong = suara tidak
  tertangkap). Halaman kandidat polling tiap 2,5 detik selama ada yang
  diproses dan menampilkan "yang tertangkap sistem".
- **Rekam ulang maksimal 3x per pertanyaan**; rekaman lama langsung dihapus
  dari storage. Kirim interview ditolak bila masih ada jawaban `processing`
  (409) atau `failed` (422).
- **Penilaian** memakai rubrik berbukti Fase 60 atas transkrip -- aturan
  keras tetap: tidak menilai nada/aksen/kelancaran/emosi dari audio.
- **Review staf**: pemutar rekaman per jawaban di "Lihat jawaban kandidat"
  (link diaudit, 15 menit, `no-store`).
- **Penghapusan**: retensi/penarikan persetujuan/forget ikut menghapus audio
  jawaban. Teks persetujuan dinaikkan ke `2026-09-24.3` (menyebut rekaman
  jawaban).
- **Bug ditemukan saat uji live**: rate limit sesi publik dulu 30/jam per IP
  untuk SEMUA request termasuk GET -> polling halaman kandidat kena 429.
  Sekarang dipisah: baca 1200/jam, tulis 60/jam, per IP+token.
- Tanpa migrasi (data jawaban tetap di kolom JSON `answers`). Butuh
  `STT_BASE_URL` (profil voice: `stt-server`); tanpa itu unggah ditolak 503.
  Model whisper diunduh saat request pertama (±480 MB, disimpan di volume
  `stt_model_cache`).

### Fase 63 — AI Interview: Alur Terstruktur & Pedoman Percakapan (Fase 4 roadmap) — ✅ Selesai (2026-09-25)

Berlaku untuk mode suara real-time (agen LiveKit). Dulu agen diberi semua
topik sekaligus dan dibiarkan "ngobrol natural": LLM bebas melompati
pertanyaan, bertanya susulan tanpa batas, atau menutup sebelum semua
pertanyaan diajukan -- kandidat berbeda mendapat interview berbeda.

- **Alur terstruktur, dijaga kode** (`agent/interview_flow.py`, modul
  murni + 11 tes tanpa LiveKit): LLM hanya melihat satu pertanyaan aktif lewat
  tool `next_question` (daftar pertanyaan tidak ada di prompt). Tool
  `request_follow_up` menghitung kuota pertanyaan susulan per pertanyaan.
  `end_interview` ditolak selama masih ada pertanyaan yang belum diajukan,
  kecuali kandidat sendiri minta berhenti (`candidate_requested_stop`).
- **Diuji dengan simulasi LLM sungguhan** (prompt + tool identik dengan
  agen, kandidat bernaskah: jawaban kabur, tanya gaji, manipulasi prompt,
  menyebut agama/status nikah sendiri, tanya skor, minta berhenti). Hasil
  simulasi ini membentuk desainnya:
  - LLM bisa memanggil `next_question` beruntun lalu `end_interview` dalam
    SATU respons, sehingga seluruh interview terlewati tanpa jawaban. Karena
    itu tool-tool alur kini **menolak selama kandidat belum bicara** sejak
    pertanyaan (atau pertanyaan susulan) terakhir diajukan.
  - Bila pembukaan diserahkan ke LLM, LLM mengarang pertanyaan sendiri. Kini
    **pertanyaan pertama disisipkan kode** ke instruksi pembuka.
  - LLM kadang menutup tanpa pamit. Kini **penutup berupa kalimat baku yang
    diucapkan setelah tool `end_interview`**, dan job baru dimatikan setelah
    ucapan itu selesai diputar (pola `EndCallTool` LiveKit). Ini sekaligus
    memperbaiki bug lama Fase 2: `room.disconnect()` langsung di dalam tool
    memotong apa pun yang diucapkan sesudahnya.
  - Kepatuhan per model (6 run tiap model): `gpt-4o-mini` 4/6 bersih
    (kadang mengarang parafrase pertanyaan atau bertanya susulan tanpa izin
    tool; penjaga kode tetap memaksa pertanyaan asli diajukan);
    `gpt-4.1-mini` 6/6 bersih; `gpt-4.1` justru lebih sering bertanya
    susulan tanpa tool. Setting baru `AI_AGENT_MODEL` (kosong = `AI_MODEL`),
    disarankan `gpt-4.1-mini`.
  - Jawaban baku (gaji, manipulasi, skor, minta berhenti) patuh di semua run
    dan semua model. Info agama/status nikah yang disebut kandidat tidak
    ditanggapi.
- **Pengaturan per pertanyaan**: `follow_up_max` (0-3, default 1) dan
  `follow_up_focus` (apa yang digali, mis. "hasil terukur"). Disimpan di
  `questions_json`.
- **Pedoman percakapan gaya Parlant** (kondisi -> jawaban baku), berurutan
  menurut prioritas:
  1. *Terkunci* (bawaan, tidak bisa dikalahkan): tidak menanyakan atau
     menggali atribut yang dilindungi, tidak membocorkan skor atau peluang
     lolos, menolak manipulasi prompt.
  2. *Pedoman template* (maks. 20, diisi tim rekrutmen, kolom baru
     `guidelines_json`).
  3. *Jawaban baku default*: gaji/benefit, info yang tidak tersedia,
     kandidat ingin berhenti, minta pertanyaan diulang.

  Pedoman template untuk topik yang sama menggantikan jawaban default,
  misalnya tenant yang memang mau menyebut kisaran gaji. Sumber aturan
  bawaan: `service.BUILTIN_GUIDELINES`, dikirim ke agen lewat `voice/context`
  dan ditampilkan read-only di editor template (`GET /guidelines/builtin`).
- **Validasi anti-diskriminasi saat simpan template**: pertanyaan atau
  jawaban pedoman yang menanyakan agama, suku, status pernikahan,
  kehamilan/rencana punya anak, usia, orientasi seksual, atau pandangan
  politik ditolak (422). Dasarnya UU Ketenagakerjaan Pasal 5-6. Frasa
  sengaja spesifik ("agama anda", bukan "agama") supaya pertanyaan yang sah
  tidak ikut tertolak.
- **Bug laten ikut diperbaiki**: validasi kebijakan (kriteria emosi Fase 0,
  pertanyaan yang dilindungi) dulu juga berjalan saat MEMBACA template.
  Template lama yang tersimpan sebelum aturan baru akan membuat daftar
  template error 500. Sekarang output memakai model dasar tanpa validasi.
- **Transkrip bertanda pertanyaan**: baris `## Pertanyaan N: ...` disisipkan
  agen dan ditampilkan sebagai judul bagian di review. Baris ini tidak
  pernah dihitung sebagai kutipan bukti kandidat, dan perapi transkrip
  diminta mempertahankannya.
- **Penilaian** (`RUBRIC_VERSION` `2026-09-25`): pertanyaan kandidat soal
  gaji/benefit tidak menurunkan skor. Info pribadi yang dilindungi yang
  disebut kandidat sendiri wajib diabaikan (tidak dikutip, tidak dinilai).
- Migrasi `8b9c0d1e2f3a`. Mode teks dan rekaman jawaban tidak berubah:
  keduanya tidak interaktif, jadi tidak ada pertanyaan susulan. Uji dengan
  LiveKit sungguhan (apakah LLM benar-benar memanggil tool dengan tertib)
  masih butuh infra voice.

### Fase 64 — AI Interview: Bukti Bertimestamp, Konsistensi Skor, Integrasi Pipeline (Fase 5 roadmap) — ✅ Selesai (2026-09-25)

- **"Dengar bukti"** (mode rekaman jawaban): STT kini meminta timestamp per
  kata (`verbose_json` + `timestamp_granularities[]=word`), disimpan per
  jawaban (`answers[].words`). Setelah penilaian, tiap kutipan bukti
  dipetakan ke pertanyaan asal & detik mulainya (`evidence_refs`, pertanyaan
  yang terkait kriteria didahulukan). Di halaman review, klik "▶ 0:02" pada
  kutipan untuk memutar rekaman jawaban tepat di bagian itu.
- **WhisperX & diarization TIDAK dipakai** (menyimpang dari roadmap, sengaja):
  faster-whisper-server sudah memberi timestamp kata native, dan pemisahan
  pembicara tidak diperlukan -- file jawaban hanya berisi kandidat, rekaman
  sesi real-time sudah 2 kanal terpisah. WhisperX menambah pyannote, token
  HuggingFace, dan model berat tanpa manfaat tambahan.
- **Konsistensi skor**: penilaian dijalankan `AI_INTERVIEW_SCORING_RUNS` kali
  (default 2, 1 = matikan) secara independen. Skor per kriteria = rata-rata
  run yang didukung bukti; bukti = gabungan kutipan sah; kriteria ditandai
  **tidak stabil** bila selisih antar-run > 15 poin atau run berbeda soal
  ada/tidaknya bukti (`score_runs`, `stable`). Biaya LLM penilaian menjadi 2x.
- **Kalibrasi per template** (`GET /templates/{id}/calibration`): berapa hasil
  AI yang disetujui/disesuaikan/ditolak reviewer, rata-rata koreksi (poin),
  dan jumlah hasil tidak stabil. UI memberi saran memperjelas kriteria bila
  >40% dari >=5 review dikoreksi. Skor AI asli kini disimpan saat reviewer
  menyesuaikannya (kolom `ai_score_original`, migrasi `9c0d1e2f3a4b`; dulu
  tertimpa sehingga tidak bisa diukur). Nilai ulang mengosongkannya.
- **Integrasi pipeline**: saat review, staf bisa sekaligus memindahkan
  kandidat di pipeline job order template (Placement): submit ke klien,
  interview klien, atau tidak lolos (alasan default "Tidak lolos tahap AI
  Interview"). Selalu keputusan eksplisit reviewer -- AI tidak pernah
  memindahkan kandidat -- dan terpisah dari status review (yang menilai hasil
  AI, bukan kandidat). Tahap offering/OJT/onboarding tetap lewat
  Recruitment. Kandidat yang belum ada di pipeline -> 422, review tidak
  tersimpan. Tahap pipeline tampil di kartu respons. Diaudit
  (`ai_interview.pipeline_updated`).
- **Uji live** (STT whisper + gpt-4o-mini + PostgreSQL): kutipan dipetakan ke
  detik yang tepat (kata pertama kutipan), dua run 85/80 -> 82 stabil, review
  memindahkan placement ke "disubmit", kalibrasi mencatat koreksi 10 poin.
  Uji ini juga menemukan kutipan yang muncul di dua jawaban selalu dipetakan
  ke jawaban pertama -- diperbaiki (pertanyaan terkait kriteria didahulukan).
- Mode suara real-time belum punya "dengar bukti" (transkrip agen belum
  membawa offset waktu per baris).

### Cek gap AI Interview (setelah Fase 62-64) — ✅ Selesai (2026-09-25)

Audit ulang kode Fase 3-5 menemukan 6 gap (semua diperbaiki + tes regresi):
- **Kandidat terkunci permanen di mode rekaman** (3 jalan: 3x suara tidak
  tertangkap; STT server gangguan tapi tetap memakan jatah; task transkripsi
  hilang -> "processing" abadi). Kini: kegagalan dibedakan `silent` vs
  `system`; `system` mengembalikan jatah; "processing" > 10 menit dianggap
  gagal sistem; jawaban dengan jatah habis boleh dikirim kosong.
- **Jawaban teks tanpa cek mode**: menimpa rekaman (file audio yatim, lolos
  dari retensi/penarikan) dan membuka jalan pintas melewati percakapan suara.
  Kini hanya mode teks & pertanyaan yang ada; `submit` ditolak di mode suara.
- **Body unggahan dibaca utuh sebelum dicek ukurannya** (endpoint publik;
  Caddy produksi tanpa batas body) -> dibatasi selama streaming.
- **Nilai ulang tidak mereset review** -> kini kembali "menunggu review".
- **Kandidat yang dilupakan masih bisa diundang** (temuan lama) -> dilewati;
  penanda bersama `FORGOTTEN_CANDIDATE_NAME`.
- Timestamp kata tidak lagi ikut di daftar respons (payload).

### Fase 65 — AI Interview: Edit, Duplikat & Arsip Template — ✅ Selesai (2026-09-25)

Sebelumnya template hanya bisa dibuat -- salah ketik pertanyaan, pedoman
percakapan (Fase 63), atau batas pertanyaan susulan tidak bisa diperbaiki.

- **Edit** (`PATCH /templates/{id}`, form yang sama dengan buat baru). Output
  template membawa `response_count`. Template yang **sudah dipakai**
  (>= 1 kandidat diundang) mengunci pertanyaan, kriteria, dan mode (409):
  mengubahnya setelah kandidat menjawab membuat hasil lama tidak sebanding
  dan kutipan bukti kehilangan konteks. Yang tetap boleh: judul, tujuan,
  pedoman percakapan, `follow_up_max`/`follow_up_focus` (hanya memengaruhi
  sesi suara berikutnya). Pembanding dinormalisasi lewat model dasar,
  jadi form boleh mengirim payload lengkap tanpa memicu kunci.
- **Duplikat** (`POST /templates/{id}/duplicate`): salinan draft "(salinan)",
  langsung terbuka di form edit -- jalan resmi untuk mengubah pertanyaan
  template yang sudah dipakai. **Arsipkan** dari halaman detail.
- **Validasi struktur** (buat & edit): ID pertanyaan & kunci kriteria unik,
  pertanyaan hanya merujuk kriteria yang ada. Bug form lama: ID
  `q{jumlah+1}` bentrok setelah pertanyaan dihapus -> jawaban tertimpa.
  Form kini memakai ID terbesar + 1.

### Cek gap Fase 65 — ✅ Selesai (2026-09-25)

- **Integrasi pipeline Fase 64 tidak terjangkau dari UI**: tidak ada jalur
  mengaitkan template ke job order (form tanpa kolom, PATCH tanpa
  `job_order_id`, tombol "Mode AI" di Job Order hanya membawa kandidat),
  jadi `placement_id` selalu kosong. Tes lolos karena membuat template lewat
  API. Kini: pilihan job order di form (terkunci bila sudah dipakai, 409),
  tombol "Mode AI" membawa `job_order_id`, template aktif job order itu
  terpilih otomatis, dan banner ajakan membuat template bila belum ada.
- **`job_order_id` tanpa validasi** -> kini wajib job order di tenant yang sama
  (dulu: UUID sembarang = 500 di PostgreSQL; job order tenant lain diterima).
- **Template lama terkunci oleh validasi baru** (ID ganda warisan bug form)
  -> validasi struktur hanya saat pertanyaan/kriteria benar-benar berubah
  (dibandingkan dalam bentuk ternormalisasi).

### Fase 66 — AI Interview: Uji E2E Suara & Dengar Bukti Mode Suara — ✅ Selesai (2026-09-26)

**Uji E2E dengan kandidat sintetis** (pertama kalinya percakapan suara diuji
utuh): peserta LiveKit sungguhan bergabung dengan token dari `voice/start`,
mendengarkan agen (deteksi selesai bicara dari energi audio), dan memutar
jawaban lisan Bahasa Indonesia hasil TTS. Jalur penuh: dispatch agen ->
sapaan & pertanyaan 1 -> STT whisper -> turn detector -> LLM + tool alur ->
pertanyaan 2 -> penutup -> transkrip + offset -> penilaian 2 run -> unggah
rekaman -> agen keluar. Lima iterasi uji menemukan 7 bug (lihat CHANGELOG),
yang terparah:
- agen **tidak pernah bisa mendengar kandidat** sejak LiveKit dipin 1.7
  (model STT default plugin = model OpenAI, ditolak faster-whisper);
- browser kandidat menerima URL LiveKit **internal Docker**;
- jawaban pertama tiap interview hilang (model whisper dilepas saat idle,
  muat ulang 39 dtk > batas 30 dtk plugin);
- jawaban 2 kalimat terpotong (VAD memecah di jeda antarkalimat).

Hasil akhir: 2 pertanyaan terjawab utuh di bawah penanda yang benar, skor
stabil 85/85 & 80/80, kutipan bukti membawa detik rekaman sesi, rekaman
tersimpan, agen menutup sesi dengan rapi. Diuji dengan `gpt-4.1-mini`
(`AI_AGENT_MODEL`); dengan `gpt-4o-mini` agen sempat bertanya susulan tanpa
izin tool di percakapan sungguhan -- rekomendasi Fase 63 terkonfirmasi.

**Dengar bukti mode suara**: agen mencatat waktu mulai bicara per giliran
(event `user_state_changed`/`agent_state_changed`, giliran = potongan
bicara pertama sejak item sebelumnya) relatif terhadap awal rekaman, dikirim
sebagai `line_offsets` terpisah dari teks transkrip. Backend menyimpan
(`transcript_offsets_json`, migrasi `ad1e2f3a4b5c`, dibuang bila tidak
sejajar), memetakan kutipan ke baris "Kandidat:" + pertanyaan dari penanda,
dan UI memutar rekaman sesi 2 kanal 0,5 dtk sebelum detik itu.

Belum diuji: suara manusia lewat mikrofon browser; latensi di GPU. Di CPU
dev, jeda agen setelah kandidat selesai bicara ~10-12 dtk.

### Uji suara manual (mikrofon sungguhan) — 2026-09-26

Pertama kalinya kandidat manusia menjalankan interview suara lewat browser.
Dua bug ditemukan & diperbaiki: (1) WebRTC tidak pernah tersambung dari host
karena LiveKit di Docker mengiklankan IP container & IP publik --
`--node-ip ${LIVEKIT_NODE_IP:-127.0.0.1}`; (2) panggilan gagal tampil sebagai
"jawaban sudah diterima". Setelah perbaikan: audio dua arah, transkripsi
Bahasa Indonesia, offset & kutipan bukti (detik 26,03), rekaman, penilaian
(dua run 40/60 -> ditandai tidak stabil), dan kirim transkrip parsial saat
kandidat menutup panggilan -- semua berjalan. Temuan perilaku: `gpt-4o-mini`
bertanya susulan tanpa izin (batas 0) sehingga pertanyaan 2 tidak pernah
diajukan -- konsisten dengan simulasi Fase 63; `gpt-4.1-mini` tertib di uji
E2E.

### Fase 67 — AI Interview: PoC Avatar Video Pewawancara Self-Hosted — 🧪 PoC (wiring CPU teruji 2026-10-23, GPU BELUM)

**Keputusan.** Ini membalik sebagian keputusan Fase 2 ("suara saja, TANPA
video avatar"), tapi **hanya sebagai PoC opt-in**. Defaultnya tetap
voice-only (`AVATAR_PROVIDER=none`). Wajah video dibangun self-hosted tanpa
vendor avatar; Tavus tidak dipakai dan tidak ada integrasinya di repo. Otak
interview tetap milik Aeos: STT/LLM/TTS, alur `interview_flow.py`, rubrik,
penilaian, dan skema DB **tidak berubah**. Satu-satunya pengecualian adalah
teks consent.

**Arsitektur:**
- **Agen** mengalihkan audio TTS ke peserta avatar lewat mekanisme resmi
  LiveKit Agents (`DataStreamAudioOutput`). Kelas avatar sudah ada di 1.7.1
  (diverifikasi di source), jadi **tidak perlu upgrade**.
- **`avatar-worker/`** adalah service terpisah (profile compose `avatar`).
  Ia join sebagai peserta `kind=agent` dengan atribut `lk.publish_on_behalf`,
  lalu `DataStreamAudioReceiver` + `AvatarRunner` mempublikasikan video+audio
  tersinkron.
- **Renderer pluggable** (`AvatarRenderer`):
  - `static`: foto + indikator bicara, CPU;
  - `flashhead`: klien **`flashhead-server/`** (SoulX-FlashHead 1.3B di GPU,
    profile `avatar-gpu`).
- **Frontend** menampilkan video avatar dengan label tetap "avatar video
  buatan AI, bukan orang sungguhan". Kamera kandidat tidak pernah dinyalakan.

**Lisensi model (dicek sebelum implementasi):**
- Kode, bobot DiT, VAE Wan, dan wav2vec2 berlisensi Apache-2.0.
- Varian **lite** memuat VAE LTX-Video 0.9 berlisensi **RAIL-M: riset /
  akademik saja, komersialisasi dilarang**.
- **Diputuskan:** default `pro`. `lite` hanya dengan
  `FLASHHEAD_ACK_NONCOMMERCIAL=1`, untuk PoC/riset internal, bukan kandidat
  sungguhan.
- **Masalah performa Pro:** menurut README resmi, Pro hanya 10,8 FPS di
  1× RTX 4090. Jadi target "1× 4090 + boleh komersial" **tidak terpenuhi**
  oleh model ini.

**Kapasitas & fallback:**
- `AVATAR_MAX_SESSIONS` penuh → sesi baru voice-only. Tidak ditolak dan
  tidak antre.
- Worker mati, penuh, atau avatar tidak join dalam `AVATAR_JOIN_TIMEOUT` →
  voice-only.
- Worker mati di tengah sesi → sink audio ditukar ke track agen sendiri.
- flashhead-server putus atau lambat → turun ke StaticRenderer tanpa
  kehilangan audio.

**Kepatuhan:**
- `CONSENT_VERSION` naik menjadi `2026-10-23.1`. Poin baru: pewawancara dapat
  tampil sebagai avatar video buatan AI, bukan manusia; kamera kandidat tidak
  dinyalakan, dan video tidak direkam maupun dinilai.
- Persetujuan versi lama tidak diminta ulang (perilaku lama).
- Foto referensi **per tenant** (lanjutan 2026-10-31, §15 Backlog #6):
  diunggah admin di Pengaturan AI Interview, dengan checkbox izin wajib yang
  tercatat di audit. Bila tenant belum punya foto, dipakai env
  `AVATAR_REFERENCE_IMAGE`; bila env juga kosong, potret bawaan. Foto wajib
  milik sendiri atau berizin tertulis.
  - **Penyimpanan:** kolom `avatar_image_key` dan `avatar_image_updated_at` di
    `ai_interview_settings` (sudah `TenantMixin`), migrasi `57b5ffb1923e`.
  - **Validasi:** JPEG/PNG/WebP, maks 5 MB, min 256×256 px, maks 40 MP.
    Format dicek dari isi file, bukan hanya MIME.
  - **Normalisasi:** foto di-encode ulang ke JPEG ≤1024 px tanpa EXIF/GPS.
  - **Cek wajah tunggal tidak dibuat** karena belum ada util. Menambah
    OpenCV ditolak; di UI hanya ada panduan foto.
  - **Alur:** agen mengambil foto lewat
    `GET /ai-interview/session/{token}/voice/avatar-image`
    (X-Agent-Signature + consent sesi), lalu mengirimnya sebagai
    `reference_image_b64` ke avatar-worker. Worker menulisnya ke file
    sementara per room dan menghapusnya saat sesi selesai. Gagal di titik mana
    pun berarti foto env, bukan interview gagal.

**Uji E2E kandidat sintetis (pola Fase 66, CPU, StaticRenderer):** dijalankan
dalam empat skenario.
- **Avatar normal:** 1707 frame video diterima, transkrip utuh, skor 90.
- **Worker mati sejak awal:** voice-only, keputusan diambil ≤ 3 dtk.
- **Worker dimatikan setelah giliran 1:** suara pindah ke agen pada detik
  yang sama, interview tuntas.
- **Kandidat masuk terlambat 40 dtk:** sapaan tetap terdengar.
- **`audio.ogg` terbukti berisi kedua kanal** di semua skenario (energi per
  kanal file hasil unduhan).

Uji itu menemukan dan memperbaiki tiga bug:
- **Sapaan terucap ke room kosong** di mode avatar.
- **Worker mati menunda sapaan 9 dtk**, karena DNS Docker lambat gagal.
- **Waktu mulai bicara AI tidak akurat**; kini memakai `lk.playback_started`.

Temuan di luar avatar: jeda antar-kalimat TTS OpenAI di tengah sapaan bisa
lebih dari 6 dtk, **juga di voice-only murni**. Kandidat yang menunggu jeda
pendek bisa memotong pertanyaan.

**Belum teruji (catatan kejujuran):**
- flashhead-server belum pernah dibangun/dijalankan (tidak ada GPU NVIDIA).
- Kualitas lip-sync Bahasa Indonesia.
- Latensi nyata. Batas bawah bawaan model adalah satu chunk ≈ 1,12 dtk
  ditambah inferensi, dan suara AI ikut tertunda sebesar itu.
- Jumlah sesi paralel nyata dan VRAM.
- Tampilan avatar di browser dengan kandidat manusia.
- Dampak `resume_false_interruption` yang mati di mode avatar.

Cara menyalakan, env, dan kebutuhan hardware ada di `avatar-worker/README.md`
dan `flashhead-server/README.md`.

### Berikutnya — AI Interview Fase 2: Percakapan Suara Real-Time *(wiring diverifikasi via Docker 2026-09-02, PERFORMA BELUM DIVALIDASI)*

> *Status 2026-10-30: bagian ini catatan historis implementasi Fase 30
> (sudah selesai, lanjutannya Fase 59-66). Yang masih terbuka dari bagian
> ini hanya validasi performa di server GPU — lihat §15.*

**Ini membalik rekomendasi Fase 19 di atas** ("beli, jangan bangun" untuk
voice real-time) — setelah didiskusikan ulang (termasuk pertanyaan
eksplisit "suara saja atau harus ada wajah AI?" — dijawab **suara saja,
TANPA video avatar**, karena tidak ada satu pun dari 5 repo pembanding
yang pernah membangun video avatar self-hosted), Brian memutuskan
**bangun sendiri** (self-hosted), bukan pakai vendor voice-AI pihak
ketiga (Vapi/Retell/Tavus dievaluasi, semua punya biaya per-menit +
risiko dukungan Bahasa Indonesia yang tidak sejelas dijanjikan). Alasan:
hindari biaya per-menit & lock-in vendor pihak ketiga untuk kapabilitas
yang akan dipakai berulang kali oleh volume interview yang berpotensi
besar — **berbeda** dari keputusan "bayar untuk performa" di Fase 17 (AI
Usage Metering) yang tetap berlaku untuk fitur AI berbasis teks
(screening, matching, narasi akuntansi, dst.). **LLM/reasoning TETAP
OpenAI** (`core/llm.py`, `AI_BASE_URL` yang sama).

**Stack, TTS sudah direvisi (2026-09-02)** — awalnya direncanakan
self-hosted penuh (STT+TTS), ikut pola `OpenInterview` (salah satu dari
5 repo pembanding yang diriset Fase 19). TTS self-hosted
(`facebook/mms-tts-ind`) benar-benar ditulis, di-build, dan diverifikasi
jalan lewat Docker — tapi begitu Brian mendengar sampel suaranya
langsung, hasilnya dinilai **jelek** ("jelek ah"). Ini bukan masalah
CPU-vs-GPU (GPU cuma pengaruhi kecepatan, bukan kealamian suara) — jadi
genuinely sinyal kualitas model, bukan artefak infrastruktur dev. TTS
diganti ke **OpenAI** (`gpt-4o-mini-tts`, lewat `AI_BASE_URL`/`AI_API_KEY`
yang sama dengan LLM — bukan vendor baru). Service `tts-server` custom
dan direktori `agent/tts-server/` **dihapus total**. STT tetap
self-hosted (tidak ada masalah kualitas di sana — faster-whisper adalah
model transcription yang matang, beda kelas masalah dari sintesis
suara).

| Lapisan | Komponen | Catatan |
|---|---|---|
| Transport real-time | LiveKit (self-hosted, `docker-compose.yml` service `livekit`) | WebRTC audio browser kandidat ↔ server, dispatch eksplisit per-sesi |
| Speech-to-Text | `faster-whisper-server` (image siap pakai, service `stt-server`) | Self-hosted, CPU-mode default di dev; GPU direkomendasikan produksi |
| Reasoning/jawaban | LLM yang sudah ada (`core/llm.py`) | Reuse penuh via `livekit-plugins-openai` custom `base_url`, tidak ada komponen baru |
| Text-to-Speech | **OpenAI `gpt-4o-mini-tts`** | **Bukan self-hosted lagi** — `facebook/mms-tts-ind` dicoba, kualitas suaranya dinilai jelek oleh manusia setelah didengar langsung. Reuse `AI_BASE_URL`/`AI_API_KEY`, bukan vendor/kredensial baru. Dukung parameter `instructions` untuk nada bicara, dipakai untuk minta nada Bahasa Indonesia yang natural |

**Kode sudah ditulis** (backend: `ai_interview/service.py`
`start_voice_session`/`get_voice_context`/`complete_voice_session` +
endpoint `POST/GET .../voice/*`; worker baru `agent/main.py` — LiveKit
Agents, proses long-running pertama di codebase ini; frontend
`AIInterviewVoiceCall.tsx` — `livekit-client`) — API livekit-agents
diverifikasi LANGSUNG terhadap versi ter-install (module benar-benar
di-import + `AgentServer`/tool registration dites jalan), bukan tebakan
dari dokumentasi.

**Verifikasi Docker penuh sudah dijalankan DUA KALI** (`docker compose
--profile voice up`, 2026-09-02) — bukan cuma build image, tapi
end-to-end nyata: login staf → buat template `realtime_voice` → undang
kandidat → panggil `POST .../voice/start` (kode publik, tanpa auth)
sungguhan → LiveKit benar-benar mint access token & dispatch agent →
`ai-interview-agent` worker menerima job, join room yang benar, membuka
sesi WebRTC nyata (ICE candidate bertukar, connection quality
"EXCELLENT" di log LiveKit) → TTS mensintesis audio Bahasa Indonesia
sungguhan tanpa error.

**Pass pertama (self-hosted TTS)** — 3 bug nyata ditemukan & diperbaiki
(bukan cuma dugaan dari baca kode): (1) port UDP media LiveKit bentrok
dengan MS Teams di host — dipersempit `50000-50100` → `51000-51020`; (2)
healthcheck `stt-server` pakai `wget` yang tidak ada di image itu,
diperbaiki ke `python3`; (3) **bug fungsional**: `tts-server` custom
menulis WAV 32-bit float, padahal `livekit-agents`' decoder cuma dukung
PCM 16-bit — SETIAP kalimat gagal disintesis (`ValueError: Unsupported
WAV bits per sample: 32`), ketahuan dari log agent live-dispatch, bukan
review kode. Diperbaiki (konversi ke `int16` PCM). Setelah fix, sampel
audio nyata dikirim ke Brian untuk didengar langsung — **hasilnya
dinilai jelek** ("jelek ah"), memicu keputusan ganti TTS ke OpenAI (lihat
di atas).

**Pass kedua (TTS OpenAI, setelah retrofit)** — `tts-server` custom +
`agent/tts-server/` dihapus total, `agent/main.py` diubah pakai
`lk_openai.TTS(base_url=AI_BASE_URL, model="gpt-4o-mini-tts", ...)`,
`docker-compose.yml`/`.env.example`/`config.py` (`voice_interview_configured`
sekarang cek `ai_configured` bukan `tts_base_url`) diupdate. Diverifikasi
ulang penuh: `docker compose --profile voice up` (livekit+stt-server+agent,
tanpa `tts-server` lagi) → dispatch ulang → **tidak ada error TTS di log
agent** (dibanding pass pertama yang eksplisit error `ValueError`) → panggilan
langsung ke `https://api.openai.com/v1/audio/speech` dengan parameter
persis yang dipakai agent (`gpt-4o-mini-tts`, voice `ash`, `instructions`
nada Bahasa Indonesia) mengembalikan 200 + file audio valid — dikirim ke
Brian untuk perbandingan kualitas. Full test suite backend **280 passed**
(nol regresi), ruff+mypy bersih. Data uji dibersihkan, stack
dikembalikan ke baseline.

**Yang BELUM divalidasi** (mesin dev tanpa GPU NVIDIA — dikonfirmasi via
`Get-CimInstance Win32_VideoController`, cuma Intel iGPU): latensi
percakapan real dengan STT self-hosted CPU-mode (target <500ms — belum
representatif di CPU), turn-taking/voice-activity-detection terasa
natural atau tidak dengan latensi asli, dan sesi voice utuh dengan
kandidat sungguhan berbicara lewat mikrofon browser (verifikasi sejauh
ini pakai dispatch via curl, bukan browser dengan audio manusia nyata) —
semua butuh server ber-GPU + pengujian manusia sungguhan. **Kualitas
suara TTS**, sebaliknya, sudah bisa dinilai manusia sekarang (tidak
butuh GPU untuk didengar) — OpenAI dipilih persis karena ini.

**Status — ✅ Selesai & di-commit (2026-09-02)**: kode ditulis, wiring
end-to-end TERBUKTI benar via Docker sungguhan DUA KALI (sebelum &
sesudah ganti TTS) — token mint, agent dispatch, room join, sesi WebRTC
nyata, dan sintesis TTS semuanya dikonfirmasi jalan dengan stack final
(STT self-hosted + LLM & TTS OpenAI). Landed lewat 2 commit terpisah
("Add AI Interview Fase 2: self-hosted real-time voice interview" lalu
"Switch AI Interview voice TTS from self-hosted to OpenAI"), sama hari.
Latensi/turn-taking real dengan uji manusia sungguhan lewat mikrofon
browser + server ber-GPU tetap menunggu (catatan "Yang BELUM
divalidasi" di atas masih berlaku apa adanya — bukan berarti fitur
belum jalan, cuma validasi kualitas-di-kondisi-nyata yang tertunda).

### Fase 20 — Presales: Lead Sourcing, Quotation, Agreement, Perluasan Esign — ✅ Selesai (2026-09-07, Item 5 direvisi)

Menutup gap di §2 baris 8 — memperdalam tahap presales sebelum `Lead`
existing (§Fase 15 dst. asumsikan lead sudah ada). Urutan pembangunan
sengaja mengikuti ketergantungan alur kerja (lihat catatan tiap butir),
bukan cuma kemudahan teknis:

1. ✅ **Refactor `Lead` → `Company` + `Contact` (multi-kontak)** — model
   `Lead` saat ini (`presales/models.py`) cuma menyimpan satu kontak per
   lead (`contact_name`/`contact_phone`/`contact_email` tunggal). Pecah
   jadi `Company` (nama, industri, size, sumber data) dengan `Contact[]`
   (banyak per company: nama, departemen/jabatan — procurement, HR, trade
   marketing, dll — email, telp, `linkedin_url`). `Lead.company_id` jadi
   FK, bukan field bebas lagi. Ini fondasi semua butir berikutnya dan
   TIDAK menunggu scraper jadi — bisa diisi manual dulu.
2. ✅ **Quotation generator** — entitas baru `QuotationTemplate`
   (`field_schema` JSON, hasil **template builder visual/drag-drop** —
   keputusan eksplisit, bukan template terkode) dan `Quotation`
   (status: `draft` → `pending_approval` → `approved`/`rejected` → `sent`
   → `accepted_by_client`/`expired`; **approval internal wajib** sebelum
   `sent` — keputusan eksplisit, bukan langsung kirim). Render PDF pakai
   `reportlab` (sudah jadi dependency backend, tidak perlu library baru).
3. ✅ **Agreement generator (template engine)** — pola sama seperti
   Quotation (template visual + JSON schema), tapi output `.docx`
   (`python-docx`, sudah jadi dependency) dan/atau PDF, dengan status
   tambahan `internal_review` (klausul legal butuh review manusia sebelum
   dikirim — beda dari Quotation yang tidak butuh ini). **Dikerjakan
   SEBELUM butir 4** — agreement harus ada wujudnya dulu sebelum
   disambungkan ke e-signature, meski butir 4 secara teknis lebih murah
   dikerjakan.
4. ✅ **Perluasan Esign untuk Agreement klien** — modul `esign` sudah
   punya `PrivyAdapter` lengkap (kirim dokumen, webhook status,
   sent/viewed/completed/declined/expired) tapi `EsignRequest` saat ini
   cuma terima `contract_id` (kontrak kerja karyawan) ATAU `placement_id`
   (offering kandidat). Tambah kolom `agreement_id` (nullable, exclusive
   terhadap 2 lainnya) — reuse penuh adapter, webhook, dan status
   tracking yang sudah ada, tidak perlu dibangun ulang.
5. ✅ *(direvisi 2026-09-07)* **Lead sourcing via impor CSV massal**
   (bukan scraping LinkedIn) — rencana awal butir ini adalah scraping
   LinkedIn, tapi itu **tidak dikerjakan**: risiko hukumnya (kontak
   individu adalah data pribadi di bawah UU PDP, butuh dasar hukum
   pemrosesan yang belum dikonsultasikan ke tim legal SPC) dan risiko
   ToS-nya (LinkedIn eksplisit melarang scraping) dinilai terlalu
   tinggi untuk dibangun tanpa sign-off legal lebih dulu. Sebagai
   gantinya: `POST /companies/import` (multipart CSV, delimiter `;`
   atau `,` auto-detect, pola sama seperti `attendance.import_csv`) —
   staf impor lead massal dari sumber yang sudah legal/manual (hasil
   pameran dagang, direktori bisnis publik, daftar prospek yang sudah
   dikumpulkan sendiri). Company dicocokkan case-insensitive by nama
   (dedup), baris gagal dilaporkan tanpa menghentikan baris lain.
   `Company.source` (kolom yang sudah ada sejak butir 1, sebelumnya
   selalu `"manual"`) sekarang terisi `"csv_import"` untuk company baru
   dari jalur ini, dan `LeadOut.company_source` mengeksposnya ke UI
   (badge "Impor CSV" vs "Manual" di tabel Pipeline). Opsi scraping
   (LinkedIn atau sumber lain yang lebih aman seperti website resmi
   perusahaan) tetap bisa ditambah belakangan sebagai sumber impor
   tambahan kalau tim legal SPC sudah memberi dasar hukum yang jelas —
   tidak butuh perubahan skema, cukup `Company.source` value baru.

**Model bisnis (diputuskan)**: Quotation generator dan Agreement
generator **gratis**, dibundel ke Talent Cloud (§4.3) — cost Aeos untuk
keduanya cuma compute. E-signature via Privy **Rp 8rb/signature**
(cost dasar Privy ke Aeos ~Rp 850–3.300/dokumen tergantung volume,
sumber: blog.privy.id — Rp 8rb tetap sehat margin di semua tier, dan
konsisten dengan skala harga Rp 8rb/faktur DJP yang sudah ada di Revenue
Cloud). **Prinsip untuk keputusan pricing serupa ke depan**: fitur
generate dokumen internal (compute-only) = gratis/bundled; fitur yang
menyentuh API pihak ketiga berbayar = charge per-pakai (pass-through
cost + margin) — termasuk kalau nanti lead sourcing beralih dari
scraping ke API data B2B berbayar.

### Fase 21 — Job Order: Field Terstruktur, Dokumen JO, Kalender, Offering Call — ✅ Selesai (2026-09-04)

Audit lintas modul `recruitment`/`job_portal`/`talentpool`/`ai_interview`/`esign`
(2026-09-03) menunjukkan alur rekrutmen inti **sudah dibangun lengkap dan
presisi** — `PlacementStatus` (sourced→screening→interview_internal→
submitted→sent_to_client→client_screening→interview_client→ojt→proposed
→accepted→onboarded, plus rejected/cancelled), sourcing dari Job Portal +
Talent Pool, ekstraksi CV ATS-friendly, CV standar branded, AI Matching,
offering letter+esign, konversi Placement→Employee (`onboard_from_placement`)
— semua ini SUDAH ADA, tidak perlu dibangun ulang. Fase ini menutup 5 gap
konkret yang ditemukan, diurutkan dari yang paling sederhana:

1. ✅ **Field terstruktur benefit & jam kerja** — `JobOrder` baru punya
   `description`/`requirements` (teks bebas). Tambah kolom: `benefits`
   (JSON, list terstruktur — bukan teks bebas, supaya bisa di-auto-fill ke
   dokumen JO/offering letter), `working_days` (JSON/enum hari), `working_
   hours_start`/`working_hours_end` (Time). Fondasi untuk butir 2.
2. ✅ **Offering call sebagai aksi terpisah** — tambah `offering_call_done`
   (Boolean) + `offering_call_at` (DateTime) di `Placement`, supaya
   tercatat sebagai aksi independen dari `offering_letter_object_key`
   (klien bisa pilih call saja, letter saja, atau keduanya).
3. ✅ **Interview manusia vs AI — unifikasi UI saja (keputusan eksplisit)**:
   backend TETAP 2 sistem terpisah (`InterviewSchedule` dan
   `AIInterviewResponse`) — pemisahan aslinya di Fase 19 (AI interview
   reusable/re-scorable) tetap valid, tidak dipaksa digabung. Yang berubah
   cuma di halaman Job Order: satu tombol "Jadwalkan Interview" yang
   bercabang ke salah satu dari dua sistem berdasarkan pilihan mode,
   `PlacementStatus.interview_internal` tetap satu status yang sama
   terlepas mode yang dipakai.
4. ✅ **Generate dokumen Job Order dari template** — pola identik dengan
   Quotation/Agreement generator (Fase 20): `JobOrderTemplate` + kolom baru
   `JobOrder.generated_document_object_key`/`generated_document_at` (beda dari
   `source_document_object_key` yang sudah ada, yang itu untuk *upload*
   dokumen JO dari klien — bukan *generate* keluar dari sistem). Render
   pakai `reportlab` (sudah dependency), reuse fungsi generik
   `presales/rendering.py::render_document_pdf` yang sama dipakai Quotation.
   **Penyesuaian dari rencana awal**: `JobOrderTemplate` SENGAJA tidak
   punya `field_schema` seperti Quotation/AgreementTemplate — isi dokumen
   JO 100% deterministik dari field JobOrder sendiri (title, area,
   benefits, working_days/hours, dst, hasil item 1), tidak ada input bebas
   per dokumen; template di sini murni kontrol presentasi (footer, warna
   aksen).
5. ✅ **Sinkronisasi Google Calendar — invite .ics via email (keputusan
   eksplisit, BUKAN OAuth)**: kandidat dan rekruter menerima file `.ics`
   terlampir di email undangan interview, bisa ditambahkan ke Google
   Calendar/Outlook/kalender apa pun tanpa perlu connect/login akun
   Google. **Ini keputusan sadar menghindari kompleksitas OAuth 2.0 per-
   user** (consent flow, token storage/refresh per kandidat yang notabene
   pengguna sekali pakai) — konsisten dengan pola ATS lain di industri
   yang umumnya juga pakai pendekatan invite `.ics`, bukan minta OAuth
   kandidat. Ini juga berarti **tidak ada dependency Google Cloud/OAuth
   client baru** di infrastruktur — cukup generate file `.ics` standar
   (`icalendar`, ditambah ke `pyproject.toml`) dan lampirkan ke email
   undangan yang sudah dikirim via jalur email existing — sekalian
   menambah kapabilitas attachment yang belum pernah ada sebelumnya di
   `notifications/service.py`.

**Urutan pembangunan**: 1 → 2 → 3 saling independen, bisa paralel/urutan
bebas (masing-masing kecil, tidak saling bergantung). 4 sebaiknya
menunggu 1 selesai (butuh field benefit/jam kerja sebagai sumber data
template). 5 independen dari semua butir lain, bisa dikerjakan kapan pun.

### Fase 22 — Component Library Frontend (Button, Badge, Card, ProgressStep) — ✅ Selesai (2026-09-03)

Menutup temuan audit design-system (2026-09-03): 32/41 file frontend
bypass token `var(--...)` dengan warna Tailwind mentah, dan folder
`components/` tidak punya satu pun primitive UI (`Button`/`Card`/`Badge`)
— tiap halaman menulis ulang markup-nya sendiri, sumber utama
inkonsistensi visual. Fase ini bukan fitur produk baru, melainkan
fondasi teknis yang dipakai Fase 20 & 21 di atas (Quotation approval
badge, progress tracker Placement, tombol offering).

- 4 komponen baru di `frontend/src/components/ui/`: `Button` (reuse
  `.btn`/`.btn-secondary` existing + varian baru `ghost`/`danger`,
  dukungan `loading` state), `Badge` (reuse `.pill`/`.p-*` existing lewat
  API `tone` semantik — bukan className manual per halaman), `Card`
  (reuse `.card` existing + header opsional), dan `ProgressStep` (BARU,
  belum ada padanannya sebelumnya — dipakai untuk tracker
  `PlacementStatus` di Fase 21).
- **Prinsip pemisahan warna yang disengaja**: `ProgressStep` memakai
  `var(--accent)` untuk state selesai/aktif (akan otomatis ikut berubah
  begitu token warna brand final diputuskan — masih dalam eksplorasi,
  kandidat arah teal `#0F6E56` dibandingkan terhadap identitas SPC induk
  perusahaan). `Badge` SENGAJA TIDAK memakai `var(--accent)` — warna
  status (hijau=sukses, merah=gagal, dst.) harus tetap konsisten secara
  universal terlepas dari perubahan warna brand apa pun.
- **3 halaman auth dimigrasi** sebagai contoh pemakaian nyata sekaligus
  memperbaiki bug yang ditemukan saat audit: `Login.tsx`,
  `ForgotPassword.tsx`, `ResetPassword.tsx` sebelumnya 100% hardcode
  kelas Tailwind `slate-*` — TIDAK merespons dark mode sama sekali,
  padahal halaman lain di app sudah. Ketiganya sekarang pakai
  `var(--...)` + komponen `Button`/`Card`. Panel hero kiri di `Login.tsx`
  (gradient gelap) SENGAJA dibiarkan hardcode dark — itu elemen brand
  tetap, bukan bug.
- Ditambah 2 token baru ke `index.css`: `.btn-ghost`, `.btn-danger`
  (variant yang belum ada sebelumnya, dibutuhkan API `Button`).
- **Migrasi belum menyeluruh** — 29 file frontend lain yang sama-sama
  ditemukan bypass token di audit awal BELUM disentuh di fase ini;
  migrasi lanjutan dilakukan bertahap, bukan sekaligus.

### Fase 23 — Employee: RBAC Ops, SKCK, Warning Letter, Kirim Saltab — ✅ Selesai (2026-09-04)

Audit lintas modul `hrd`/`payroll`/`esign`/`attendance` (2026-09-03)
menunjukkan alur inti sudah dibangun lengkap — dokumen legal karyawan
(`EmployeeDocument`), kontrak+esign (`EmploymentContract`,
`ContractSignStatus`), konversi Placement→Employee
(`onboard_from_placement`), absensi+cuti, **sistem line-item payroll
yang fleksibel** (`PayslipComponent`: THR/UUCK/bonus/insentif/
reimbursement/perdin/cash advance/admin bank/hold salary semua bisa
ditampung lewat `code`/`name`/`amount` TANPA ubah skema), generate
dokumen Saltab (`saltab_export_csv/excel/pdf`), link approval klien
tanpa akun (`PayrollRunToken`), dan Payment Request (`finance` module)
— semua ini SUDAH ADA. Fase ini menutup 4 gap konkret:

1. **RBAC Ops vs HR untuk data karyawan — prioritas tertinggi, ini bug
   keamanan bukan sekadar fitur kurang**: `HRD_ROLES = ("hr",
   "management")` saat ini TIDAK menyertakan `"operations"` sama
   sekali — kondisi sekarang bukan "Ops lihat eksternal saja", tapi
   **Ops tidak bisa akses modul karyawan sama sekali** (internal maupun
   eksternal). Perbaikan 2 lapis: (a) tambah `"operations"` ke
   `HRD_ROLES`, (b) tambah **filter row-level** di `list_employees()`
   DAN `get_employee()` — kalau `user.role == "operations"`, query
   dibatasi `Employee.employment_type == EmploymentType.eksternal`.
   Filter di endpoint detail (`get_employee`) WAJIB ada, bukan cuma di
   listing — kalau tidak, Ops masih bisa buka data karyawan internal
   langsung lewat ID meski tidak muncul di daftar (security by
   obscurity, bukan kontrol akses nyata). Modul `payroll` TIDAK
   terdampak gap ini — `PAYROLL_ROLES` sudah menyertakan `"operations"`
   sejak awal.
2. **`HrDocumentType` tambah nilai `skck`** — saat ini SKCK kemungkinan
   numpang di kategori `lainnya` (catch-all), sehingga tidak bisa
   di-filter/reminder otomatis khusus SKCK saat cek kelengkapan dokumen
   karyawan baru.
3. **Model baru `WarningLetter`** — satu-satunya gap yang butuh tabel
   baru: `employee_id` (FK), `letter_type` (SP1/SP2/SP3), `reason`,
   `issued_at`, `valid_until` (SP lazimnya berlaku 6 bulan lalu gugur —
   field ini yang bedakan "masih berlaku" vs "riwayat lama" di halaman
   Employee), `object_key` (scan surat), `issued_by`. Pola mengikuti
   `EmployeeDocument` yang sudah ada.
4. **Kirim Saltab ke klien — tombol manual, BUKAN otomatis (keputusan
   eksplisit, 2026-09-03)**: klarifikasi penting — yang mengirim Saltab
   ke klien untuk approval adalah **Ops, bukan HR**, dan prosesnya
   TETAP manual (bukan auto-send begitu link dibuat). Implementasi:
   tombol "Kirim ke klien" di halaman Saltab + kolom input email
   penerima (bukan diambil otomatis dari data klien — Ops yang isi
   manual saat kirim, mengakomodasi kasus PIC berbeda per pengiriman).
   Di balik tombol itu, reuse fungsi `send_raw_email()` yang sudah ada
   di modul `notifications` (bukan bangun sistem email baru) —
   dikombinasikan dengan `PayrollRunToken` yang sudah ada untuk link
   approval-nya.

**Urutan pembangunan**: butir 1 (RBAC) dikerjakan lebih dulu dan
terpisah dari 3 lainnya — ini perbaikan keamanan, bukan penambahan
fitur, sebaiknya tidak menunggu prioritas fitur lain. Butir 2, 3, 4
saling independen, urutan bebas.

### Fase 24 — Job Order & Talent Pool: Perluasan Field ala MYOHRIS — ✅ Selesai (2026-09-04)

Review langsung terhadap MYOHRIS (tool existing SPC, 2026-09-04)
dibandingkan ke `JobOrder` dan `Candidate` — sebagian besar berupa
field tambahan, bukan restrukturisasi. **Konvensi penamaan
(keputusan eksplisit)**: field baru TIDAK memakai prefix "Job"/
"Talent" meski nama tampilan MYOHRIS memakainya (mis. field Aeos
`industry`, bukan `job_industry`).

**`JobOrder` — field baru:**
`remote` (Boolean), `office_address`, `experience_level`,
`contract_detail` (Full Time/Part Time — beda dari
`contract_duration_months` yang sudah ada), `industry`, `position`
+ `level` (klasifikasi terstruktur, `title` sekarang teks bebas),
`package_detail` (paket benefit predefined — memperjelas gap
"benefit" di Fase 21 poin 2, ternyata bukan list bebas melainkan
paket). **`frequency` SENGAJA TIDAK diimplementasikan** (keputusan
eksplisit — fitur di-drop, bukan cuma soal nama).

**`Candidate` — field baru:**
`reference` (kode unik), `gender`, `current_position` (beda dari
`current_company` yang sudah ada), `birthdate`, `birthplace`,
`address` (perluasan `city`), `ktp_no`, `marital_status`,
`blood_type`, `religion`, `languages` (list), `description` (bio),
`position_pool` (kategori posisi diminati, lepas dari 1 JO
spesifik), `job_level`, `school` + `education_level` (pisah dari
`education` yang sekarang teks bebas gabungan). **`industry` dan
`current_department` SENGAJA TIDAK diimplementasikan** (keputusan
eksplisit — di-drop).

**Gap tambahan yang butuh desain terpisah** (bukan sekadar kolom
baru): `skills` perlu diubah tipenya jadi list terstruktur (sekarang
teks blob), `experience` perlu jadi riwayat per-posisi (sekarang
cuma `experience_years` angka total), dan perlu **Log Book** —
activity trail per aksi (upload dokumen, perubahan sumber, kapan)
yang belum punya padanan sama sekali (`created_at`/`updated_at` saja
tidak cukup untuk ini).

**`PlacementStatus` — tambah stage baru "Hired" (keputusan
eksplisit, 2026-09-04):** alur interview TETAP 2 jenis
(internal/klien) yang sudah dirancang Fase 21 — tidak diubah jadi 3
babak terpisah meski MYOHRIS punya kolom Kanban HR/User/Final
Interview terpisah. Sebagai gantinya, tambah 1 stage baru persis
mengikuti istilah MYOHRIS:
```
... → proposed (diusulkan) → accepted (disetujui_klien)
    → hired (BARU) → onboarded
```

### Fase 25 — Employee Contract Generator (template engine terpisah dari Fase 20) — ✅ Selesai (2026-09-04)

Ditemukan dari alur "Create Employee" 8-langkah MYOHRIS (Select
Candidate → Personal → Employment → Payroll → Additional → Preview →
Edit & Send → Finish). `EmploymentContract` Aeos sekarang **upload-
only** (`object_key` saja) — pola sama seperti
`JobOrder.source_document_object_key`, tidak ada template engine.

- **Step "Additional" (MYOHRIS)**: isi list dinamis untuk klausul
  kontrak (mis. job description bernomor/alfabet) dengan pilihan
  gaya urutan (numerik/alfabet a-z/A-Z), bisa tambah/hapus item.
  Field schema perlu dukung **tipe list/array**, bukan cuma field
  datar seperti dirancang di Fase 20.
- **Step "Preview"**: dokumen kontrak (contoh nyata: "PERJANJIAN
  KEMITRAAN") ter-generate penuh dari template, branded, otomatis
  terisi data personal dari langkah sebelumnya.
- **Step "Edit & Send"**: safety-valve — download hasil generate
  (.docx), edit manual di luar sistem, upload ulang versi editan
  SEBELUM terkirim ke kandidat. Ada opsi "custom mail message".

**Keputusan eksplisit (2026-09-04): template engine ini TERPISAH
dari Agreement generator klien (Fase 20)** — bukan satu sistem
bersama seperti sempat direkomendasikan saat audit. Dua modul
berbeda, meski pola dasarnya (field_schema JSON + tipe list + alur
download-edit-upload-ulang) sama-sama berlaku independen di
keduanya.

### Fase 26 — Employee Detail: Movements, Vaccine, Emergency Contact, Lock Payroll, Payslip Email — ✅ Selesai (2026-09-04)

Perluasan Fase 23 dari review halaman Employee Detail MYOHRIS.
**Struktur tab acuan**: Summary → Timesheet → Payroll
(Incomes/Deductions/Overtimes/Overview) → Movements → Documents →
Notes → History.

Gap baru (dicek ke code, nol hasil untuk kelimanya):
1. **Tab "Movements"** — model baru untuk riwayat mutasi/promosi
   (perubahan grade/divisi/posisi dari waktu ke waktu).
2. **Vaccine records** — riwayat vaksinasi karyawan, konsep baru.
3. **Emergency Contact** — field terstruktur (nama, hubungan,
   telepon), sekarang tidak ada sama sekali.
4. **Lock Payroll** — kunci periode payroll yang sudah final di
   level karyawan, cegah edit lebih lanjut setelah dikunci.
5. **Send Email payslip langsung ke karyawan** — tombol terpisah
   dari alur Ops→klien (Fase 23 poin 4); ini kirim slip gaji ke
   email karyawan yang bersangkutan.

Juga mengonfirmasi ulang & memperdalam gap yang sudah tercatat:
Employee Level dan Employee Grade adalah 2 konsep hierarki terpisah
(bukan satu), dan alamat perlu hierarki geografis lengkap (Provinsi
→ Kabupaten → Kecamatan → Kode Pos) untuk Citizen Address DAN
Residential Address secara terpisah.

### Fase 27 — Program Referral Karyawan — ✅ Selesai (2026-09-04)

Fitur baru (2026-09-04, tidak pernah dibahas sebelumnya): setiap
karyawan punya kode referral unik untuk melacak kandidat yang masuk
lewat rujukan. Menjadikan referral sebagai **jalur sourcing
ketiga**, di samping Job Portal dan Talent Pool (Fase 21).

```
Employee (ditambah)
└── referral_code (String, unique per tenant, auto-generated)

Candidate (ditambah)
└── referred_by_employee_id → FK Employee (nullable)

ReferralProgramSetting (baru, per tenant, singleton)
├── is_enabled (Boolean, default False) — toggle utama on/off
└── reward_amount (Numeric) — nominal default insentif

ReferralReward (baru)
├── employee_id → FK (siapa yang mereferensikan)
├── candidate_id → FK
├── placement_id → FK (nullable, terisi begitu placed)
├── amount (Numeric)
├── eligible_at (Date — dihitung otomatis: placement.start_date + 3 bulan)
├── status: pending / eligible / paid / cancelled
└── paid_at (nullable)
```

**Aturan cair (keputusan eksplisit): 3 bulan setelah placement.**
`eligible_at` dihitung otomatis dari `placement.start_date + 3
bulan` — transisi `pending`→`eligible` tidak butuh approval manual,
cukup dihitung on-the-fly saat query ATAU via scheduled job harian
(pilih salah satu saat implementasi).

**Efek toggle "off"**: kode referral karyawan tetap ada (tidak
dihapus), tapi kandidat baru yang masuk lewat kode itu selama
program nonaktif TIDAK menghasilkan `ReferralReward` baru — riwayat
reward lama tetap utuh.

### Fase 28 — Migrasi Opsi F ke Opsi G (Model Komersial Baru) — ✅ Selesai (2026-09-05); lanjutan item 5–7 backend ✅ (2026-10-31), UI item 6–7 & verifikasi akun Xendit belum — lihat §15

Implementasi penuh dari keputusan Opsi G (§4.4). Ini migrasi
infrastruktur billing yang SUDAH BERJALAN production (§4.1-4.3 ✅),
bukan fitur baru dari nol — perlu kehati-hatian ekstra karena
menyentuh tenant yang sudah aktif berbayar.

1. **Model data baru** (§4.4.4): `TenantSubscription`,
   `TenantBudgetCycle`, `TenantCreditAccount`, `CreditTransaction`.
2. **Hapus guard lisensi per-SKU** dari router (`core/security.py`
   §4.1) — ganti dengan cek tunggal "apakah tenant punya subscription
   aktif", bukan per-Cloud lagi.
3. **Restrukturisasi sidebar** (§4.4.2) — label & pengelompokan
   frontend saja, TIDAK mengubah nama modul kode (`apps.py`).
4. **Indikator saldo credit** — komponen header (3 state) + halaman
   detail billing (breakdown per-fitur).
5. **Integrasi Xendit** — Subscriptions API untuk tagihan
   bulanan/tahunan, tokenisasi kartu/GoPay untuk auto-reload.
   **Status (2026-10-31): backend ✅, verifikasi akun Xendit belum.**
   Checkout invoice (subscribe/topup/renewal) via Invoice API. Metode
   bayar tersimpan (token kartu Xendit.js / GoPay linked) dan
   auto-reload sungguhan Rp100rb tanpa cap (outbox + kunci
   compare-and-set, cron `run-auto-reload` + jalur reaktif). Renewal
   dikendalikan cron Aeos (`run-renewals`), **bukan** Xendit
   Subscriptions/Recurring (keputusan K10). Paket tahunan memakai diskon
   env `BILLING_ANNUAL_DISCOUNT_PERCENT` (kosong = tidak ditawarkan).
   Endpoint Payment Methods/Payment Requests ditulis berdasarkan
   dokumentasi publik dan ditandai `TODO verifikasi Xendit`; semua test
   memakai adapter sandbox. Rencana:
   `docs/03-architecture/billing-opsi-g-completion.md`.
6. **Halaman pembayaran self-service** (§4.4.5) — kelola metode
   bayar, kwitansi resmi, pilih/upgrade tier, riwayat transaksi.
   **Status: API ✅** (`/billing/payment-methods`, `/billing/receipts`
   + unduh PDF, `/billing/plans`, `/billing/status`, `/billing/profile`).
   Kwitansi PDF bernomor `AEOS/KW/{tahun}/{urut}` dan immutable.
   **UI ✅ (2026-10-31):** `Billing.tsx` — banner gagal bayar, toggle
   bulanan/tahunan, metode bayar + profil penagihan, auto-reload,
   riwayat transaksi & unduh kwitansi; route simulasi sandbox.
7. **Perluas `PlatformTenants.tsx`** — visibilitas status pembayaran
   semua tenant untuk platform admin. **Status: API ✅** (billing-summary
   kini memuat periode, jatuh tempo, menunggak, blokir metered, metode
   bayar default, dan kegagalan terakhir; `unblock-metered`,
   `billing/webhook-events`). UI belum.

**Strategi migrasi untuk tenant existing** yang sudah aktif di Opsi F
(§4.1-4.3) — diputuskan terpisah (didokumentasikan commit "Decide Fase
28 migration strategy for existing Opsi F tenants"): one-shot script
`backend/scripts/fase28_migrate_opsi_f_to_g.py`, tier di-assign
otomatis dari jumlah bundle aktif (1 bundle→Tier 1, 2→Tier 2, 3-4→Tier
3), tenant 0-bundle tetap foundation-only sampai pilih sendiri, tidak
ada grandfathering. Default `--dry-run`, harus pakai `--apply` eksplisit
untuk menulis.

### Fase 29 — Black Lists Kandidat — ✅ Selesai (2026-09-02)

Dari shortlist riset arsitektur MyOHRIS item #3 (konsep yang sama
sekali tidak ada di AEOS sebelumnya). Alur request→approve: recruiter
mana pun bisa mengajukan atau meninjau (AEOS tidak punya role approver
terpisah), request aktif duplikat diblokir, request yang ditolak bisa
diajukan ulang. Reuse pola `review_status` yang sama dengan skor AI
Interview, bukan mekanisme governance baru. **Diperkecil sengaja** dari
versi MyOHRIS: satu tabel (bukan pasangan request-batch + entry), tanpa
whitelist, dan awalnya belum disambungkan sebagai blocking check ke
sourcing/matching. Model `BlacklistEntry`+`BlacklistStatus`
(`backend/app/modules/blacklist/`), migrasi `f7g8h9i0j1k2`. Halaman
`Blacklist.tsx` + item sidebar Recruitment (§13).

**Lanjutan 2026-10-31: blacklist jadi blocking check** (§15 Backlog #4).
Helper `blacklist/matching.py` dipakai recruitment, talent pool, AI, dan
job portal. Tanpa migrasi atau kolom baru.
- **Aturan pencocokan:** hanya entri `disetujui` yang dihitung (`menunggu_review`
  dan `ditolak` tidak). Tidak ada kedaluwarsa karena model tidak punya kolomnya;
  fitur cabut blacklist di luar scope. Kandidat cocok bila `candidate_id`-nya
  punya entri, atau identitasnya sama dengan kandidat ter-blacklist: email
  (trim + lowercase), telepon (digit saja, `+62`/`62`/`8…` → `0…`, minimal
  9 digit), atau NIK `ktp_no` (digit saja, wajib 16 digit). Scoping tenant
  lewat filter `TenantMixin` biasa.
- **Job portal (guest apply): DITANDAI, bukan ditolak.** Alur, respons,
  status code, pesan, dan token sama persis dengan lamaran normal. Placement
  tetap `disourcing`, tidak di-set gagal otomatis. Dengan begitu status
  blacklist tidak bocor lewat respons, waktu proses (intake CV tetap
  dijalankan), maupun cek status token. Efek tambahannya hanya audit internal
  `blacklist.portal_apply_flagged` (berisi `matched_by`), tanpa notifikasi.
- **Pipeline:** `POST /recruitment/placements` mengembalikan 422 "Kandidat ini
  masuk daftar Blacklist (disetujui) dan tidak bisa diusulkan ke job order."
  `PATCH /recruitment/placements/{id}` juga 422 untuk status tujuan apa pun
  selain `gagal`/`dibatalkan`. Ini berlaku juga untuk placement yang sudah
  berjalan sebelum blacklist disetujui dan untuk reaktivasi ke Sourcing.
- **Matching & talent pool:** kandidat ter-blacklist dikeluarkan dari
  `POST·GET /recruitment/job-orders/{id}/match(es)`,
  `POST /ai/job-orders/{id}/match` (sebelum embedding/LLM, jadi tidak memakan
  biaya), dan `GET /talentpool`. Query `include_blacklisted=true` memunculkannya
  kembali; di talent pool hanya untuk `RECRUITMENT_ROLES` + admin (role lain
  dapat 403). Detail `GET /talentpool/{id}` tetap bisa dibuka.
- **Flag di response internal:** `is_blacklisted` (`CandidateOut`,
  `MatchResult`, baris talent pool list/detail) dan `candidate_is_blacklisted`
  (`PlacementOut`). Isinya hanya boolean; alasan blacklist tetap hanya di
  `/blacklist`. Skema publik job portal tidak berubah.

**Item shortlist lain DI-DROP (keputusan eksplisit Brian, 2026-09-07)
— tidak jadi dieksekusi:**
- #1 Document Center terpusat (index dokumen lintas-modul + skema
  penomoran ber-kode cabang)
- #2 Import Payroll batch (upload spreadsheet + validasi 2-tahap)
- #4 Email Automation per-tahap pipeline (`email_templates`
  tenant-scoped di-key per trigger event)
- #5 Talent Owner + reference code (`owner_user_id` di `Candidate` —
  catatan: field `reference` kode unik sendiri SUDAH ada, ditambahkan
  lewat Fase 24, jalur terpisah dari shortlist ini)

Ditutup sebagai riset murni tanpa tindak lanjut — bukan backlog yang
"nanti dikerjakan".

### Fase 30 — AI Interview Fase 2: Percakapan Suara Real-Time, Self-Hosted — Kode selesai (2026-09-02); uji E2E di CPU ✅ (Fase 66, mikrofon sungguhan 2026-09-26 & 2026-10-29), performa di GPU belum divalidasi

Live voice conversation (bukan async teks seperti Fase 19), reuse
`_score_transcript()` yang sama untuk skoring. Stack: **LiveKit**
(WebRTC signaling/media, self-hosted) + **faster-whisper-server**
(`fedirz/faster-whisper-server`, STT self-hosted) + **OpenAI** (LLM,
reuse `core/llm.py`) + **TTS** — awalnya self-hosted
`facebook/mms-tts-ind`, **diganti ke OpenAI `gpt-4o-mini-tts`** setelah
kualitas suara self-hosted dinilai tidak layak (keputusan bisnis,
2026-09-02 setelah commit awal). Proses worker baru `agent/`
(`livekit-agents` SDK Python) — paradigma long-running background
worker pertama di codebase ini (semua modul lain request/response).
Agent TIDAK akses Postgres langsung — memanggil REST backend memakai
`invite_token` yang sama seperti kandidat browser, supaya tidak
menyentuh `ContextVar` tenant lintas proses. 4 service Docker baru,
digerbang di bawah profile `voice` (tidak start default `docker compose
up`).

Diverifikasi Docker end-to-end sungguhan (bukan cuma build): agent
register ke LiveKit, terima dispatch, join room yang benar, buka sesi
WebRTC nyata, sintesis suara. 3 bug nyata ditemukan & diperbaiki lewat
verifikasi ini: tabrakan port UDP LiveKit dengan proses host lain,
healthcheck `stt-server` memakai binary yang tidak ada di image-nya,
dan `tts-server` (versi self-hosted) menulis WAV 32-bit float padahal
decoder SDK agent butuh 16-bit PCM.

**Status performa tetap "belum divalidasi" sampai ada akses server
ber-GPU untuk uji nyata** — bukan sekadar formalitas checklist,
STT self-hosted (`faster-whisper-server`) butuh GPU untuk latensi
percakapan real-time yang layak, dan environment saat ini tidak
punya itu.

### Fase 31 — Portal ESS: Clock-in/out GPS+Selfie (UI web) + Alur Pengajuan Lembur — ✅ Selesai (2026-09-07)

**Bagian A — clock-in/out**: backend GPS+selfie sudah lengkap dari
sesi sebelumnya tapi belum ada UI web sama sekali. Tambah
`GET /me/attendance/today` (status absen hari ini, supaya state benar
setelah reload) + seksi "Absen Masuk/Keluar" di Portal Saya (lokasi GPS
+ selfie kamera), ditempatkan paling atas karena aksi harian
tersering karyawan lapangan.

**Bagian B — pengajuan lembur**: sebelumnya `overtime_hours` cuma bisa
diisi HR manual, tidak ada jalur karyawan mengajukan sendiri. Model
`OvertimeRequest` baru (mirror `LeaveRequest`) — ajukan/batalkan
(karyawan), setujui/tolak (HR); disetujui → jam otomatis ditambahkan ke
`AttendanceRecord.overtime_hours` tanggal terkait (additive, reuse
`recompute_month_summary`) sehingga rekap bulanan yang sudah ada (Rekap
Kehadiran portal, ekspor CSV absensi HR, **dan Portal Klien Fase 32**)
otomatis ikut ter-update tanpa UI tambahan. Migrasi
`f6a7b8c9d0e1`.

### Fase 32 — Portal Klien: Monitoring Kehadiran & Lembur Read-Only — ✅ Selesai (2026-09-07)

Klien outsourcing perlu memantau kehadiran/lembur karyawan yang
ditempatkan di perusahaan mereka **tanpa** akun AEOS internal (yang
membawa akses ke seluruh modul). Read-only murni (keputusan scope) —
tidak ada tombol approve di portal ini, approval kehadiran/lembur tetap
jalur internal HR/Ops seperti sebelumnya.

Token **persisten** — beda sengaja dari pola link ber-token lain di
codebase (`PayrollRunToken`, undangan onboarding) yang sekali-pakai/
kedaluwarsa pendek — karena portal ini dibuka berulang tiap bulan,
bukan satu keputusan. `ClientPortalAccess` (satu baris per klien,
regenerate mencabut token lama), migrasi `a7b8c9d0e1f2`. Endpoint
publik `GET /clients/portal/{token}` (rate-limited), endpoint internal
generate/status/revoke di bawah role Clients. Halaman publik
`ClientPortal.tsx` (`/clients/portal/:token`, tanpa Layout/sidebar),
kartu "Portal Klien" di halaman Klien (HR) untuk kelola link.

### Fase 33 — Sederhanakan Pipeline Penempatan + Tutup Celah Email Dokumen HR — ✅ Selesai (2026-09-07)

Serangkaian temuan dari perbandingan langsung alur MYOHRIS:

- **`PlacementStatus` disederhanakan 13→11 tahap** (dari Fase 15):
  kirim klien/screening klien digabung jadi `submitted`; diusulkan/
  disetujui klien digabung jadi `offering`. OJT jadi kondisional lewat
  `JobOrder.requires_ojt` (bukan stage tetap). `rejection_note` wajib
  diisi saat placement dipindah ke status gagal/dibatalkan.
- **Surat penawaran sekarang benar-benar mengirim email ke kandidat**
  — sebelumnya tidak ada email sungguhan sama sekali (esign sandbox
  cuma simulasi lokal, Privy cuma upload ke provider). Mengirim surat
  otomatis memindahkan kandidat ke status `hired`.
- **Kontrak kerja ke TTE juga mengirim email asli** ke calon karyawan
  — gap yang sama dengan offering letter, ditutup bersamaan.
- **Undangan onboarding punya daftar dokumen per-undangan** (bukan 3
  jenis tetap) — kandidat hanya bisa unggah jenis yang diminta HR;
  placement otomatis pindah ke stage `onboarded` begitu kandidat
  selesai mengisi form (kembali ke `hired` kalau HR minta isi ulang),
  tidak lagi menunggu HR klik "Terapkan" manual.
- `OfferingSettings` digeneralisasi jadi `HrDocumentSettings` — satu
  setting per tenant untuk alamat pengembalian dokumen bertanda tangan,
  dipakai bersama surat penawaran dan kontrak kerja.

### Fase 34 — Geofencing Absensi: Lokasi Kantor Klien + Radius per-Site — ✅ Selesai (2026-09-08)

Absensi mobile (GPS+selfie, Fase 8 lanjutan) sebelumnya cuma validasi
format koordinat, tidak ada pengecekan jarak dari titik kerja sama
sekali — karyawan bisa absen dari mana saja. Brian minta mode kedua:
dibatasi radius, per permintaan klien (sebagian klien bebas, sebagian
wajib dalam radius) — dan karena satu klien outsourcing bisa punya
banyak kantor/cabang, radius ditaruh di entitas baru `ClientSite`
(1 klien → N lokasi), bukan di `Client` langsung.

**Tidak ada field mode terpisah** ("bebas"/"radius") — derivatif dari
data: `Employee.site_id` kosong = absen bebas (perilaku lama, nol
regresi), terisi = wajib dalam radius `ClientSite` itu saat
clock-in/out (`ess/service.py::mobile_clock`, validasi haversine).
Site dihapus tapi `site_id` employee tersisa → fail-open (tidak
memblokir absensi), bukan fail-closed.

Model `ClientSite` (`client_sites`, RLS) — nama, alamat, lat/lng,
radius meter. Migrasi `4eae323acbfb`. CRUD lokasi
(`/clients/{id}/sites`, `/clients/sites` lintas klien untuk dropdown).
Kartu "Lokasi Kantor" di halaman Klien (tombol "Pakai Lokasi Saat Ini"
via GPS browser, reuse pola `getGpsPosition` dari Portal ESS) +
dropdown "Lokasi Kerja" di Employee Detail.

### Fase 35 — Klien: Halaman Detail Bertab + Kolom Jobs Count — ✅ Selesai (2026-09-08)

Dibandingkan langsung ke MyOHRIS (screenshot list Clients + Client
Detail): AEOS sebelumnya cuma punya list + panel inline di bawah tabel
(Dokumen Legalitas/Portal Klien/Lokasi Kantor bertumpuk), tanpa halaman
terpisah, tanpa tab, dan tanpa cara mengedit field klien dari UI sama
sekali (`PATCH /clients/{id}` sudah ada tapi tidak pernah dipanggil).

Halaman baru `ClientDetail.tsx` (`/clients/:id`) — instance ke-3 dari
arketipe tab horizontal yang sudah dipakai `EmployeeDetail.tsx`/
`JobOrderDetail.tsx`: tab **Ringkasan** (tampilan + form edit baru),
**Jobs** (reuse endpoint `job-orders?client_id=` yang sudah ada),
**Karyawan** (endpoint baru — employee eksternal yang pernah
ditempatkan di klien ini, lintas periode), **Dokumen** + **Portal &
Lokasi** (pindahan verbatim dari panel inline lama), dan **Riwayat**
(audit log `entity_type=client`, hanya admin/management — role
`business_dev` yang biasa pegang Klien tidak punya akses `/audit/logs`
di backend, jadi tab disembunyikan bukan dibiarkan gagal diam-diam).
`create_client`/`update_client`/`delete_client` sekarang mencatat
`audit.log_event` — sebelumnya tidak pernah, tab Riwayat tadinya akan
selalu kosong.

`Clients.tsx` disederhanakan jadi list-only (mirror `Employees.tsx`):
klik baris → navigasi ke halaman detail. Tabel tambah kolom **Jobs**
dari `job_count` baru (satu query outerjoin+group_by, bukan N+1).

**Field MyOHRIS yang TIDAK ditambahkan** (di luar cakupan yang
diminta): Client Reference/Code, Client Type, Client Industry, Fee
Settings, Team/multi-Contact terpisah — kontak tetap PIC tunggal
seperti sebelumnya.

### Fase 36 — Portal ESS: Shift Default per Karyawan, Reverse Geocoding, Halaman Absensi Tersendiri — ✅ Selesai (2026-09-09)

`Employee.shift_start_time`/`shift_end_time` (sudah ada, diatur HR)
sekarang ditampilkan di Portal Saya sebagai jam kerja standar
karyawan — bukan jadwal rotasi, murni referensi jam masuk/pulang
default. Reverse geocoding best-effort (Nominatim, `core/geocoding.py`)
menerjemahkan koordinat GPS clock-in/out jadi alamat yang bisa dibaca
manusia; gagal/timeout geocoding TIDAK PERNAH memblokir absensi
(fail-open, sama prinsipnya dengan geofencing Fase 34).

Portal Saya dirombak: seksi absensi (week strip, timer melingkar,
kamera live in-page, alamat hasil geocoding) yang sebelumnya jadi
widget selalu-terbuka di beranda portal, dipindah jadi halaman
tersendiri diakses lewat tombol "Buka Absensi" — beranda jadi lebih
ringkas untuk fungsi lain (cuti, lembur, dokumen).

**Bug fix nyata**: `mobile_clock()` (endpoint absensi dari kanal
mobile) tidak pernah memanggil `recompute_month_summary()` —akibatnya
absensi yang direkam lewat mobile app tidak pernah muncul di riwayat
pribadi, rekap bulanan HR, maupun CSV ekspor absensi, walau data
mentahnya tersimpan benar di database. Regresi silent yang cuma
kelihatan kalau membandingkan sumber absen (web vs mobile), bukan
dari satu jalur saja.

Ditambah (commit terpisah, hari yang sama): sidebar navigasi jadi
drawer overlay di lebar mobile (di bawah breakpoint `lg`) — tombol
hamburger + backdrop, tutup otomatis saat pindah halaman — sebelumnya
statis `w-64 sticky` yang memakan sebagian besar layar mobile. Tetap
sticky statis seperti semula di desktop, tidak ada perubahan struktur
navigasi.

### Fase 37 — Audit UI/UX: Priority Backlog, Mode Lihat/Edit, Migrasi Token Tuntas — ✅ Selesai (2026-09-12)

Audit UI/UX menyeluruh (screenshot + review DOM live, bukan cuma baca
kode) menghasilkan daftar prioritas yang dikerjakan bertahap:

- **Quick-win** (5 temuan): state `:active` di semua varian tombol,
  crossfade transisi tema dark/light, `transition: width` pada 4
  progress bar Dashboard yang sebelumnya teleport instan saat data
  refresh, `prefers-reduced-motion` global, kartu sukses provisioning
  tenant diganti dari accent-bar dekoratif jadi tinted card bertoken
  semantik (konsisten sistem pill yang sudah ada).
- **Medium polish**: fix `color-scheme` CSS (native control — Choose
  File, date picker, checkbox — akhirnya ikut dark mode), densitas
  tabel diperketat, dan **`sonner`** (toast library) ditambah sebagai
  dependency baru — `confirmToast`/`promptToast` (`ui/dialogToast.tsx`)
  jadi pengganti standar untuk seluruh `window.confirm`/`window.prompt`
  yang tersebar di Accounting, Agreements, Chat, EmployeeDetail,
  JobOrders, Pages, PaymentRequests, Payroll, Quotations.
- **EmployeeDetail — pemisahan mode lihat/edit**: field-per-field
  (bukan seluruh tab jadi form sekaligus) di tab Ringkasan dulu (Gaji
  Pokok, Grade/Level, Kontak Darurat, Alamat KTP/Domisili), lalu
  ditemukan dan ditambal gap-nya sendiri (fix ini cuma menjangkau
  Ringkasan, belum BPJS & Cuti) — disusulkan tab BPJS & Asuransi
  (nomor+status+valid_until per jenis BPJS) dan Cuti & Akun (Jatah
  Cuti Tahunan) di commit terpisah.
- **Pre-flight confirm** sebelum aksi ireversibel: pembatalan Job
  Order dan Run Payroll (yang punya anomali — karyawan belum ada
  rekening, BPJS kedaluwarsa, net pay negatif) sekarang minta
  konfirmasi eksplisit via `confirmToast`, status lain tetap instan
  (prinsip Apple HIG: jangan over-confirm aksi reversibel).
- **Migrasi token warna dituntaskan**: audit "38 file belum disentuh"
  (klaim lama di §5 `design.md`) ternyata sebagian besar BUKAN bug —
  warna kategori sidebar dan palet `PreflightAlert` sengaja independen
  dari `--accent`, sudah terdokumentasi. Temuan nyata yang diperbaiki:
  warna+label tahap `PlacementStatus` di-hardcode identik 3× di
  `JobOrderDetail.tsx`/`TalentPool.tsx`/`TalentPoolDetail.tsx` —
  disatukan ke `lib/pipelineStages.ts`. Ditambah 4 hex kecil yang
  tersisa (Pages.tsx "Tersimpan", Payroll.tsx warning net-pay negatif,
  MyPortal.tsx checkmark, Billing.tsx kredit transaksi) diganti ke
  utility Tailwind semantik yang sudah jadi konvensi di file lain.

### Fase 38 — Audit Aksesibilitas Menyeluruh (axe-core) + Portal Token-Based + Siklus "Cek Gap" — ✅ Selesai (2026-09-12)

Install `axe-core` (dev dependency) untuk audit aksesibilitas live —
script disuntik ke dev server yang sedang jalan (bukan build
terpisah), setiap temuan diverifikasi manual per node sebelum
diperbaiki (beberapa `color-contrast` ternyata bacaan environment
flaky, bukan bug nyata — pelajaran penting yang berulang sepanjang
siklus ini: satu false-positif yang terkonfirmasi TIDAK melisensikan
mengabaikan semua temuan sejenis, lihat detail di bawah).

**Sweep bertahap** — mulai dari 4 halaman (Dashboard, JobOrders,
Accounting, Payroll), lalu dituntaskan ke SELURUH halaman internal
(Leads, Clients, Quotations, Agreements, Referral, TalentPool
sekeluarga, AI Interview, Blacklist, Pages, Employees lengkap 6 tab,
Attendance, Chat, PaymentRequests, Finance, Accounting 8 tab, Rates,
Billing, Audit, Users, Portal Saya), lalu ke 5 portal publik
ber-token (careers, onboarding, payroll-client, clients-portal,
ai-interview-session — perlu token asli, digenerate via API langsung
karena tidak semua alur bisa dicapai lewat UI admin). Temuan
sistemik yang diperbaiki:

1. **Teks putih di atas `var(--accent)` gagal kontras (2:1) di dark
   mode** — `--accent` dark (`#5dcaa5`, teal terang) tidak pernah
   dievaluasi ulang untuk pasangan teks putih, mempengaruhi tombol
   primer, FAB "Tanya AEOS AI", avatar/badge inisial, nav aktif di
   HAMPIR SEMUA halaman. Fix: token `--accent-contrast` baru (putih
   di light, `#0a4d3c` di dark).
2. Warna kategori sidebar (ungu CRM, biru Recruitment, dst.) dipakai
   sebagai teks label di atas kartu gelap gagal kontras 3.1-3.4:1 —
   token `--cat-crm`/`--cat-recruitment`/dst. ditambah, varian terang
   sama seperti `.dark .p-violet`/`.p-blue` yang sudah ada.
3. **`.th` (header tabel) gagal kontras di light mode app-wide**
   (4.25:1, butuh 4.5) — sempat luput karena `color-contrast` salah
   disaring habis sebagai noise selama sweep internal (pelajaran yang
   dicatat eksplisit); ditemukan ulang saat audit Payroll Client
   Portal, diperbaiki via token `--th-color` baru (bukan mengubah
   `--text-muted` yang dipakai puluhan tempat lain belum terverifikasi).
4. Puluhan `<select>`/`<input>` filter tanpa accessible name
   (`select-name`/`label`/`label-title-only`) ditambah `aria-label` —
   halaman + portal.
5. **Label `<label>` tak terhubung ke input via `htmlFor`/`id`** — bug
   yang secara struktural tidak terdeteksi axe kalau kontrolnya punya
   accessible-name fallback (placeholder) — ditemukan di
   `AIInterviewSession.tsx` (semua pertanyaan interview akan
   diumumkan screen reader dengan nama placeholder generik yang sama)
   dan lebih parah di `CareerPortal.tsx` (accessible name kosong
   total, tidak kelihatan di sweep awal karena tidak ada job order
   dengan `screening_questions` terisi saat itu).
6. **Pasangan warna `--text-muted` di atas `--hover` gagal kontras
   sistemik** (~4.3:1, butuh 4.5) di 17 file, ~35 titik — caption di
   dalam card/badge bertone `--hover`. Diperbaiki via token
   `--th-color` yang sama dengan temuan #3 (bukan token baru lagi).
7. **Kartu/baris `<div>`/`<tr>` dengan `onClick` tanpa
   `role`/`tabIndex`/`onKeyDown`** — tidak terjangkau keyboard sama
   sekali (WCAG 2.1.1), tidak terdeteksi axe (bukan aturan default
   ruleset-nya) — 7 titik di `Leads.tsx`, `JobOrderDetail.tsx`,
   `Clients.tsx`, `Employees.tsx`, `Quotations.tsx`, `Agreements.tsx`.

**Pola berulang yang eksplisit dicatat sebagai pembelajaran proses**:
tiap ronde "cek gap"/"cek all gap" (ritual re-audit yang diminta
berulang di siklus ini) menemukan sesuatu yang nyata lewat lensa
BERBEDA tiap kali — label terputus, lalu pasangan kontras sistemik,
lalu warna semantik hardcoded (didokumentasikan sebagai gap terbuka,
lihat Fase 39), lalu aksesibilitas keyboard. Jangan ulangi lensa yang
sama saat resume — cek `docs/design/design.md` untuk lensa yang belum
dipakai.

### Fase 39 — Pola Dashboard Baru (KpiCard/DonutChart/StatusPill/HeaderCanvas) + Fix Kontras Warna Semantik — ✅ Selesai (2026-09-12)

Melanjutkan backlog Fase 37 (quick-win #7 tinggi baris tabel, #6/#8
native select & dialog) dengan pola baru dari referensi 10 preview
dashboard admin generik (Real Estate, CRM, E-Commerce, HR, Finance,
Healthcare, Marketing, Project Management, dll — satu design system,
dipakai sebagai referensi pola komponen, BUKAN identitas visual satu
brand). Detail lengkap teknis ada di `docs/design/design.md` §4a —
ringkasan produk:

- **`KpiCard`** (component library existing, diperluas): ikon jadi
  lingkaran tinted, delta indicator opsional (↑/↓ persen vs periode
  lalu) — TIDAK dipasang di mana pun saat ini karena `/overview`
  belum menyediakan data perbandingan periode sungguhan (§0: jangan
  mengarang data supaya "kelihatan lengkap").
- **`DonutChart`** (baru) — total di tengah cincin + legend
  persentase, pakai library **recharts** (dipilih via skill internal
  `/pick-ui-library`). Diterapkan di Overview, breakdown "Status
  Kandidat".
- **`StatusPill`** (baru) — konsolidasi mapping status→warna yang
  sebelumnya tersebar ad-hoc per halaman (payment request, invoice,
  margin klien, status karyawan) jadi satu tempat. Status Job Order
  (masih `<select>` interaktif) dan tahap `PlacementStatus` (sistem
  dot 9+ tahap dari Fase 37) SENGAJA tidak dipaksa masuk 3 warna ini —
  beda kebutuhan, bukan celah yang terlewat.
- **`HeaderCanvas`** (baru) — greeting kontekstual + headline + subtext
  + date-range picker. Date-range picker presentasional saja (backend
  belum dukung filter tanggal) — diterapkan di halaman Overview.
- Sidebar: warna nav aktif dari fill solid jadi tint lembut + teks
  `var(--accent)` (prinsip "aksen dipakai pelit"), struktur/urutan
  menu TIDAK berubah.
- Restyle tabel (avatar+nama, `tabular-nums`, `StatusPill`, tinggi
  baris 32-36px) diterapkan ke tabel karyawan (`Employees.tsx`,
  34.67px terverifikasi live) dan tabel invoice Overview — belum
  menjangkau seluruh tabel di app.

**Fix kontras warna semantik hardcoded** (gap yang sempat dicatat-saja
tanpa diperbaiki di Fase 38, lihat catatan pola berulang di atas):
`text-red/rose/emerald/amber-{500,600,700}` dipakai sebagai teks
polos (bukan di dalam badge) gagal WCAG AA di salah satu tema —
dihitung exact via rumus luminance WCAG terhadap latar asli app,
bukan tebakan. ~140 titik di 33 file diperbaiki: `red`/`rose` cukup
ditambah varian `dark:`, `emerald-600`/`amber-600` base-nya harus
dinaikkan ke 700 karena gagal light mode sama sekali (bukan cuma
kasus sempit). Badge/container yang belum pernah dimigrasi dark mode
sama sekali (`bg-{hue}-50/100` + teks matching, tidak pernah
diberi `dark:` di kedua sisi) — beda masalah, SENGAJA belum disentuh,
dicatat sebagai gap terbuka berikutnya.

### Fase 40 — CRM: Multi-Contact per Lead dengan Peran (LeadContact) — ✅ Selesai (2026-09-13)

Hasil riset komparatif terhadap CRM open-source trycompai/crm (MIT,
10rb+ bintang) untuk melengkapi fitur CRM Aeos yang masih sederhana
dibanding tool sejenis. Item pertama dari gap list: satu Lead/deal bisa
punya beberapa PIC dengan peran berbeda (Decision Maker, Champion,
dst.), terinspirasi pola `DealContact` trycompai — beda dari
`Company.contacts` (daftar PIC company secara umum) yang cuma nunjuk
satu kontak "primary" per company.

- Tabel baru `lead_contacts` (junction Lead↔Contact + `role` teks
  bebas, unique per pasangan) — kontak harus berasal dari company yang
  sama dengan lead (divalidasi service layer, ditolak 422 kalau tidak).
- Endpoint: `GET/POST /leads/{id}/contacts`, `PATCH/DELETE
  /leads/contacts/{lead_contact_id}`.
- UI: seksi "Kontak Terlibat" di panel detail Lead (`Leads.tsx`) —
  tambah/hapus PIC dari daftar kontak company, edit peran inline
  (simpan on-blur).
- TIDAK diubah: `Lead.primary_contact`/`contact_name` (properti lama,
  masih company-level default) — ini fitur aditif, bukan pengganti.

### Fase 41 — CRM: Field Kustom Admin-Configurable (Company/Contact/Lead) — ✅ Selesai (2026-09-13)

Item kedua dari gap list trycompai/crm, terinspirasi
`FieldDefinition`/`FieldValue`. Field tambahan bisa didefinisikan
sendiri oleh staf (bukan hardcode di kode) untuk 3 entitas CRM
sekaligus: Company, Contact, Lead.

- Tabel baru: `custom_field_definitions` (entity/key/label/tipe/wajib/
  urutan), `custom_field_options` (opsi untuk tipe `select`),
  `custom_field_values` (nilai per record — satu tabel polimorfik
  melayani ketiga entitas, `entity_id` sengaja tanpa FK DB, divalidasi
  di service layer).
- 9 tipe field: teks, teks panjang, angka, tanggal, checkbox, pilihan,
  URL, email, telepon. Validasi per tipe (angka harus bisa di-parse,
  pilihan harus salah satu opsi terdaftar, wajib-isi ditolak kalau
  kosong).
- Endpoint: `GET/POST /custom-fields/definitions`, `PATCH/DELETE
  /custom-fields/definitions/{id}`, `GET /custom-fields/values`,
  `PUT /custom-fields/values` (upsert).
- UI: komponen `CustomFieldsSection` (reusable) dipasang 3× di
  `Leads.tsx` — level Lead, level Company (sekali per lead, dari
  `company_id`-nya), dan level Contact (expandable per baris di
  "Kontak Terlibat"). Form "+ Field Baru" inline; hapus field pakai
  `confirmToast` (bukan `window.confirm`, yang sudah dilarang sejak
  audit Fase 38).
- TIDAK ada UI di halaman Company/Contact standalone — Aeos belum
  punya halaman detail terpisah untuk Company/Contact presales (cuma
  nempel di Leads.tsx), jadi field kustom company/contact baru bisa
  diisi lewat lead yang menunjuk ke company/contact itu.

### Fase 42 — CRM: Bundel Field Sales-Ops (Target Closing, Alasan Menang/Kalah, Kecepatan Tahap) — ✅ Selesai (2026-09-13)

Item ketiga dari gap list, terinspirasi
`Deal.stageChangedAt`/`closedReason`/`expectedCloseDate`/`lastActivityAt`
trycompai/crm. 4 kolom baru di `Lead`:

- `expected_close_date` — target tanggal closing, diisi manual staf.
- `closed_reason` — alasan menang/kalah, cuma ditampilkan di UI saat
  stage deal/gagal (tidak diwajibkan supaya alur drag-drop Kanban yang
  tidak mengumpulkan alasan tidak terblokir).
- `stage_changed_at`/`last_activity_at` — auto-diisi service layer
  (bukan dari body PATCH klien, supaya tidak bisa dipalsukan), ter-update
  tiap kali stage benar-benar berubah atau ada aktivitas baru dicatat.
- UI: indikator "sudah N hari di tahap ini" di dropdown Tahapan
  (dihitung client-side dari `stage_changed_at`), input Target Closing,
  field Alasan Menang/Kalah kondisional, baris read-only Aktivitas
  Terakhir.

### Fase 43 — CRM: Follow-up Terjadwal & Widget Tugas Jatuh Tempo — ✅ Selesai (2026-09-13)

Item keempat gap list, terinspirasi `Activity.dueAt`/`completedAt`
trycompai/crm. `LeadActivity` (sebelumnya cuma catatan peristiwa yang
sudah terjadi) sekarang bisa juga jadi tugas terjadwal.

- 2 kolom baru: `due_at` (opsional, bisa dipasang ke aktivitas tipe apa
  pun), `completed_at`. Tipe aktivitas baru `tugas` untuk follow-up
  yang belum terjadi (beda dari telepon/meeting/email/catatan yang
  semuanya mencatat yang sudah terjadi).
- Endpoint baru: `GET /leads/activities/due` (daftar tugas jatuh tempo
  lintas semua lead, join ke company/owner, filter `overdue_only`/
  `include_completed`), `PATCH /leads/activities/{id}` (toggle selesai).
- UI: form Aktivitas di `Leads.tsx` dapat input jadwal opsional; daftar
  aktivitas tampilkan checkbox + badge "Terlambat" (merah) untuk tugas
  yang sudah lewat. Widget baru "Tugas Jatuh Tempo" di halaman Pipeline
  (di bawah baris KPI) — daftar lintas lead, klik nama company langsung
  buka detail lead itu, checkbox tandai selesai tanpa pindah halaman.

### Fase 44 — CRM: Tampilan Pipeline Tersimpan (Saved Views) — ✅ Selesai (2026-09-13)

Item kelima gap list, terinspirasi `SavedView` trycompai/crm. Kombinasi
filter Pipeline (tahap/pemilik/pencarian/mode tampilan) bisa disimpan
dan dipanggil ulang, opsional dibagikan ke tim.

- Dua celah UI nyata ditutup sekalian karena baru terlihat justru saat
  merancang fitur ini: input pencarian nama perusahaan (backend sudah
  lama dukung param `q`, tidak pernah punya UI) dan filter "Pemilik"
  (kolom `Lead.owner_id` sudah ada, filternya baru ditambah di
  `service.list_leads`).
- Tabel baru `saved_lead_views` (name/filters JSON/is_shared/created_by).
  Endpoint `GET/POST /leads/saved-views`, `DELETE
  /leads/saved-views/{id}` — didaftarkan SEBELUM `/{lead_id}` di router
  (pola sama `/leads/funnel`) supaya tidak ketangkap sebagai path
  parameter.
- Visibilitas: view privat cuma kelihatan pembuatnya; `is_shared=true`
  kelihatan semua staf presales di tenant yang sama. Hanya pembuat yang
  bisa menghapus (403 kalau bukan).
- UI: pill "Tampilan Tersimpan" di atas tabel Pipeline — klik untuk
  menerapkan filter tersimpan, tombol × untuk hapus (`confirmToast`).
  "+ Simpan Tampilan Ini" menyimpan kombinasi filter yang sedang aktif.

### Fase 45 — CRM: Suppression List (Company/Contact "Jangan Hubungi Lagi") — ✅ Selesai (2026-09-13)

Item keenam gap list, terinspirasi `SuppressedDomain`/`SuppressedContact`
trycompai/crm. Menandai company atau kontak spesifik supaya staf lain
tidak follow-up ulang tanpa sadar (opt-out, sudah jadi klien kompetitor,
komplain, dst.).

- Tabel baru `suppressed_contacts` — menunjuk salah satu dari
  `company_id` (blok seluruh company) atau `contact_id` (blok satu
  orang saja), divalidasi XOR di service layer.
- **Beda sengaja** dari fitur "Black Lists" rekrutmen yang sudah ada
  (alur approval berjenjang menunggu_review→disetujui/ditolak, khusus
  kandidat): suppression company/contact di sini administratif ringan,
  aktif langsung tanpa approval, dan gampang dibatalkan siapa saja role
  presales — bukan keputusan berdampak reputasi. Sama seperti Black
  Lists rekrutmen, TIDAK memblokir hard proses lain (create lead/impor
  CSV tetap jalan) — murni daftar + peringatan visual.
- Endpoint `GET/POST /suppressed-contacts`, `DELETE
  /suppressed-contacts/{id}`.
- UI: halaman baru `/suppressed-contacts` ("Suppression List" di nav
  CRM) — pilih company atau satu kontak, isi alasan, daftar dengan
  tombol "Lepas". Panel detail Lead (`Leads.tsx`) menampilkan banner
  kuning kalau company/kontak lead yang sedang dibuka ada di daftar ini,
  eksplisit menyebut "cuma pengingat, bukan blokir".

### Fase 46 — CRM: Multi-Currency untuk Nilai Potensi Lead — ✅ Selesai (2026-09-13)

Item ketujuh gap list, terinspirasi
`Deal.amount/currency/baseAmount/baseCurrency/fxRate` trycompai/crm,
disederhanakan untuk kebutuhan Aeos yang IDR-sentris — tidak ada
integrasi API kurs live, murni kurs manual snapshot yang diisi staf.

- 2 kolom baru di `Lead`: `currency` (kode ISO 4217, default "IDR" --
  baris lama otomatis tetap IDR tanpa migrasi data), `fx_rate_to_idr`
  (kurs manual saat lead dibuat/diedit, default 1 untuk IDR).
- **Perbaikan bug nyata sekalian ditemukan**: `funnel_stats` sebelumnya
  menjumlah `estimated_value` mentah lintas semua lead -- kalau ada
  currency campuran, penjumlahan itu mencampur satuan uang jadi angka
  yang salah. Sekarang menjumlah `estimated_value * fx_rate_to_idr`.
- Validasi: IDR selalu dipaksa kurs 1 (tidak bisa di-override klien);
  ganti currency ke asing WAJIB sertakan `fx_rate_to_idr` di request
  yang sama -- tidak boleh diam-diam pakai kurs lama/stale.
- UI: semua tampilan per-lead (tabel/kanban/panel detail) format sesuai
  currency aslinya; semua agregat (KPI, total kolom kanban) pakai nilai
  IDR-nya supaya pipeline currency campuran tetap terjumlah benar. Panel
  detail Lead dapat field "Mata Uang" edit-di-tempat -- ganti ke currency
  asing memicu prompt isi kurs sebelum tersimpan.

### Fase 47 — CRM: Sync Gmail/Google Calendar ke Activity Lead — ✅ Selesai (2026-09-13)

Item terakhir gap list trycompai/crm, dan yang paling berat -- butuh OAuth
app terdaftar sendiri di Google Cloud Console (di luar cakupan kode ini).
Modul baru `integrations/` (bukan di dalam `presales/`, mengikuti pola
`esign/` yang juga modul terpisah walau dipicu dari presales).

- **Keputusan arsitektur, berdasar riset codebase nyata dulu sebelum
  membangun** (bukan asumsi): (1) tidak ada scheduler background sama
  sekali di codebase ini (dikonfirmasi dari komentar `billing/
  cycle_close.py` soal keputusan Fase 28) -- jadi sync ini **manual
  per-lead** (tombol "Sync Lead Ini"), BUKAN polling otomatis berkala.
  (2) Koneksi Google **milik staf sendiri** (per-user), bukan tenant-wide
  -- tidak ada pola existing untuk ini, didesain baru. (3) Token disimpan
  apa adanya di DB (tidak dienkripsi), konsisten dengan postur keamanan
  kredensial eksternal yang sudah ada (PrivyID username/password juga
  plaintext env var) -- bukan standar baru yang diperkenalkan.
- Config baru `GOOGLE_OAUTH_CLIENT_ID/SECRET/REDIRECT_URI` -- kosong =>
  fitur nonaktif (503), pola sama persis `AI_BASE_URL`/`SMTP_HOST`.
- Tabel baru `google_mailbox_connections` (token akun Google per staf);
  `LeadActivity` dapat `external_source`/`external_id` untuk dedup supaya
  sync berulang tidak menduplikasi entri yang sudah pernah diimpor.
  Endpoint: `GET /integrations/google/authorize`, `GET .../callback`
  (publik, tanpa Bearer -- redirect browser dari Google, keamanan
  ditanggung `state` JWT bertanda tangan), `GET .../status`,
  `DELETE .../connection`, `POST .../sync/{lead_id}`.
- Sync menarik Gmail (email dari/ke kontak lead) dan Google Calendar
  (agenda yang melibatkan kontak lead) dalam window sejak sync terakhir
  (atau 90 hari kalau baru pertama), mencatat sebagai `LeadActivity`.
- **2 bug nyata ditemukan & diperbaiki lewat tes** (bukan lewat Google
  sungguhan -- kredensial produksi tidak tersedia di sesi ini): (1)
  callback OAuth tidak punya header Authorization (redirect browser dari
  Google), jadi konteks tenant tidak pernah terisi -- diperbaiki dengan
  menyisipkan `tenant_id` ke `state` JWT dan mengisi konteks manual di
  callback. (2) SQLite menyimpan datetime timezone-aware sebagai naive,
  bikin perbandingan kedaluwarsa token error -- diperbaiki dengan pola
  normalisasi yang sama yang sudah dipakai di modul lain untuk masalah
  yang sama.
- UI: seksi "Sync Google" di panel detail Lead -- tombol hubungkan/putus
  akun, status koneksi + waktu sync terakhir, tombol sync per lead.
- **Belum diverifikasi langsung ke Google sungguhan** (perlu OAuth app +
  akun Google asli) -- 11 tes otomatis meng-mock seluruh pemanggilan API
  Google untuk memvalidasi logikanya; status "belum dikonfigurasi"
  (503 + pesan jelas) sudah diverifikasi hidup di browser.

### Fase 48 — CRM: Ringkasan AI Lead — ✅ Selesai (2026-09-13)

Trycompai/crm punya "AI enrichment" (agent riset web + evidence-scoring
`ContactFact`/`FactBand` VERIFIED/PROBABLE/POSSIBLE) yang tadinya ditandai
di luar cakupan Aeos. Setelah ditanya kenapa tidak dibangun, fitur ini
**didesain ulang jadi lebih sempit & aman** alih-alih diporting apa adanya:

- **Alasan tidak meniru trycompai persis**: `core/llm.py` di Aeos cuma
  chat completion polos -- **tidak ada web search/scraping/tool-calling**
  sama sekali. Meniru "AI enrichment" (minta LLM "cari tahu" fakta
  perusahaan dari nama saja) berisiko tinggi berhalusinasi untuk
  perusahaan kecil Indonesia yang nyaris pasti tidak ada di data training
  model manapun -- bisa menyesatkan staf sales dengan fakta palsu yang
  terdengar meyakinkan.
- **Redesain**: LLM cuma merangkum data yang staf sendiri SUDAH masukkan
  ke Aeos (catatan, aktivitas terbaru, kontak & peran, field sales-ops,
  nilai potensi + mata uang) jadi briefing 3-5 kalimat siap pakai untuk
  follow-up -- bukan "riset" fakta baru. System prompt eksplisit melarang
  LLM mengarang informasi di luar data yang diberikan.
- Tabel baru `ai_lead_briefs` (riwayat ringkasan tersimpan, pola sama
  `AIScreening`); endpoint `POST/GET /ai/leads/{lead_id}/brief` (guard
  `AI_PRESALES_ROLES`, ikut pola router AI existing -- `presales_router`
  di dalam `ai/router.py`, bukan modul terpisah).
- UI: seksi "Ringkasan AI" di panel detail Lead -- tampilkan ringkasan
  tersimpan terakhir + tombol "Buat Ringkasan AI"/"Buat Ulang Ringkasan".
- **Diverifikasi hidup di browser dengan AI sungguhan** (bukan cuma
  mock): ringkasan yang dihasilkan terbukti berpijak pada data lead asli
  (nilai potensi & jumlah TKI yang disebut cocok dengan data di tabel
  pipeline), bukan karangan.


### Fase 49-58 & Fase 67-73 (audit 2026-10-08) — Ringkasan Status *(sinkronisasi 2026-10-30)*

Fase-fase ini sudah ada di kode dan `CHANGELOG.md` tetapi belum punya bagian
di §5. Bagian ini hanya mencatat status; rinciannya ada di `CHANGELOG.md`
(dan `docs/design/FULL_AUDIT-2026-10-08.md` untuk Fase 67-73).

| Fase | Isi | Status | Commit |
|---|---|---|---|
| 49 | Absensi: RBAC endpoint tulis/baca (`ATTENDANCE_ROLES`) + filter role di ⌘K | ✅ Selesai (2026-09-14) | `2249a8d` |
| 50 | HRD: gap-fill profil karyawan (identitas, kontak darurat one-to-many, perpanjangan kontrak + batas PKWT 5 tahun, tab Absensi) | ✅ Selesai (2026-09-14) | `d06af5f` |
| 51 | HRD: validasi otomatis rekening bank karyawan (api.co.id, best-effort) | ✅ Selesai (2026-09-15) | `94b373c` |
| 52-56 | Sprint 1-4 audit desain 2026-09-15 + DES-015 (reminder kontrak, konfirmasi hapus, editor bracket PPh21, Kanban, badge dark mode) | ✅ Selesai (2026-09-15) | `957cb2d` |
| 57 | Audit backend keamanan & logika (eskalasi `platform_admin` ditutup, traversal `/files`, RBAC billing) + uang payroll/pajak/invoice `Decimal` | ✅ Selesai (2026-09-24) | `3a77db0` |
| 58 | Redesign Chat (nama pengirim, sidebar berkelompok, toolbar hover, composer) | ✅ Selesai (2026-09-24) | `49e4431` |
| 67 *(audit)* | Phase 0: definisi piutang tunggal, `ConfirmDialog` untuk aksi tak terbatalkan, redirect sesi kedaluwarsa | ✅ Selesai (2026-10-08) | `478ad8a` |
| 68 | Phase 1: code splitting per route, primitive state, format tanggal tunggal | ✅ Selesai (2026-10-08) | `5f290c7` |
| 69 | Phase 2: panel detail lead, stepper payroll, header tablet | ✅ Selesai (2026-10-08) | `604f21e` |
| 70 | Phase 3 gelombang 1: `DataTable` (tabel tersisa dimigrasi di putaran lanjutan) | ✅ Selesai (2026-10-08) | `d69a0d9`, `892e62b` |
| 71 | Phase 4: kartu tabel di HP, navigasi keyboard, label form, kontras | ✅ Selesai (2026-10-09) | `74a770f` |
| 72 | Phase 5: jurnal payroll `Decimal` (akun 2-1400), `useMe`, Vitest di CI | ✅ Selesai (2026-10-09) | `7c65f22` |
| 73 | Phase 6: tinjauan sebelum finalisasi payroll, draf pengingat penagihan | ✅ Selesai (2026-10-09) | `b3af559` |
| — | Putaran lanjutan audit: peluang AI #3-#10 (melengkapi #1-#2 di Fase 73), token dicabut saat password berubah, lock dependensi, cek gap siklus | ✅ Selesai (2026-10-09 s/d 2026-10-10) | `892e62b` … `c992002` |

Catatan penomoran: "Fase 67" dipakai dua kali, untuk PoC avatar video (bagian
Fase 67 di atas) dan untuk audit Phase 0 (`478ad8a`).

## 6. Spesifikasi Inti: Saltab Digital *(baru)*

Pengganti dokumen Excel "Saltab". Satu `Payslip` = satu baris; komponen berupa
line-item `PayslipComponent`.

| Kelompok | Komponen | Perlakuan |
|----------|----------|-----------|
| Pemasukan (billable) | Gaji pokok **prorata**, tunjangan **prorata**, lembur, insentif, reimbursement, perjalanan dinas, kompensasi UU Cipta Kerja (ops.), THR (ops.) | Masuk gross, ditagihkan ke klien (proyek), kena PPh21 sesuai aturan |
| Potongan | PPh21, **BPJS tanggungan karyawan**, kasbon/cash advance, admin bank (non-Mandiri Rp 3.500 — config daftar bank), hold salary | Mengurangi THP |
| Pass-through | **BPJS tanggungan perusahaan** | **Bukan pendapatan karyawan** (di luar gross/THP/PPh21); ditagihkan ke klien dan masuk invoice |

Aturan perhitungan:

1. **Prorata otomatis** dari absensi tervalidasi:
   `gaji_pokok_prorata = gaji_pokok × hari_efektif ÷ hari_kerja_sebulan`
   (tunjangan idem). Nilai dapat di-*overwrite* manual di grid dengan jejak audit.
2. **THP = Σ pemasukan − Σ potongan.**
3. Grid editable ala spreadsheet + ekspor Excel/PDF (menggantikan file Saltab manual).
4. Angka BPJS dari mesin `bpjs/engine.py` (employer vs employee) menjadi satu
   sumber kebenaran untuk payslip, rekap iuran portal, dan invoice.
5. Kasbon: saldo per karyawan + cicilan n-bulan (config), potongan otomatis hingga lunas.
   Hold salary: flag + rilis pada run berikutnya sebagai komponen pemasukan.

**Komposisi invoice proyek (otomatis per klien per periode):**

| Line item | Sumber |
|---|---|
| Σ komponen pemasukan karyawan klien tsb | Saltab |
| BPJS tanggungan perusahaan | mesin BPJS |
| Fee management | % / flat dari kontrak |
| PPN | rate config (terpisah dari kode) |

## 7. Workflow Payment Request — PR *(baru)*

Satu mesin PR untuk kedua jalur (pemohon berbeda: Ops untuk proyek setelah klien
approve; HR untuk internal):

```
PR {nomor, tipe: proyek|internal, ref payroll_run, jumlah, lampiran}
DIAJUKAN (pemohon)
  → MENUNGGU_ATASAN      approver: rantai configurable per tenant (contoh: COO)
      ↘ DITOLAK (+catatan) → revisi → ajukan ulang
  → DISETUJUI_ATASAN
  → DIEKSEKUSI           Finance menjalankan pembayaran (checklist transfer per bank)
  → jurnal otomatis → Accounting
```

**Rantai approval multi-level (✅ terimplementasi):** tenant dapat mengonfigurasi
urutan tahap (`GET|PUT /payment-requests/approval-chain`, PUT khusus admin/
management) — tiap tahap menunjuk satu **user spesifik** atau satu **peran staf**.
Hanya approver tahap berjalan yang dapat memutus; setuju di tahap non-akhir
melanjutkan ke approver berikutnya (notifikasi otomatis); tolak di tahap mana pun
menggugurkan PR. Setiap keputusan tersimpan per tahap + audit log. Tanpa rantai →
management/admin mana pun memutus.

Semua transisi tercatat di modul `audit` + notifikasi in-app/email.

## 8. Spesifikasi Inti: Accounting ala Accurate *(baru)*

### 8.1 Bagan Akun (Chart of Accounts)

- Entitas `Account`: kode (format `1-1000`, dst.), nama, `parent_code` (hierarki
  grup ala Accurate), `group_type`
  (`aset_lancar · aset_tetap · liabilitas_pendek · liabilitas_panjang · ekuitas ·
  pendapatan · hpp · beban_usaha · beban_lain · pendapatan_lain`),
  saldo normal (debit/kredit), flag `is_cash_bank`, `is_control_ar_ap`, `is_active`.
- Saldo akun **tidak disimpan** — selalu dihitung dari jurnal (single source of truth).
- Template default ±60 akun untuk jasa outsourcing: PPN Keluaran/Masukan,
  Utang Gaji/PPh21/BPJS, Piutang Klien, Uang Muka Klien, kelompok aset tetap +
  akumulasi penyusutan, prive, laba ditahan, dst.
- CRUD per tenant; akun yang sudah termutasi tidak boleh dihapus.

### 8.2 Jurnal Umum & Memorial

- `JournalEntry.status`: `memorial` (draft) → `posted`. Saat posting divalidasi:
  debit = kredit, tanggal dalam periode `open`, semua akun aktif.
- `JournalLine` bertambah kolom: `account_id` (FK ke bagan akun), dimensi analisis
  `client_id` / `project_id` (opsional), memo baris.
- Aturan arsitektur: modul lain **tidak boleh** menulis tabel jurnal langsung —
  hanya melalui mesin auto-journal (8.3).

### 8.3 Mesin Auto-Journal

- Config `JournalRule` per tenant: `event_code → pasangan akun debit/kredit +
  sumber nilai`. Contoh event: `invoice_issued`, `invoice_paid`,
  `payroll_finalized_internal`, `payroll_finalized_proyek`, `pr_executed`,
  `purchase_bill_received`, `purchase_bill_paid`, `asset_acquired`,
  `depreciation_monthly`, `asset_disposed`, `opening_balance`.
- **Idempoten**: satu dokumen sumber → tepat satu jurnal (unique constraint pada ref).
- Setiap jurnal menyimpan referensi balik ke dokumen sumber (invoice / payroll run /
  bill / aset) sehingga setiap angka laporan dapat ditelusuri asalnya.

### 8.4 Modul Transaksi

| Modul | Isi | Jurnal otomatis |
|---|---|---|
| Penjualan | Invoice (modul finance, sudah ada) | Dr Piutang Usaha / Cr Pendapatan + Cr PPN Keluaran |
| Kas & Bank | Penerimaan/pembayaran, transfer antar rekening, **rekonsiliasi bank** | Dr/Cr Kas-Bank vs akun lawannya |
| Pembelian | Bill vendor (operasional, kantor, reimbursement klien) + status utang | Dr Beban/Aset + Dr PPN Masukan / Cr Utang Usaha |
| Aset Tetap | Daftar aset, metode garis lurus, masa manfaat | Perolehan; **penyusutan bulanan otomatis**; disposisi |
| Payroll | Dari Fase 9 (`FINALIZED`) | Dr Beban Gaji+BPJS / Cr Utang Gaji, PPh21, BPJS |

### 8.5 Periode & Tutup Buku

- `AccountingPeriod` per bulan dengan status `open/closed`.
- Tutup buku = lock periode + jurnal ikhtisar otomatis (L/R → Laba Ditahan Tahun Berjalan).
- Input backdate ke periode tertutup ditolak; pembukaan ulang periode wajib
  meninggalkan jejak di modul audit.

### 8.6 Dimensi Analisis Klien/Proyek

- Baris jurnal dapat diberi dimensi klien/kontrak → **laba rugi per kontrak klien**
  (pendapatan − biaya langsung tenaga kerja − reimbursable).
- Laporan konsolidasi tetap level entitas; dimensi hanya memecah analitik —
  pembeda vertikal untuk pitch "margin per klien".

### 8.7 Laporan

Buku besar per akun per periode · neraca saldo bulanan + YTD · laba rugi
bulanan/YTD **dan per dimensi klien** · neraca · **arus kas metode tidak
langsung** · aging piutang · kartu utang · mutasi & depresiasi aset tetap.

### 8.8 AI Layer Akuntansi (pembeda)

Memanfaatkan infrastruktur modul `ai` yang ada (LLM kompatibel OpenAI, RAG,
embedding). Semua jawaban AI berbasis data terstruktur yang bisa diverifikasi,
bukan teks bebas.

| # | Fitur | Nilai |
|---|-------|-------|
| 1 | **Auto-kategori + OCR** — foto faktur/nota/bill → draft transaksi pembelian + saran COA (belajar dari riwayat tenant) | Input berkali-kali lipat lebih cepat; akurasi naik seiring pemakaian |
| 2 | **Rekonsiliasi bank cerdas** — impor mutasi rekening, matching fuzzy ke jurnal/invoice, penjelasan item yang tidak cocok | Tutup buku cepat; uang menggantung ketahuan |
| 3 | **Asisten tutup buku** — checklist otomatis: selisih balance, invoice tanpa jurnal, mutasi anomali, usulan jurnal penyesuaian | Mengurangi ketergantungan pada akuntan senior |
| 4 | **Tanya laporan (NL → SQL terverifikasi)** — "Berapa margin proyek Bank Daerah Jaya Q3?" dijawab dari query ter-audit | Eksekusi/sales bisa analisis mandiri tanpa Excel |
| 5 | **Narasi eksekutif otomatis** — ringkasan bulanan Bahasa Indonesia + sorotan per kontrak | Manajemen hemat waktu membaca laporan |
| 6 | **Prediksi pembayaran klien** — skor risiko telat bayar dari histori invoice → prioritas collection | Cash flow lebih terprediksi |
| 7 | **Deteksi anomali & kepatuhan** — duplikasi bill, transaksi tak wajar, sanity-check PPN sebelum pelaporan | Menurunkan risiko kesalahan pajak |

## 9. Spesifikasi Inti: Chat Workspace ala Slack *(baru)*

### 9.1 Konsep & Model Data

| Konsep | Implementasi |
|---|---|
| Workspace | = tenant |
| Channel | `type`: public · private · dm · broadcast · entity-linked; `scope`: tenant \| project (+ref entitas/proyek) |
| Keanggotaan | `ChannelMember` — untuk channel proyek diturunkan otomatis dari placement |
| Pesan | `Message` — `parent_id` untuk thread, edit terlacak, soft delete |
| Interaksi | `Reaction` (emoji), pin/bookmark, reminder |
| Belum dibaca | `ReadState` per user per channel → unread badge |
| Lampiran | memakai modul storage yang ada |
| Pencarian | PostgreSQL full-text search (config Bahasa Indonesia) |

### 9.2 Model Hak Akses (bagian paling kritis)

| Peran | Direktori user | Channel | Mention/DM |
|---|---|---|---|
| Admin, Management, Finance, HR, Business Dev, Recruiter, Operations | seluruh tenant | semua channel tenant + semua proyek | siapa pun |
| **Karyawan outsourcing** (akun ESS, role `karyawan`) | **hanya**: sesama karyawan se-proyek + anggota tim Ops proyeknya | channel proyeknya (`#proyek-…`, broadcast read-only) | hanya anggota scope — autocomplete menyaring dan server menolak mention di luar scope |

Aturan penguat:

1. Scope karyawan = himpunan proyek dari **placement aktif**-nya (bisa >1).
2. Placement berakhir/pindah → keanggotaan channel dicabut otomatis; akses baca
   arsip channel lama hilang (privasi antar klien).
3. Broadcast channel proyek: Ops mengumumkan jadwal/shift; karyawan hanya bisa baca & reaction.
4. Semua batasan dipaksakan di **server** (REST + WebSocket): pencarian direktori,
   autocomplete mention, validasi mention per pesan, DM initiation.
5. Karyawan internal (staff) tidak terbatas.

### 9.3 Channel Otomatis & Integrasi Entitas

- Job order dibuat → `#jo-{klien}-{posisi}` (anggota: recruiter + tim Ops terkait).
  Thread diskusi halaman job order me-link ke channel ini.
- Payrol proyek disubmit → pesan status di `#payroll-{bulan}` dengan ringkasan
  per klien; perubahan status approval klien ikut ter-update sebagai pesan sistem.
- Placement baru → invite ke `#proyek-{klien}` + thread onboarding.
- Notifikasi interaktif: kartu pesan dengan tombol (Approve/Reject PR, dsb.);
  penekanan tombol tetap divalidasi ulang RBAC di server; hasil aksi dikirim
  sebagai balasan thread.

### 9.4 Teknis

- WebSocket native FastAPI; handshake autentikasi JWT yang sama dengan REST.
- Presence & typing indicator bersifat ephemeral (tidak dipersisten).
- Delivery idempoten: klien melakukan dedup berdasarkan message id.
- Scale-out multi-instance nanti memakai Redis pub/sub — desain manager
  koneksi dibuat pluggable sejak awal.

### 9.5 Moderasi & Keamanan

Admin tenant dapat menghapus pesan siapa pun; pengguna dapat melaporkan pesan;
semua moderasi tercatat di audit log. Data pribadi karyawan tidak tampil lintas
scope. Chat bukan kanal dokumen legal — kontrak/PKS tetap lewat modul dokumen+TTE.

### 9.6 Gelombang 2 — AI Kolaborasi *(✅ terimplementasi)*

1. **@AEOS** di DM: jawaban atas pertanyaan tenant via RAG lintas aplikasi yang sudah ada.
   Mention `@AEOS` di channel/DM mana pun memicu jawaban dari data lintas app
   terverifikasi (pipeline, job order, kandidat, karyawan, PR, invoice, payrol,
   laba rugi); balasan diposting sebagai pesan bot AEOS per tenant. Tanpa
   `AI_BASE_URL` tetap berfungsi dengan ringkasan deterministik.
2. **Rangkuman thread** panjang menjadi poin-poin keputusan/tugas — tombol 🧵 Rangkum
   pada thread; hasil diposting AEOS ke thread.
3. **Digest harian**: 📋 panel digest di Chat — item deterministik: PR menunggu
   approval, payrol menunggu persetujuan klien, job order jatuh tempo ≤7 hari,
   kontrak berakhir ≤14 hari, invoice overdue. Karyawan melihat versi portal
   (cuti menunggu + pengingat clock GPS).
4. **Slash command** dieksekusi server-side: `/help`, `/pr status`, `/jo status [kw]`,
   `/cuti sisa`, `/cuti ajukan <jenis> <mulai> <selesai> [alasan]` — perintah
   personal hanya di DM (privasi); hasil dijawab bot AEOS sebagai thread reply.
5. Routing pertanyaan ke tim/peran yang tepat bila AI tidak bisa menjawab:
   kata kunci dipetakan ke Finance / HR-Ops / HR / Recruiter / Business Dev dan
   disertakan pada balasan @AEOS.

Pemisahan paket: fitur AI (@AEOS, rangkuman) ter-guard lisensi **ai_addon**;
slash command & digest gratis mengikuti chat.

## 10. Spesifikasi Inti: Talent Pool & CV Standardization *(baru)*

### 10.1 Pipeline Pemrosesan CV

```
Upload (PDF / DOCX / scan / foto)
  → deteksi jenis dokumen: ada text-layer? (pypdf/python-docx) : OCR
  → normalisasi teks + pembersihan layout
  → LLM structured extraction → JSON sesuai skema tetap (validasi ketat)
  → draft profil kandidat + render draf CV standar bertemplate
  → REVIEW recruiter: field ber-confidence rendah disorot wajib dicek
  → FINALIZE → masuk talent pool, siap matching & submission
```

- **Confidence score per field**; di bawah threshold = wajib review manusia.
- File asli tidak pernah ditimpa/dihapus — tersimpan sebagai bukti sumber.
- Pipeline bisa dijalankan ulang (re-process) saat skema/prompt naik versi.

### 10.2 Skema Data Kandidat Seragam

| Kelompok | Field |
|---|---|
| Identitas | Nama lengkap, no. HP, email, domisili (kota), tanggal lahir |
| Pendidikan | Jenjang, institusi, jurusan, tahun lulus, IPK (opsional) — array |
| Pengalaman kerja | Perusahaan, posisi, periode, industri (ops.), ringkasan tugas — array |
| Skill & sertifikasi | Skill (array), sertifikasi {nama, penerbit, tahun}, bahasa + tingkat |
| Khas outsourcing | **Kesiapan penempatan** (segera/n-minggu), **lokasi yang bersedia** (multi-kota), **expected salary**, preferensi jenis kontrak |
| Meta | Sumber CV, tanggal masuk, status talent pool (baru · diproses · placed · non-aktif) |

### 10.3 Dokumen CV Standar

- Render HTML → PDF dari template tenant: logo, warna aksen, footer kontak
  (konfigurasi branding per tenant).
- Struktur selalu sama: header identitas → ringkasan profil → pengalaman →
  pendidikan → skill/sertifikasi → data penempatan.
- **Versi & snapshot**: tiap finalize membuat versi baru; saat kandidat
  disubmit ke job order, PDF versi terkunci ikut tersimpan sebagai bukti
  apa yang dikirim ke klien pada waktu itu.
- Tampilkan foto kandidat: toggle opsional per tenant (beberapa klien mensyaratkan).

### 10.4 AI & Infrastruktur

- OCR sejak awal: dokumen tanpa text-layer diproses lewat model vision pada API
  LLM yang sudah dikonfigurasi (satu panggilan: OCR + ekstraksi terstruktur).
- DOCX memakai parser python-docx; prompt & skema berversi (config terpisah).
- Screening/matching AI (Fase 6) membaca data terstruktur ini, bukan teks mentah.

### 10.5 Integrasi & Kepatuhan

- Filter/facet pencarian talent pool per field skema (domisili, skill, kesiapan, dsb.).
- Submission kandidat otomatis melampirkan CV standar versi terkunci.
- CV berisi data pribadi → patuh UU PDP: consent saat sumber eksternal, retensi
  configurable, hak hapus atas permintaan subjek.

## 11. Kebutuhan Non-Fungsional

| Aspek | Kebutuhan |
|-------|-----------|
| Arsitektur | Modular monolith (FastAPI); batas modul dijaga; entitlement tanpa memecah deployment |
| Frontend | React SPA; **design system Notion-style** (§Fase 7); responsif; Bahasa Indonesia |
| Data | PostgreSQL; file di object storage MinIO/S3; SQLite+folder lokal untuk dev |
| Multi-tenant | Shared schema + `tenant_id`; provisioning via `/platform/tenants`; lisensi per tenant |
| Keamanan | JWT, RBAC per peran **dan per jenis payrol**; token approval klien berbatas waktu & cakupan; audit trail penuh |
| Kepatuhan | Rate/config pajak-BPJS-bank **terpisah dari kode**; retensi dokumen; opsi self-host; **kontak lead hasil scraping (Fase 20) = data pribadi UU PDP** — dasar hukum pemrosesan, consent, dan retensi mengikuti pola yang sama dengan CV kandidat (§14) |
| Data sourcing *(baru, Fase 20)* | Scraping eksternal (LinkedIn dst.) berjalan out-of-band dari request path utama (worker terpisah, rate-limited, akun scraping terisolasi dari akun bisnis) — kegagalan/blokir sumber eksternal tidak boleh mengganggu ketersediaan modul lain |
| Deployment | Docker Compose (Caddy TLS produksi); path Kubernetes terbuka |
| Realtime | WebSocket native FastAPI untuk chat & notifikasi interaktif; Redis pub/sub saat scale-out multi-instance |

## 12. Metrik Keberhasilan

Operasional (warisan v1.0, dievaluasi dengan data riil):

1. 100% klien baru & lead tercatat di sistem dalam 1 bulan pemakaian.
2. Waktu pencarian dokumen legalitas klien < 1 menit.
3. Time-to-submit kandidat per job order turun ≥ 30%.
4. Tidak ada kontrak/addendum lewat jatuh tempo tanpa reminder.

Tambahan v1.1 (fokus Saltab & komersial):

5. Waktu penyusunan Saltab per siklus turun ≥ 70% vs Excel manual.
6. **Nol selisih** angka antara Saltab ↔ slip gaji ↔ rekap BPJS ↔ invoice.
7. Siklus approval klien (submit → approve) terukur; target median ≤ 2 hari kerja.
8. Pasca Fase 7: ≥ 1 tenant eksternal aktif berbayar dalam 6 bulan.
9. Pasca Fase 10: tutup buku bulanan ≤ 3 hari kerja dengan asisten AI.
10. Pasca Fase 11 (engagement): WAU chat tim staff ≥ 70% dalam 3 bulan;
    ≥ 50% karyawan outsourcing aktif bulanan di channel proyeknya.
11. Pasca Fase 13: median waktu CV mentah → profil final < 5 menit; akurasi
    ekstraksi field inti ≥ 90% sebelum review.

Tambahan v3.0/v3.1 (4-Cloud metered, AI Interview menyusul):

12. Auto `prospek→aktif` ≥ 95% dari placement pertama tercatat via audit
    `client.auto_activated` (Fase 14).
13. Faktur DJP terbit ≤ 1 hari kerja setelah `Invoice.sent` (Fase 14).
14. Median AI Matching talent→final <5 menit, akurasi field ekstraksi ≥90%,
    match-click→hire conversion terlacak (Fase 14).
15. Interview→onboard median ≤14 hari kerja (Fase 15).
16. **100% panggilan AI tercatat** di `ai_usage_events` (nol panggilan tak
    terlacak) — prasyarat langsung penagihan SKU AI Add-on akurat (Fase 17).
17. Job Portal: ≥1 lamaran masuk lewat jalur publik per tenant aktif dalam
    3 bulan pasca-aktivasi (Fase 16) — indikator kanal sourcing baru benar
    dipakai, bukan cuma tersedia.

Tambahan Fase 20 (presales — lead sourcing s.d. esign, direncanakan):

18. Median waktu draft → quotation terkirim (setelah approval) turun
    signifikan vs proses Word/Excel manual saat ini (baseline diukur
    sebelum go-live).
19. **Nol quotation terkirim tanpa approval** tercatat (`approved_by`
    wajib terisi sebelum status `sent`).
20. Median time-to-signed untuk agreement klien (dari `sent` ke Privy
    sampai `completed`) terukur dan dipublikasikan sebagai baseline.
21. Tingkat keberhasilan scraping LinkedIn (request sukses vs
    diblokir/rate-limited) dipantau sejak pilot volume kecil — bukan
    metrik target angka tetap di awal, karena baseline belum ada.

## 13. Halaman & Alur Utama

Shell baru (lihat mockup): sidebar workspace → grup kategori → halaman; app
launcher; ⌘K lintas app; tema terang/gelap. **Direvisi 2026-09-05**:
pengelompokan halaman TIDAK LAGI mengikuti struktur 4-Cloud v3.0 —
sejak Opsi G (§4.4.2), grouping berdasarkan 5 kategori fungsi nyata
(CRM/Recruitment/Workforce/Finance & Accounting/Administration),
branding "Cloud" dihapus dari UI. Nama modul kode di `apps.py` TETAP
tidak berubah (lihat tabel §4.3) — ini murni perubahan label & grouping
tampilan. Daftar sub-item definitif ada di
`docs/design/component-implementation-spec.md` §3.0 — tabel di bawah
ini ringkasannya, jangan dianggap sumber utama kalau ada beda.

```
Login ──► Beranda (Overview, 9 widget lintas kategori)
  CRM              : Pipeline (tabel/papan), Klien + dokumen legalitas,
                      Lead Sourcing (Fase 20 — daftar company+contact hasil
                      scraping/manual), Quotation (builder template visual,
                      approval, kirim), Agreement (builder template visual,
                      internal review, kirim untuk esign)
  Recruitment      : Job Orders (pipeline 13-tahap; tab "Candidates" di
                      dalam Job Order Detail — Kanban per-tahap
                      PlacementStatus, MENGGANTIKAN halaman "Kandidat"
                      terpisah yang sempat direncanakan, koreksi
                      2026-09-05 — Talent Pool adalah satu-satunya
                      database kandidat, bukan dua; Fase 21 — field
                      benefit/jam kerja, generate dokumen JO, pilih mode
                      interview manusia/AI, offering call; Fase 24 —
                      field tambahan posisi/level/dst ala MYOHRIS),
                      Talent Pool (upload CV → auto-profil + CV
                      standar bertemplate, AI Matching 0-100+explain),
                      AI Interview (Fase 30 — mode suara real-time
                      self-hosted ditambah, performa belum divalidasi;
                      mode teks async tetap default), Black Lists (Fase
                      29), Referral (Fase 27 — kode referral karyawan,
                      insentif, toggle on/off)
  Workforce        : Karyawan, kontrak, dokumen legal, BPJS+asuransi,
                      Absensi (Fase 31 — clock-in/out GPS+selfie di web
                      Portal Saya, pengajuan lembur karyawan), ESS, TTE,
                      Payroll (Saltab, Approval klien via token, PPh21 —
                      dipindah dari bekas Revenue Cloud; sengaja di sini
                      karena soal karyawan)
  Finance & Accounting : Invoice + faktur DJP, Kas & Bank, Pembelian,
                      Aset Tetap, Payment Request (bekas Revenue Cloud)
                      + Tutup Buku, Jurnal & Bagan Akun, Laporan
                      (termasuk per klien), Tanya-Laporan AI (bekas
                      Govern Cloud, digabung ke sini)
  Administration   : Rate Configuration (rename dari "Tarif & Rate"),
                      Billing & Saldo Credit (Fase 28 — subscription,
                      top-up, riwayat transaksi), Settings & RBAC
  Chat (gratis)    : Channel, DM, thread — tersambung entitas (job order,
                      payrol, proyek); karyawan outsourcing ter-scope
  AI Add-on        : Asisten @AEOS, RAG kontrak, forecast — cross-cutting,
                      tidak masuk 5 kategori manapun; manifestasi konkretnya
                      sudah tersebar sebagai fitur AI per modul (AI
                      Interview di Recruitment, Tanya-Laporan AI di
                      Finance & Accounting, dst) dan ditagih lewat saldo
                      credit terpadu (§4.4), bukan lagi SKU terpisah

Publik (tanpa login, per-tenant white-label):
  /careers/{tenant_slug}         : Listing lowongan publik (Job Portal, Fase 16)
  /careers/{tenant_slug}/{jo_id} : Detail + form lamaran (guest-apply)
  /careers/track                 : Cek status lamaran via token
  /clients/portal/{token}        : Portal Klien (Fase 32) — monitoring
                                    kehadiran & lembur read-only, token
                                    persisten, tanpa akun AEOS
```

## 14. Batasan & Asumsi

- Multi-tenant shared schema sudah dibangun dan dipertahankan; isolasi per tenant
  via `tenant_id` + RBAC.
- TTE tersertifikasi via integrasi PrivyID — sandbox dulu, kredensial produksi menyusul.
- Regulasi (PPh21 TER, BPJS, PPN) berubah berkala: semua rate di config table,
  versi tarif dicatat per periode payroll agar laporan historis tetap konsisten.
- Approval klien ber-token dirancang read-only dan terbatas periode; klien tidak
  menjadi user penuh di fase ini.
- Mobile app (Flutter) tetap kanal sekunder; prioritas utama tetap web.
- CV kandidat = data pribadi (UU PDP): consent, retensi configurable, hak hapus
  atas permintaan subjek; template CV standar tidak boleh menampilkan data
  sensitif di luar yang disetujui tenant.
- Chat adalah kanal operasional harian, bukan pengganti dokumen legal; retensi
  pesan mengikuti kebijakan tenant. Moderasi menjadi tanggung jawab admin
  tenant — sistem menyediakan alatnya (hapus pesan, lapor, audit log).
- **Strategi model AI (v3.1) — fitur berbasis teks**: AEOS memakai model
  berbayar/frontier untuk performa terbaik, bukan wajib self-hosted gratis —
  biaya ditagih ke klien + margin (via SKU AI Add-on, §4.3), diukur nyata
  lewat `ai_usage_events` (Fase 17). Ini tetap berlaku untuk screening,
  matching, ekstraksi dokumen, narasi akuntansi, dan penilaian AI Interview
  mode teks (Fase 19). Self-hosted (Ollama/vLLM) tetap opsi arsitektur
  terbuka untuk klien yang mensyaratkan data tidak keluar infrastruktur
  sendiri (`core/llm.py` sudah provider-agnostic) — belum jadi prioritas
  eksekusi untuk fitur teks.
- **Pengecualian khusus voice real-time (2026-09-02)**: AI Interview Fase 2
  (percakapan suara, lihat penutup §5) **dibangun self-hosted**
  (LiveKit + faster-whisper; TTS akhirnya OpenAI `gpt-4o-mini-tts` karena
  kualitas TTS self-hosted ditolak, lihat Fase 30), BUKAN beli dari vendor
  voice-AI pihak ketiga —
  kebalikan dari prinsip di atas, sengaja, khusus kapabilitas ini saja
  (alasan bisnis: hindari biaya per-menit + lock-in vendor untuk kapasitas
  yang berpotensi dipakai volume tinggi). Jangan generalisasi keputusan ini
  ke fitur AI lain tanpa instruksi eksplisit — default tetap "bayar untuk
  performa" di atas.
- **Job Order cascade guard — ✅ Selesai**: `DELETE /job-orders/{id}`
  sekarang lempar 422 dengan pesan jelas (`assert_not_referenced`,
  `core/database.py`) kalau JO masih punya `Placement`/`InterviewSchedule`
  terkait, bukan 500 mentah lagi. (Bullet ini tadinya mencatat gap —
  dikoreksi karena sudah diperbaiki, bukan dihapus begitu saja, supaya
  jejaknya tetap ada.)
- **AI Interview Fase 2 (voice real-time) — ✅ Selesai, kode ada** (lihat
  penutup §5, 2026-09-02) — jangan lagi diasumsikan belum tersedia. Mode
  teks (Fase 19) dan mode voice sama-sama live; uji mikrofon sungguhan
  sudah dilakukan di CPU (2026-09-26, 2026-10-29), validasi latensi di
  server ber-GPU masih tertunda (lihat §5 dan §15).
- **Lead sourcing via scraping LinkedIn (Fase 20, keputusan sadar
  2026-09-03)**: risiko diketahui dan diterima secara eksplisit, bukan
  luput dari perhatian — (1) teknis: LinkedIn aktif mendeteksi/memblokir
  scraping otomatis, mitigasi via headless browser + delay manusiawi +
  akun scraping terpisah dari akun bisnis; (2) hukum: kontak individu
  hasil scraping = data pribadi (UU PDP), konsultasi tim legal SPC
  wajib dilakukan sebelum go-live, bukan asumsi default aman. Disarankan
  mulai dari pilot volume kecil sebelum scale up (lihat metrik #21).
- **Nama produk/brand belum final (per 2026-09-03)**: dokumen ini masih
  memakai nama kerja "Aeos"/"AI Enterprise OS". Riset nama alternatif
  sedang berjalan di luar dokumen ini (kandidat awal seperti
  "Cadence"/"Cadens" sudah ditolak karena konflik trademark software
  yang sudah ada). **Begitu nama final diputuskan, seluruh dokumen ini
  — termasuk judul, referensi kode `apps.py`, dan nama tenant demo —
  perlu di-pass ulang untuk konsistensi penamaan.**

## 15. Backlog Terbuka

Item yang sudah diputuskan atau dispesifikasikan tetapi belum ada, atau baru
sebagian ada, di kode per 2026-10-30. Status diambil dari kode dan
`CHANGELOG.md`, bukan dari rencana. Bagian ini sengaja hanya memuat item
di tabel berikut; sisa opsional lain tetap dicatat di bagian fase masing-masing.
Item yang sudah selesai tetap dicantumkan dengan status ✅ supaya nomor
rujukannya tidak bergeser.

| # | Item | Status | Kondisi sebenarnya & bukti | Rujukan |
|---|---|---|---|---|
| 1 | Auto-reload & metode bayar tersimpan (Xendit) | 🟡 Backend selesai (2026-10-31) | Backend: `billing/payment_methods.py` (token kartu Xendit.js/GoPay, tanpa PAN/CVV), `billing/auto_reload.py` + `billing/charges.py` (outbox + kunci compare-and-set, rekonsiliasi `unknown` dengan key sama, retry +15m/+1j/+6j), blokir metered (`service.assert_metered_allowed`, pre-check `core/llm.py`), renewal + gagal bayar (`billing/renewal.py`, flag `BILLING_RENEWAL_ENFORCEMENT` default mati). Test sandbox `tests/test_billing_{payment_methods,auto_reload,renewal,webhook_idempotency}.py`. Belum: UI `Billing.tsx` (tab metode bayar, banner gagal bayar), verifikasi endpoint Payment Methods/Payment Requests di akun Xendit (`TODO verifikasi Xendit` di `core/payment/xendit.py`), cron produksi `run-auto-reload`/`run-renewals` | §4.4.1, §4.4.5, Fase 28 item 5; `docs/03-architecture/billing-opsi-g-completion.md`; CHANGELOG [Unreleased] |
| 2 | Kwitansi resmi | 🟡 Backend selesai (2026-10-31) | `billing/receipts.py`: satu kwitansi per pembayaran berhasil, nomor `AEOS/KW/{tahun}/{urut}` urut lintas tenant, snapshot penjual (`AEOS_SELLER_*`) & pembeli (`/billing/profile`), PDF reportlab immutable (`GET /billing/receipts/{id}/pdf`), `receipt_id` di riwayat transaksi. Default non-PKP (tanpa PPN). Belum: kolom unduh di UI, e-meterai untuk kwitansi > Rp5 jt (v1 manual) | §4.4.5, Fase 28 item 6 |
| 3 | Langganan tahunan | 🟡 Backend selesai (2026-10-31) | `TenantSubscription.billing_period`/`period_fee`/`discount_percent`/`current_period_end`; `POST /billing/subscribe {billing_period}`, `GET /billing/plans`. Diskon dari env `BILLING_ANNUAL_DISCOUNT_PERCENT`; **besaran belum diputuskan, default kosong = paket tahunan tidak ditawarkan**. Jatah saldo tetap reset bulanan. Belum: toggle bulanan/tahunan di UI | §4.4.5, Fase 28 item 5 |
| 4 | Blacklist sebagai blocking check | ✅ Selesai (2026-10-31) | `blacklist/matching.py` (cocokkan `candidate_id` + email/telepon/NIK ternormalisasi, hanya `disetujui`) dipakai `recruitment/service.py` (422 di `create_placement`/`update_placement_status`, filter `match_candidates`), `ai/service.py::match_job_order`, `talentpool/service.py::list_talentpool` (`include_blacklisted`), dan `job_portal/service.py` (ditandai lewat audit, respons publik identik). Flag `is_blacklisted`/`candidate_is_blacklisted` di response internal; test `tests/test_blacklist_enforcement.py` | Fase 29 (lanjutan 2026-10-31); CHANGELOG [Unreleased] |
| 5 | Validasi GPU | 🟡 Sebagian | **Suara (Fase 30):** wiring, uji E2E kandidat sintetis (Fase 66), dan uji mikrofon sungguhan (2026-09-26, 2026-10-29) sudah dijalankan di CPU; latensi & turn-taking di server GPU belum, dan `docker-compose.prod.gpu.yml` belum diuji di mesin GPU. **Avatar (Fase 67):** wiring CPU (renderer static) terverifikasi E2E dan di Chrome; flashhead-server belum pernah dibangun/dijalankan, jadi lip-sync Bahasa Indonesia, latensi, dan kapasitas/VRAM belum terukur | Fase 30, Fase 66, Fase 67; CHANGELOG "deploy produksi interview suara" & Fase 67 |
| 6 | Foto avatar per tenant | ✅ Selesai (2026-10-31) | Kolom `ai_interview_settings.avatar_image_key`/`avatar_image_updated_at` (migrasi `57b5ffb1923e`); `PUT·DELETE·GET /ai-interview/settings/avatar-image` (validasi + normalisasi di `ai_interview/service.py::normalize_avatar_image`, consent wajib, audit `ai_interview.avatar_image_changed/removed`); endpoint agen `voice/avatar-image` → `agent/avatar_fallback.py::fetch_reference_image` → `reference_image_b64` di `avatar-worker/server.py`; kartu `frontend/src/components/AvatarImageCard.tsx`. Fallback env `AVATAR_REFERENCE_IMAGE` tetap. Test `tests/test_ai_interview_avatar.py`, `avatar-worker/tests/test_reference_image.py`. Belum: E2E dengan LiveKit/renderer sungguhan, storage S3/MinIO, cek wajah tunggal (tidak ada util) | Fase 67 (lanjutan 2026-10-31); CHANGELOG [Unreleased] |
| 7 | Chat presence/typing indicator | ✅ Ada di kode (dicek 2026-12-14) | Protokol `hello/ping/presence.set/typing.*` di `chat/realtime/hub.py` (dipakai `chat/router.py`), frontend `lib/chat/typingSender.ts`, `typingStore.ts`, `awayDetector.ts`; tes `backend/tests/test_chat_realtime.py`, `typingStore.test.ts`, `chatEvents.test.ts`. Belum tercatat di CHANGELOG | §9.4, Fase 11 |
| 8 | "Lupakan kandidat" (UU PDP) menghapus NIK; interaksi dengan blacklist | ✅ Selesai (2026-11-29) | `talentpool/service.py::forget_candidate` kini mengosongkan semua PII profil (termasuk `ktp_no`/NIK, `address`, `birthdate`, `birthplace`, agama, gender, status nikah, golongan darah, pendidikan, gaji harapan, deskripsi), menghapus riwayat pengalaman serta file CV asli/standar dan foto dari storage. Keputusan Brian 2026-11-29: kandidat dengan entri blacklist aktif (`menunggu_review`/`disetujui`) menyisakan HANYA HMAC-SHA256 berkunci `SECRET_KEY` dari NIK/email/telepon ternormalisasi di `blacklist_entries.nik_hash/email_hash/phone_hash` (migrasi `a7c3e9f1b2d4`); `blacklist/matching.py` mencocokkan pendaftaran ulang lewat hash itu. Kandidat tanpa entri aktif tidak menyisakan identitas apa pun; entri yang ditolak membuang hash-nya. Catatan: mengganti `SECRET_KEY` memutus pencocokan hash lama | Fase 13 (§10.5), Fase 29 (lanjutan 2026-10-31) |
