# Changelog

Semua perubahan penting pada AI Enterprise OS dicatat di sini.

Format mengikuti [Keep a Changelog](https://keepachangelog.com/id/1.1.0/).

## [Unreleased]

### Fixed — Audit menyeluruh 2026-12-25

Sumber: pembacaan seluruh modul backend, uji acak seluruh endpoint di PostgreSQL, dan penelusuran 26 halaman di browser sebagai admin, HR, dan karyawan. Tanpa migrasi. Tes: `backend/tests/test_audit_2026_12_25.py`.

- **Tanggal "hari ini" selalu WIB.** Server berjalan di UTC, sehingga sebelum pukul 07.00 WIB absen masuk, jatuh tempo, dan tanggal jurnal tercatat di hari sebelumnya.
- **Akuntansi:** neraca memakai tanda yang benar untuk akun kontra; arus kas tidak langsung menghitung semua akun ekuitas dan akumulasi penyusutan; buku besar menampilkan saldo awal tahun; transaksi kas/bank, tagihan, aset, dan penyusutan di periode tertutup ditolak (dulu tersimpan tanpa jurnal); penyusutan tidak bisa dobel atau mendahului tanggal perolehan, dan bulan terakhir mengambil sisa; pecahan rupiah dibulatkan supaya jurnal selalu seimbang; baris rekening koran yang diabaikan bisa dikembalikan ("Batal abaikan").
- **Form transfer antar rekening** menyebut jelas rekening tujuan dan rekening asal, dan keduanya wajib.
- **Invoice & payment request:** hold gaji yang sudah dilepas tidak ditagihkan dua kali; run payroll klien sendiri diutamakan; membatalkan invoice membalik jurnalnya; invoice batal tidak bisa dihidupkan lagi; total payment request tidak bisa melebihi sisa run.
- **Payroll:** karyawan yang sudah punya slip di run lain pada periode yang sama tidak digaji dua kali; jurnal finalisasi menangani hold yang dilepas dan PPh 21 negatif; kirim saltab tanpa SMTP kini gagal dengan pesan jelas (dulu tampak berhasil).
- **Rekrutmen:** job order menjadi `filled` saat kuota terpenuhi dan terbuka lagi bila karyawan batal; offering tidak bisa dikirim untuk placement yang sudah selesai; nomor karyawan/job order tidak terpakai ulang setelah ada yang dihapus; lamaran publik dengan email milik kandidat lain hanya mengisi data yang kosong.
- **CRM:** quotation baru tidak memundurkan tahap lead; agreement hanya berstatus terkirim bila e-sign berhasil; impor CSV lead yang gagal tidak meninggalkan data setengah jadi.
- **KPI:** periode tertutup juga menolak review dan penguncian; mengubah butir yang sudah direview mengembalikannya ke antrean.
- **Absensi:** nilai lembur tidak masuk akal ditolak; absen masuk melengkapi baris lembur yang sudah ada.
- **Chat:** `@Budi tolong cek` dan `@channel tolong cek` kini mengenali orangnya; menulis alamat email tidak lagi memberi notifikasi ke semua orang berdomain sama; karyawan bisa memanggil `@AEOS`; balasan wajib ke pesan di channel yang sama.
- **Sinkron Google:** menyinkronkan satu lead tidak lagi memotong riwayat email dan jadwal lead berikutnya.
- **Dashboard:** kontrak yang sudah diperpanjang dan invoice batal tidak ikut dihitung; slip yang belum final tidak terlihat karyawan; halaman tidak lagi memanggil endpoint staf sebelum profil termuat.
- **Validasi:** angka, tanggal, dan teks di luar batas mendapat 422 dengan pesan, bukan galat 500; pelanggaran batasan database menjadi 409/422 (`app/core/db_errors.py`).
- **Email pengembalian dokumen HR** tidak lagi berisi satu alamat bawaan untuk semua tenant: kosong sampai diisi di Pengaturan Email Dokumen HR (halaman Job Order), dan surat penawaran/kontrak ditolak dikirim selama masih kosong. Nilai yang sudah tersimpan tidak diubah.
- **KPI:** permintaan bersamaan pertama ke pengaturan KPI tidak lagi gagal.
- **Dependensi frontend:** `npm audit fix` untuk paket yang bisa diperbarui tanpa perubahan besar.

### Added — Audit 2026-11-11 Phase 3-6 (lanjutan): pencarian server, aksi massal, Payroll mobile, wallet Decimal, Xendit, AI gaji & absensi

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` §8, §10, C10, Top-20 #8, §15 #3 dan #4.

- **Pencarian server-side (`q`)** pada jurnal (keterangan/referensi), invoice (no. invoice/faktur, nama klien), absensi (nama/NIK), placement (kandidat/job order), quotation & agreement (nama perusahaan lead). `%` dan `_` dicari sebagai karakter biasa; total `X-Total-Count` dihitung sesudah filter. Kotak cari di Daftar Jurnal dan tabel invoice. Test: `tests/test_server_search.py`.
- **Aksi massal di `DataTable`** (`bulkActions`): kotak centang, pilih semua baris yang lolos filter, bilah "n dipilih" dengan Unduh CSV terpilih. Dipakai di daftar Karyawan (ekspor), antrean koreksi absensi/lembur/cuti (Setujui terpilih; tolak tetap satu per satu karena butuh alasan), dan invoice (Tandai lunas terpilih, konfirmasi dengan mengetik jumlah). Dijalankan berurutan lewat endpoint per baris yang sama.
- **Payroll per langkah di layar sempit:** di bawah `md`, `/payroll` dibagi Siapkan → Run → Slip → Laporan (`?langkah=`), dengan tombol Kembali/Lanjut; desktop tidak berubah. Aksi header (`HeaderCanvas`) kini boleh membungkus baris; di 390 px tombol + Run Payroll dulu terpotong di luar layar.
- **Saldo wallet & ledger billing dalam `Decimal`** (C10, bagian sisa): kolom `Mapped[Decimal]`, aritmetika `to_money` (2 desimal, setengah ke atas). Tanpa migrasi (kolom tetap `Numeric(14,2)`). Test: `tests/test_billing_decimal.py`.
- **Verifikasi Xendit terhadap dokumen publik** (tanpa akun): hasil di `docs/03-architecture/xendit-verifikasi-2026-11.md`. Adapter masih memakai Payments API v2 yang digantikan v3; migrasi butuh sandbox. Perubahan yang didukung dokumen: header `api-version` dan `idempotency-key` di Customers, `business_name` maks 50, nama event webhook v3 diterima, tampilan kartu v3, id charge `payment_request_id`. Test kontrak tanpa jaringan: `tests/test_xendit_contract.py`.
- **Tinjauan dampak perubahan gaji** (§15 #4): `POST /employees/{id}/salary-impact` menghitung gaji, PPh 21 TER, BPJS dua sisi, admin bank, take-home, dan biaya perusahaan sebelum/sesudah dengan mesin slip yang sama, plus temuan (penurunan, lonjakan, tarif TER, batas upah BPJS, slip belum final yang masih memakai gaji lama). Ditampilkan di dialog konfirmasi gaji. Ringkasan AI opsional dan berlabel.
- **Triase impor absensi** (§15 #3): `POST /attendance/import/preview` memeriksa CSV tanpa menulis (duplikat, jam mustahil, lembur berlebih, tanggal masa depan, karyawan tidak aktif/di luar masa kerja, menimpa absensi mobile/ESS). Halaman Absensi: Periksa File → Terapkan.

### Fixed

- Impor absensi dengan dua baris karyawan+tanggal yang sama dalam satu file dulu gagal 500 (dua record baru bentrok di `uq_attendance_record_day`); kini baris terakhir menang.

### Added — Audit 2026-11-11 Phase 6 (sebagian): "kenapa ditolak?" & asisten tutup buku

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` §15 #1 dan #2. Deterministik, tanpa LLM.

- **Penjelasan penolakan:** lima penolakan yang paling sering ditemui kini membawa kode stabil di `X-Error-Code` (`app/core/errors.py`): run payroll periode yang sama sudah ada, invoice tanpa payroll, invoice periode yang sama sudah ada, jurnal di periode tertutup, dan PR dari payroll yang belum final. Pesan `detail` tidak berubah. Toast error global menambahkan aturannya dan tombol langkah berikutnya (mis. "Buka Payroll", "Periode & Tutup Buku") dari `lib/rejectionHelp.ts`.
- **Asisten tutup buku:** kartu Checklist Tutup Buku (Akunting → AI & Rekonsiliasi) kini menampilkan langkah bernomor (yang wajib dulu, lalu pengingat sesuai urutan kerja), tiap langkah dengan apa yang harus dilakukan dan tautan satu klik ke halaman tempat mengerjakannya (`lib/closeChecklist.ts`). Temuan baru: baris rekening koran periode itu yang belum dicocokkan (pengingat, tidak memblokir).
- Belum: tinjauan dampak perubahan gaji ke take-home/BPJS/PPh 21 (§15 #4) dan triase impor absensi (§15 #3).

### Changed — Audit 2026-11-11 Phase 5 (sebagian): nomor dokumen, header keamanan, istilah, anggaran bundle

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` C9, §13, §14, §6.

- **Nomor invoice & payment request** tidak lagi `COUNT(*) + 1`: invoice yang dihapus dulu membuat nomor terakhir terpakai ulang, dan dua request bersamaan berebut nomor yang sama (500). Kini urutan tertinggi + 1, disisipkan di savepoint dan dicoba ulang (maks. 5 kali) bila bentrok dengan `uq_invoice_tenant_no` / `uq_pr_tenant_number`. Format nomor dan urutan berjalan lintas tahun tidak berubah. Test: `tests/test_document_numbers.py`.
- **Header keamanan:** nginx frontend mengirim `X-Content-Type-Options`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Permissions-Policy`, dan CSP dalam mode **Report-Only** (pelanggaran hanya tampil di console browser, belum memblokir); Caddy menambah HSTS (tanpa preload). Belum diuji di container (Docker tidak tersedia saat dikerjakan): periksa console setelah deploy sebelum CSP ditegakkan.
- **Istilah menu = judul halaman:** Clients → Klien, Employees → Karyawan, Attendance → Absensi, Accounting → Akunting, Users → Pengguna, Rate Configuration → Tarif & Rate, Audit → Jejak Audit, My Portal → Portal Saya, Tenant Management → Manajemen Tenant, Referrals → Referral. Istilah industri (Payroll, Job Order, Talent Pool, Pipeline) tetap.
- **Saldo wallet billing dikunci per baris** (C10): `record_credit_transaction` mengambil siklus anggaran dan akun kredit dengan `SELECT … FOR UPDATE` (nilai dibaca ulang setelah kunci didapat), jadi dua event metered bersamaan tidak bisa sama-sama lolos cek saldo atau saling menimpa debit. Tanpa migrasi; SQLite mengabaikan kuncinya.
- **Anggaran bundle di CI** (`npm run size`): entry ≤ 120 KB gzip (kini 100 KB), chunk mana pun ≤ 175 KB.
- Belum (butuh keputusan atau akses luar): kolom saldo wallet ke `Decimal` penuh (kini `float` di atas `Numeric(14,2)`), verifikasi Xendit di sandbox sungguhan, lazy-load LiveKit & grafik, memecah `EmployeeDetail.tsx`.

### Changed — Audit 2026-11-11 Phase 4: aksesibilitas & target sentuh

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` §10, §11, §6 "Platform hints". Frontend saja.

- **Target ≥ 24 px (WCAG 2.5.8):** tombol sort header `DataTable` (dulu 16 px), tombol pensil edit di detail karyawan (dulu 14×14), dan tombol "Halaman baru" di sidebar (dulu 14×14).
- **Nama aksesibel:** tombol ikon tadi kini punya `aria-label` (dulu hanya `title`); tombol lihat sandi di Login memakai `aria-label` + `aria-pressed`.
- **Login:** `autocomplete="username"` / `"current-password"` supaya pengelola sandi bekerja.
- **Petunjuk pintasan sesuai OS** (`lib/platform.ts`): "Ctrl+K" di Windows/Linux, "⌘K" di Mac (top bar, tip bar, palet perintah, Login).
- **Diperiksa dengan axe-core** (WCAG 2.0/2.1/2.2 A & AA) di Login, Karyawan, detail karyawan, Klien, Finance, Accounting, Pengguna, Payroll (termasuk dialog Run Payroll), Absensi, dan Quotations: 0 pelanggaran.
- Belum: alur Payroll per langkah untuk mobile, pesan validasi bawaan browser yang masih berbahasa Inggris.

### Changed — Audit 2026-11-11 Phase 3: list ber-batas, ekspor CSV, batas input

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` §5 "Large datasets", §8, §13, C11.

- **Backend, list tanpa batas kini ber-`limit`/`offset` + `X-Total-Count`:** `GET /accounting/journal`, `/finance/invoices`, `/recruitment/placements`, `/quotations`, `/agreements` (default & maksimum 1.000, helper `core/pagination.py`), dan `/attendance/records` (maksimum 20.000 karena kalender butuh satu bulan penuh). Bentuk respons tetap array polos; default = batas atas sehingga data yang selama ini tampil tidak tiba-tiba terpotong.
- **Jurnal:** filter tahun/bulan memakai rentang tanggal (`entry_date >= awal AND < akhir`), bukan `extract()` yang mengabaikan index; `month` di luar 1-12 ditolak 422. Halaman Accounting → Jurnal kini dipaginasi di server (100 per halaman, terbaru dulu); kolom tidak lagi bisa diurutkan karena sort satu halaman menyesatkan.
- **Peringatan "Daftar terpotong"** (`TruncatedNotice`) di Finance, Absensi, Quotations, Agreements bila total di server lebih besar dari yang termuat.
- **`DataTable`:** `exportName` menampilkan tombol "Unduh CSV (n baris)" yang mengekspor semua baris dalam urutan sort aktif (`lib/csv.ts`: BOM UTF-8, kutip yang benar, sel berawalan `= + - @` dinetralkan). Dipakai di Karyawan, Klien, dan Invoice. Opsi kolom `truncate` memotong teks panjang jadi satu baris dengan tooltip; dipakai di nama klien (Klien & Invoice).
- **Batas input klien & lokasi klien** (`core/validation.py`): panjang mengikuti kolom (`String(n)`), spasi tepi dibuang, nama tidak boleh kosong, tanggal kontrak harus di tahun 1900-2100. Nama 300 karakter kini 422, bukan 500 di PostgreSQL.
- Belum: pencarian server-side pada list baru ini, mengganti lookup `?limit=1000` dengan select berpencarian, dan pilih banyak baris + aksi massal.

### Changed — Audit 2026-11-11 Phase 2 (sisa): konfirmasi modal, tab di URL, daftar Karyawan ringkas

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` §7 U3, U4, U7, §9. Frontend saja.

- **Run Payroll** kini dikonfirmasi lewat `confirmDialog` (modal), bukan toast di pojok kanan atas. Dialog menyebut periode, jenis run (dan klien untuk run proyek), jumlah karyawan aktif, dan daftar anomali sebagai poin. Teks tombol "+ Run Payrol" dan "Buat Invoice dari Payrol" diseragamkan menjadi "Payroll".
- **Ganti role pengguna** tidak lagi langsung tersimpan saat dropdown berubah: dialog menampilkan role lama → baru; mencabut role admin diberi peringatan dan tombol merah. Batal mengembalikan pilihan lama; berhasil diberi toast.
- **Tab di URL (`?tab=`)** di detail Karyawan, Klien, Job Order, Talent Pool, dan Accounting (`lib/tabParam.ts`). Reload atau tautan yang dibagikan membuka tab yang sama; nilai tidak dikenal jatuh ke tab pertama; pergantian tab tidak menambah riwayat Back.
- **Daftar Karyawan:** tabel kini mulai di ±390 px pada 1280×720 (dulu 593 px, di bawah lipatan). Header salam diganti `PageHeader`; empat `KpiCard` menjadi satu deret ringkas (`KpiStrip`, komponen baru); digest kepatuhan dan "Tanya Kontrak (AI)" dilipat jadi satu baris masing-masing (digest menampilkan jumlah per jenis dan terbuka otomatis dari tautan `#kepatuhan`); antrean koreksi absensi, lembur, dan cuti dipindah ke bawah tabel, jumlah yang menunggu tampil di deret KPI sebagai tautan.
- Tombol "Tutup" form karyawan baru memakai gaya sekunder (U6).

### Fixed — "Lupakan kandidat" kini menghapus NIK, alamat, dan tanggal lahir (UU PDP)

Menutup PRD §15 #8.

- `forget_candidate` mengosongkan semua data pribadi di profil kandidat (NIK, alamat, tanggal & tempat lahir, agama, gender, status nikah, golongan darah, pendidikan, gaji harapan, deskripsi, dll.), menghapus riwayat pengalaman, dan menghapus file CV asli/standar serta foto dari storage.
- Blacklist tetap jalan: bila kandidat punya entri blacklist aktif, yang disimpan hanya hash HMAC-SHA256 (kunci `SECRET_KEY`) dari NIK/email/telepon di entri tersebut. Pendaftaran ulang dengan identitas yang sama tetap tertangkap. Entri yang ditolak membuang hash-nya. Mengganti `SECRET_KEY` memutus pencocokan hash lama.
- Migrasi `a7c3e9f1b2d4`: kolom `nik_hash`, `email_hash`, `phone_hash` di `blacklist_entries`.

### Changed — Kolom rupiah di Rate Configuration & tautan Overview mengikuti izin

Lanjutan audit 2026-11-11. Frontend saja.

- **Rates:** delapan kolom rupiah memakai `CurrencyInput` -- batas atas lapisan tarif PPh 21/TER, PTKP (diri, kawin, per tanggungan), batas upah BPJS Kesehatan dan JP, serta biaya transfer bank (edit & tambah). Kolom persentase/tarif, hari jatuh tempo, dan kategori JKK tetap kolom angka biasa.
- **Overview:** tautan "Buka →" pada kartu domain dan "Lihat detail →" pada ringkasan mendesak hanya tampil bila role boleh membuka modul tujuannya (`canOpenPath`), tidak lagi mengantar ke halaman "Tidak ada akses".

### Fixed — Form tidak lagi dikosongkan sebelum tahu hasilnya

Lanjutan audit 2026-11-11 (C3). Tujuh form memanggil `reset()` saat submit, sehingga isian hilang walau server menolak dan terlihat seperti berhasil. Kini reset hanya di `onSuccess`: Portal Saya (koreksi absensi, pengajuan lembur, pengajuan cuti/izin, ganti password), tautkan akun portal di detail karyawan, tambah bank di Rate Configuration, dan riwayat pengalaman di panel Talent Pool. Pesan penolakannya sudah ditangani handler error mutasi global.

### Changed — Kolom rupiah berformat di Finance & Payroll

Lanjutan audit 2026-11-11 Phase 1 (§9). Frontend saja.

- `CurrencyInput` kini juga bekerja di form berbasis `FormData` (`name` + `defaultValue`): angka polos dikirim lewat input tersembunyi, jadi kode pembaca form tidak berubah, dan `form.reset()` ikut mengosongkannya.
- Enam kolom nominal berpindah dari `<input type="number">` ke `CurrencyInput` (pemisah ribuan saat diketik, awalan "Rp", label aksesibel): Finance — DPP faktur pajak, fee management, jumlah arus kas; Payroll (Saltab) — nominal komponen (edit & tambah), nominal gaji ditahan.
- Nilai desimal dibulatkan ke rupiah sebelum ditampilkan di kolom; tanpa itu `3500,5` terbaca ulang sebagai `35005`.
- Form Arus Kas dikosongkan dan memberi toast setelah tersimpan (dulu isian tertinggal, mudah tercatat dua kali).
- Accounting menyusul: harga perolehan aset, jumlah tagihan pembelian, dan jumlah transaksi kas/bank.
- Baris jurnal debit/kredit juga memakai `CurrencyInput` (rupiah bulat; jurnal tidak memakai sen -- keputusan 2026-11-12), dengan total berjalan "Debit · Kredit · Seimbang/Selisih" di bawah baris. Form akun baru (COA) hanya direset saat berhasil.
- Belum disentuh: Rates dan form lain.

### Added — Audit 2026-11-11 Phase 1: fondasi design system

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` §12 & roadmap Phase 1. Frontend saja.

- **`Dialog`** (`components/ui/Dialog.tsx`): modal umum di atas `<dialog>` native (latar inert, Escape menutup, fokus terkurung dan kembali ke pemicu), pasangan `ConfirmDialog`. Lima overlay buatan tangan (`<div className="fixed inset-0">` tanpa semantik dialog) dimigrasikan: pratinjau slip gaji (Payroll & detail karyawan), alasan placement gugur dan pilihan dokumen onboarding (Job Order), kamera selfie absensi (Portal Saya), dan palet perintah ⌘K.
- **`FormField`**: label + kontrol + petunjuk + error yang selalu tersambung (`htmlFor`, `aria-describedby`, `aria-invalid`). Dipakai pertama di form Pengguna, yang sebelumnya berlabel placeholder; kolom password kini `type="password"` (dulu teks polos) dan teks bantuannya cocok dengan tombol "Buat Akun".
- **`PillTabs`**: filter aktif kini ditandai `aria-pressed`, bukan hanya warna.
- **Token `--shadow-overlay`** (light & dark) menggantikan literal bayangan yang disalin ke 6 overlay.
- **ESLint** (`eslint.config.js`, `npm run lint`, langkah baru di CI): sengaja sempit — `react-hooks/rules-of-hooks` (error) dan `exhaustive-deps` (warning). Baseline: 0 error, 8 warning yang belum disentuh. Dependensi dev baru: `eslint`, `typescript-eslint`, `eslint-plugin-react-hooks`.
- Belum termasuk (sengaja, sapuan besar): memakai `CurrencyInput` di ±70 kolom rupiah lain, dan `FormField` di form selain Pengguna.

### Changed — Audit 2026-11-11: pengaman edit gaji pokok

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` Top-20 #5. Tanpa migrasi.

- **Dulu** gaji pokok diedit di kolom angka polos tanpa label dan tersimpan dengan satu klik: Rp 6.600.000 bisa menjadi Rp 66.000.000 tanpa konfirmasi, tanpa pesan, tanpa jejak.
- **Kini** (`components/SalaryEditForm.tsx`): nominal berformat ribuan saat diketik (`CurrencyInput` baru di `components/ui`), lalu dialog konfirmasi menampilkan lama → baru beserta persentasenya. Perubahan besar (naik ≥ 50% atau turun ≥ 30%) diberi peringatan dan tombol merah. Nilai yang tidak berubah menutup form tanpa request; berhasil/gagal selalu diberi toast.
- **Backend:** perubahan gaji pokok dicatat di audit log (`employee.salary_changed`, detail `old`/`new`); `base_salary` negatif ditolak (422) saat membuat maupun mengubah karyawan.
- **Riwayat:** tab Riwayat karyawan menampilkan kartu "Perubahan Gaji Pokok" untuk role yang boleh membaca audit (admin/management). HR tetap bisa mengubah gaji tetapi tidak melihat kartu ini.
- Test: 3 test baru di `tests/test_hrd.py`; Vitest `lib/salary.test.ts`.

### Changed — Audit 2026-11-11: sidebar & halaman mengikuti izin role

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` Top-20 #4. Tanpa migrasi.

- **Satu sumber kebenaran.** `core/permissions.py` kini punya `NAV_AREAS` (area halaman → role yang lolos guard data utamanya) dan `GET /auth/me` mengirim `allowed_areas`. Sidebar dan quick action ⌘K disaring dari situ (`frontend/src/lib/navAccess.ts`); daftar `roles` per item di `Layout.tsx` yang dulu harus disinkronkan manual (dan separuhnya kosong) dihapus, kecuali Portal Saya & Tenant Management.
- **Yang berubah bagi user:** role non-admin tidak lagi melihat menu yang pasti 403. Contoh: `finance` kini hanya melihat Overview, Chat, Payment Requests, Finance, Accounting, Rate Configuration, Billing (dulu juga Pipeline, Clients, Quotations, Agreements, Job Orders, Employees, Payroll). Admin tetap melihat semuanya.
- **Halaman terlarang** yang dibuka lewat URL/bookmark menampilkan satu halaman "Tidak ada akses ke halaman ini" (`ForbiddenPage`), bukan lagi KPI nol + tombol aksi aktif di samping tabel "Tidak ada akses".
- `EMPLOYEES_VIEW_ROLES` menggantikan literal `(*HRD_ROLES, "operations")` di `hrd/router.py` (perilaku sama).
- Test: `tests/test_nav_areas.py` memanggil endpoint utama tiap area sebagai tiap role dan mencocokkannya dengan `allowed_areas`, plus memastikan daftar area frontend = backend. Vitest `navAccess.test.ts`.
- Belum tercakup: tautan "Buka →" di kartu Overview masih muncul untuk modul yang tidak boleh dibuka (mengarah ke halaman "Tidak ada akses").

### Fixed — Audit 2026-11-11 Phase 0: alur role non-admin & kegagalan yang senyap

Sumber: `docs/design/FULL_AUDIT-2026-11-11.md` (Top-20 #1, #2, #3, #6, #9). Tanpa migrasi.

- **Role non-admin tidak bisa menyelesaikan alurnya.** Dropdown klien di Finance (Generate Invoice), Job Orders, Payroll proyek, Accounting, dan Overview memanggil `GET /clients` yang khusus role CRM, sehingga `finance`/`recruiter`/`hr`/`operations` mendapat dropdown kosong tanpa pesan (dan tombol "+ Job Order Baru" mati). Kini ada lookup baca-saja: `GET /clients/options` (id + nama), `GET /clients/site-options` (lokasi kerja, untuk HR), dan `GET /auth/users/options` (id + nama anggota tim aktif, untuk pemilik lead & pewawancara). Role-nya di `core/permissions.py` (`CLIENT_LOOKUP_ROLES`, `CLIENT_SITE_LOOKUP_ROLES`, `USER_LOOKUP_ROLES`); modul Klien dan daftar akun lengkap **tetap** tertutup seperti sebelumnya. Hook frontend: `src/api/lookups.ts`.
- **Mutasi yang gagal kini selalu memberi tahu user.** 108 dari 223 mutasi tidak punya jalur error: Run Payroll periode ganda (409), Generate Invoice tanpa payroll (422), buat pengguna dengan email terdaftar (409) gagal tanpa pesan. `MutationCache.onError` global (`src/api/mutationErrors.ts`) menoast pesan backend untuk mutasi yang tidak menanganinya sendiri; yang sudah menampilkan error sendiri ditandai `meta: { errorHandled: true }`. Mutasi baru otomatis ikut jaring ini.
- **Error validasi terbaca.** `detail` 422 FastAPI (daftar objek) dulu tampil sebagai `[object Object]`; kini `field: pesan` (`formatErrorDetail` di `api/client.ts`).
- **Form Pengguna** tidak lagi dikosongkan saat server menolak; reset dan toast sukses hanya setelah akun benar-benar dibuat.
- **Guard produksi.** `APP_ENV=production` menolak start bila `SECRET_KEY` masih nilai bawaan/contoh, kosong, atau < 32 karakter. Bootstrap menolak membuat admin pertama dengan `ADMIN_PASSWORD` bawaan/contoh/kosong/< 8 karakter (instalasi yang adminnya sudah ada tidak terpengaruh). **Perhatian deploy:** pastikan `SECRET_KEY` di `.env.production` minimal 32 karakter sebelum upgrade.
- Catatan perilaku: dropdown pemilik lead/pewawancara kini hanya memuat pengguna **aktif**.
- Test: `tests/test_lookups.py`, `tests/test_production_guards.py`, 3 area baru di `test_rbac_matrix.py`; Vitest `mutationErrors.test.ts` + `formatErrorDetail`.

### Added — Fase 28 lanjutan: billing Opsi G (auto-reload, metode bayar, kwitansi, tahunan, gagal bayar)

Rencana & keputusan: `docs/03-architecture/billing-opsi-g-completion.md` (K1–K19 memakai usulan default). Satu migrasi `4b32d019ebc2`.

- **Metode bayar tersimpan**: tambah kartu (token Xendit.js, kartu tidak pernah lewat backend) dan GoPay (account linking), set default, hapus. Hanya ID/token gateway + metadata tampilan aman (brand, 4 digit terakhir, masa berlaku, nomor e-wallet tersamar) yang disimpan. Request berisi `card_number`/`cvv` ditolak 422. Ada test regresi skema yang memastikan tidak ada kolom PAN/CVV.
- **Auto-reload sungguhan**: saat sisa saldo (jatah siklus + top-up) turun di bawah ambang, Rp100.000 ditagih otomatis ke metode bayar default, tanpa batas bulanan. Pemicunya outbox di transaksi debit, dengan kunci compare-and-set sehingga paling banyak satu charge per tenant. Eksekusi lewat cron `POST /platform/internal/run-auto-reload` dan jalur reaktif sinkron di awal aksi metered. Hasil timeout direkonsiliasi dengan idempotency key yang sama; tidak pernah dibuat key baru. Retry +15 menit / +1 jam / +6 jam, lalu berhenti.
- **Aturan gagal bayar**: auto-reload gagal membuat **hanya fitur metered** yang diblokir (402 + header `X-Error-Code: metered_blocked`): pencocokan kandidat, terbit invoice, kirim faktur, dan semua panggilan LLM (pre-check di `core/llm.py`; pipeline `ai_interview*` dikecualikan). Data tetap bisa diakses. Renewal gagal (bila `BILLING_RENEWAL_ENFORCEMENT=true`) membuat status langganan `menunggak` dan akses berhenti total (403 + `X-Error-Code: subscription_past_due`). Endpoint akun billing tetap terbuka supaya tenant bisa membayar.
- **Renewal yang menagih**: sebelumnya tutup siklus membuka jatah baru tanpa pernah menagih. Kini ada cron `POST /platform/internal/run-renewals`: invoice H-7, atau charge metode bayar tersimpan, retry H+1/H+3/H+7, dan batal otomatis setelah 30 hari menunggak. Flag default **mati**: hanya invoice + notifikasi, tanpa penguncian.
- **Kwitansi resmi PDF** (reportlab): satu kwitansi per pembayaran berhasil. Nomor `AEOS/KW/{tahun}/{urut}` berurutan lintas tenant, snapshot penjual/pembeli dibekukan, PDF immutable. Identitas penjual dari env `AEOS_SELLER_*`. PPN hanya bila `AEOS_SELLER_IS_PKP=true` (default non-PKP).
- **Langganan tahunan**: `POST /billing/subscribe` menerima `billing_period`. Diskon dari env `BILLING_ANNUAL_DISCOUNT_PERCENT`; **kosong = paket tahunan tidak ditawarkan**. Harga di-snapshot ke intent/langganan. Jatah saldo tetap reset bulanan.
- **Endpoint baru**: `GET /billing/status`, `/plans`, `/payment-config`, `/payment-methods` (+ POST/DELETE/`{id}/default`), `/profile` (GET/PUT), `/receipts`, `/receipts/{id}/pdf`, `PATCH /billing/subscription`, `POST /billing/subscription/retry-renewal`, router sandbox `/billing/sandbox/*` (404 di luar sandbox; juga memperbaiki URL checkout sandbox yang dulu buntu). Platform: `run-auto-reload`, `run-renewals`, `tenants/{id}/billing/unblock-metered`, `billing/webhook-events`. Billing-summary platform diperluas.
- **Fixed**: race di rekonsiliasi webhook. Dua webhook paralel kini tidak bisa mengaktifkan langganan atau mengkredit top-up dua kali (compare-and-set status). Webhook kini disimpan dan di-dedup (`payment_webhook_events`), dan event terlambat tidak menimpa status terminal.
- **Frontend `Billing.tsx`**: banner gagal bayar dari `/billing/status`, 4 tab (Paket dengan toggle bulanan/tahunan dari `/billing/plans`; Top Up & Auto-Reload dengan nominal Rp100.000 read-only; Metode Bayar & Profil penagihan; Riwayat & Kwitansi dengan unduh PDF), redirect global ke `/billing` saat 403 `subscription_past_due`, dan route simulasi sandbox `/sandbox/billing/...`. Tokenisasi kartu di browser via Xendit.js (`TODO verifikasi`).
- Env baru di `.env.example`. Asumsi API Xendit yang belum terverifikasi ditandai `TODO verifikasi Xendit` di `core/payment/xendit.py`. Semua test memakai adapter sandbox.

### Changed — Fase 29: Blacklist kini menjadi blocking check

- Entri blacklist yang `disetujui` kini berpengaruh ke alur rekrutmen. Kandidat cocok lewat `candidate_id` atau identitas yang sama dengan kandidat ter-blacklist: email (trim + lowercase), telepon (`+62`/`62`/`8…` → `0…`), atau NIK 16 digit. Entri `menunggu_review`/`ditolak` tidak dihitung. Tidak ada migrasi. Helper ada di `backend/app/modules/blacklist/matching.py`.
- **Job portal:** lamaran publik dari kandidat ter-blacklist **ditandai, bukan ditolak**. Respons, status code, pesan, token, proses intake CV, dan status lamaran sama persis dengan lamaran normal, supaya status blacklist tidak bocor ke pelamar. Recruiter melihat flag-nya, dan audit internal `blacklist.portal_apply_flagged` mencatat dasar kecocokannya.
- **Pipeline:** mengusulkan kandidat ter-blacklist ke job order (`POST /recruitment/placements`) atau memajukan/mengaktifkan ulang placement-nya (`PATCH /recruitment/placements/{id}`) mengembalikan 422: "Kandidat ini masuk daftar Blacklist (disetujui) dan tidak bisa diusulkan ke job order." Memindahkan ke `gagal`/`dibatalkan` tetap bisa.
- **Matching & talent pool:** kandidat ter-blacklist tidak lagi muncul di hasil match (`/recruitment/job-orders/{id}/match(es)`, `/ai/job-orders/{id}/match`). Kandidat ini dibuang sebelum embedding/LLM sehingga tidak menambah biaya. Mereka juga tidak muncul di daftar talent pool. Query `include_blacklisted=true` menampilkannya kembali; di talent pool, opsi ini hanya untuk recruiter/management/admin (role lain mendapat 403).
- Response internal mendapat flag boolean `is_blacklisted` (kandidat, hasil match, baris talent pool) dan `candidate_is_blacklisted` (placement) untuk badge "Blacklist". Alasan blacklist tetap hanya bisa dilihat di halaman Blacklist.
- Catatan terbuka (PRD §15 #8): fitur "lupakan kandidat" belum menghapus NIK, dan keputusan ini berkaitan dengan pencocokan identitas blacklist.

### Changed — Tabel tersisa: migrasi DataTable & tabel mentah sesuai spesifikasi

- Error impor CSV absensi (jumlah baris tak terbatas) dan "Invoice Terbaru" di Dashboard kini `DataTable`: halaman + header sticky untuk error impor; Dashboard membedakan gagal memuat invoice dari "Belum ada invoice." (dulu error query tampil sebagai kosong).
- Tabel mentah yang dipertahankan kini memakai token & state standar: `<caption>` untuk screen reader, `scope` header kolom/baris, `.th` + `.num` untuk angka, warna status `--success`/`--warning`/`--danger` (bukan palet Tailwind), area gulir yang bisa difokus di layar 390px, serta loading/error lewat `QueryState`. Berlaku untuk grid Saltab (Payroll), forecast arus kas (Finance), panel pemakaian per SKU & transaksi billing tenant (Platform), dialog tinjauan payroll, panel rekonsiliasi invoice, dan cek harga quotation (kini `<dl>`).
- Cek harga quotation untuk approver kini menampilkan loading/error, bukan diam-diam kosong. Grid Saltab menampilkan error query (dulu tidak dirender) dan tombol ubah/hapus/simpan diberi nama aksesibel.
- **Fixed (kontras)**: teks sekunder di panel ekspansi tenant (latar `--hover`) kini `--th-color`; `--text-muted` gagal AA di permukaan itu. Warna redup baris riwayat forecast kini benar-benar tampil (dulu dipasang di `<tr>` dan tertimpa warna `.td`).
- Pengecualian disengaja dari `DataTable` kini: grid Saltab, forecast arus kas, panel pemakaian & transaksi tenant, dialog tinjauan payroll, rekonsiliasi invoice, cek harga (`dl`).

### Added — Foto avatar pewawancara AI per tenant (Fase 67)

- Sebelumnya wajah avatar hanya dari env `AVATAR_REFERENCE_IMAGE`, satu foto
  untuk semua tenant. Sekarang admin tiap tenant bisa mengunggah fotonya
  sendiri di **AI Interview → Pengaturan**, di kartu "Foto avatar
  pewawancara" (pratinjau, ganti, hapus). Ada checkbox wajib bahwa pengunggah
  berhak memakai foto tersebut.
- Backend:
  - Kolom `avatar_image_key` dan `avatar_image_updated_at` di
    `ai_interview_settings` (migrasi `57b5ffb1923e`).
  - Endpoint `PUT·DELETE·GET /ai-interview/settings/avatar-image`, dengan
    role sama seperti pengaturan retensi.
  - Validasi: JPEG/PNG/WebP sesuai isi file, maks 5 MB, min 256×256 px,
    maks 40 MP (dicek dari header sebelum dekode).
  - Normalisasi ke JPEG ≤1024 px dengan orientasi diperbaiki dan EXIF/GPS
    dibuang. Objek lama dihapus saat foto diganti.
  - Audit `ai_interview.avatar_image_changed/removed`.
  - Pillow kini dependensi langsung (versi tetap 12.3.0).
- Agen mengambil foto tenant lewat
  `GET /ai-interview/session/{token}/voice/avatar-image` (X-Agent-Signature +
  consent sesi, timeout 5 dtk), lalu mengirimnya ke avatar-worker sebagai
  `reference_image_b64`.
- Worker menulis foto itu ke file sementara per room, lalu menghapusnya saat
  sesi selesai atau start gagal. Batas body aiohttp dinaikkan ke 8 MB.
- Fallback berjenjang: foto tenant → env `AVATAR_REFERENCE_IMAGE` → potret
  bawaan. Gagal mengambil atau men-decode foto tidak pernah menggagalkan
  interview.
- Cek "wajah tunggal" **tidak** dibuat: belum ada util di repo dan OpenCV
  sengaja tidak ditambahkan. UI hanya memberi panduan foto.
- **Belum teruji:** E2E dengan LiveKit dan renderer sungguhan, storage
  S3/MinIO (tes memakai storage lokal), dan kartu di browser.

### Added — PoC avatar video pewawancara AI self-hosted (Fase 67)

- `AVATAR_PROVIDER=none|self` (default `none` = voice-only, tidak berubah).
  Mode `self`: audio TTS dialihkan ke `avatar-worker/` lewat
  `DataStreamAudioOutput` LiveKit Agents 1.7.1 (tanpa upgrade). Worker join
  sebagai peserta avatar (`lk.publish_on_behalf`) dan mempublikasikan video +
  audio tersinkron lewat `AvatarRunner`.
- Renderer pluggable `AVATAR_RENDERER=static|flashhead`: foto + indikator
  bicara di CPU, atau SoulX-FlashHead di `flashhead-server/` (profile
  `avatar-gpu`).
- Lisensi FlashHead: varian lite memuat VAE LTX-Video 0.9 (RAIL-M, riset
  saja). Default `pro`; `lite` wajib `FLASHHEAD_ACK_NONCOMMERCIAL=1`.
- Fallback voice-only untuk worker mati, kapasitas penuh
  (`AVATAR_MAX_SESSIONS`), avatar telat join, dan worker mati di tengah sesi
  (sink audio ditukar ke track agen). Bila flashhead-server putus, renderer
  turun ke static tanpa kehilangan audio.
- Halaman panggilan menampilkan video avatar berlabel "bukan orang
  sungguhan". Consent `2026-10-23.1` menyebut avatar AI dan bahwa video
  kandidat tidak dipakai.
- Uji E2E kandidat sintetis (CPU, 4 skenario) dijalankan: `audio.ogg` tetap
  berisi suara kandidat dan AI. Uji ini memperbaiki tiga bug: sapaan ke room
  kosong, fallback lambat 9 dtk, dan waktu mulai bicara AI.
- **Belum teruji:** flashhead-server (tanpa GPU), lip-sync Bahasa Indonesia,
  latensi, dan sesi paralel nyata.

### Fixed — Batas durasi interview suara & unggah rekaman yang ditolak tidak dicoba ulang

- Sesi suara yang ditinggal dengan panggilan terbuka berjalan 2 jam (uji
  2026-10-29); rekamannya melebihi batas backend 60 MB (~60 menit) dan hilang.
  Agen kini menutup sesi sendiri setelah `AI_INTERVIEW_MAX_MINUTES` (default
  45, di bawah batas rekaman): mengucapkan kalimat penutup baku lewat TTS
  (tanpa LLM), lalu jalur yang sama dengan kandidat menutup panggilan --
  rekaman diunggah, transkrip parsial dinilai, room dihapus sehingga halaman
  kandidat pindah ke "selesai".
- Unggah rekaman yang ditolak permanen (4xx selain 408/429, mis. 413/422)
  tidak lagi dicoba ulang tiga kali; 5xx/jaringan tetap dicoba ulang.
  Salinan lokal tetap dihapus di semua jalur.
- Diverifikasi: kandidat sintetis menjawab pertanyaan 1 lalu diam, batas 2
  menit → penutup terucap (ada di transkrip), room dihapus, rekaman 1,27 MB
  tersimpan, dinilai. Server uji: 413/422 → 1 percobaan, 503 → 3 percobaan.
- Catatan: ucapan kandidat yang sedang berlangsung saat batas tercapai tidak
  ikut tercatat (penutup tidak bisa disela).

### Fixed — Kalibrasi halusinasi STT dengan mikrofon sungguhan: gerbang energi

- Uji mikrofon sungguhan 2026-10-29 (Chrome, satu ruangan): derau non-ucapan
  yang memicu VAD (ketukan, napas, batuk, kursi) tetap menghasilkan teks
  karangan yang LOLOS filter `no_speech_prob` ("Tunggu" 0.589, "Selamat
  tinggal" 0.353 -- di dalam rentang ucapan), dan agen menutup interview tiga
  pertanyaan dengan "jawaban" itu. Pembeda yang bersih: RMS audio. Derau
  0.0036-0.015, ucapan sungguhan (termasuk "Ya." pelan, berkat AGC browser)
  0.047-0.052.
- Agen tidak lagi mengirim potongan VAD ber-RMS < 0.02 ke Whisper
  (`STT_MIN_RMS`, 0 = mati); filter `no_speech_prob`/`compression_ratio` tetap
  sebagai lapis kedua. Terverifikasi: 5/5 potongan derau di bawah ambang
  dilewati, ucapan sungguhan tetap tertranskripsi.
- `STT_LOG_STATS=1`: satu baris statistik per potongan VAD di log agen (durasi,
  RMS, `no_speech_prob`, `compression_ratio`, `avg_logprob`, panjang teks,
  apakah frasa halusinasi yang dikenal) -- **tanpa teks** -- untuk kalibrasi di
  ruangan/perangkat lain.
- **Belum tertangani:** bunyi non-kata yang lebih keras (dengung/"mmm", RMS
  ~0.035) masih lolos sebagai "Uuhhh..."/"MMMMMMMM"; data kalibrasi masih
  sedikit (satu ruangan, satu pembicara). Akurasi Whisper `small` pada suara
  sungguhan rendah (mis. "Kajinya ketiga."), terpisah dari halusinasi.
- Temuan samping, belum diperbaiki: interview suara tidak punya batas durasi
  (sesi yang ditinggal 2 jam -> rekaman > 60 MB ditolak 413), dan agen tetap
  mencoba ulang unggahan yang ditolak 4xx.

### Fixed — Rekaman hilang saat kandidat menutup panggilan sendiri

- Kandidat yang menekan "Akhiri Panggilan" di tengah interview: transkrip
  parsial dikirim agen saat shutdown, dan backend menilainya SINKRON (dua run
  LLM + versi baca) di dalam `voice/complete`. Jendela shutdown proses
  LiveKit hanya 10 dtk → proses agen dibunuh sebelum rekaman terunggah (uji
  browser 2026-10-29). Jalur normal (AI menutup interview) tidak terdampak
  karena transkrip terkirim sebelum shutdown.
- Agen kini mengunggah rekaman DULU, baru transkrip; `voice/complete`
  langsung membalas dan penilaian berjalan di background task
  (`service.score_voice_session`, pola sama dengan transkripsi mode rekaman);
  jendela shutdown dinaikkan ke 450 dtk (`AGENT_SHUTDOWN_TIMEOUT`) -- harus
  melebihi kasus terburuk unggah, karena proses yang dibunuh di tengah
  percobaan meninggalkan rekaman suara kandidat di disk worker.
- Diverifikasi: kandidat sintetis menutup panggilan saat agen mengajukan
  pertanyaan 2 → rekaman tersimpan, transkrip parsial dinilai, tanpa proses
  dibunuh; jalur normal tetap lengkap.

### Added — Suara latar di interview suara: cek ruangan, "Bukan suara saya", penanda reviewer

Uji browser 2026-10-29: semenit siaran/orang lain berbicara di dekat
mikrofon kandidat ditranskripsi sebagai jawaban dan dinilai. Ini bukan
halusinasi (Whisper yakin itu ucapan), jadi ditangani di sisi produk:

- **Cek ruangan pra-panggilan.** "Mulai Panggilan" kini mengukur suara 5 dtk
  sementara kandidat diam (Web Audio, tanpa rekaman). Ada suara mirip bicara
  → peringatan + "Cek Ulang" / "Tetap Mulai". Hasilnya dikirim bersama
  `voice/start`. Ambang belum dikalibrasi dengan banyak ruangan sungguhan.
- **"Yang kami dengar" + tombol "Bukan suara saya".** Halaman panggilan
  menampilkan transkrip giliran kandidat (stream `lk.transcription` yang sudah
  ada). Tombol memberi tahu agen lewat RPC: giliran itu tidak dihitung
  sebagai jawaban, alur mundur ke pertanyaan yang dijawabnya (penanda
  "(diulang)" bila agen sudah pindah pertanyaan), dan kandidat diminta
  menjawab ulang. Di transkrip barisnya berlabel `Kandidat (bukan suara
  kandidat):` — diabaikan penilaian AI dan tidak bisa jadi kutipan bukti.
  Jawaban terakhir bisa ditandai di layar "terima kasih" (≤ 15 menit; skor
  sudah dihitung, jadi hanya sebagai catatan reviewer).
- **Penanda reviewer.** Kolom baru `ai_interview_responses.audio_flags_json`
  (migrasi `46ebfc27d235`) menyimpan hasil cek ruangan & penandaan kandidat;
  halaman review menampilkan "Kemungkinan ada suara latar — dengarkan
  rekaman sebelum menerima skor". Ikut dihapus saat retensi/penarikan
  persetujuan; teksnya tidak masuk audit log.
- Diverifikasi di Chrome dengan ruangan sungguhan: cek ruangan menandai
  ruangan bising, tombol menandai giliran saat agen sudah di pertanyaan 2,
  agen mengulang pertanyaan 1 lalu melanjutkan, dan panel reviewer tampil.

### Fixed — Halusinasi Whisper menjadi jawaban kandidat

- **Hening/derau → "Terima kasih (kerana menonton)."** faster-whisper-small
  mengisi segmen tanpa ucapan (hening, derau, dengung, napas, klik) dengan teks
  subtitle YouTube; reproduksi 100% di 6 jenis non-ucapan. Interview suara
  menerimanya sebagai jawaban (template satu pertanyaan langsung ditutup), dan
  mode rekaman menyimpannya sebagai jawaban siap dinilai. Segmen dengan
  `no_speech_prob >= 0.6` kini dibuang (kalibrasi: ucapan 0.01-0.47, termasuk
  "Terima kasih." sungguhan; non-ucapan 0.78-0.92). Aturan bawaan Whisper
  tidak menangkapnya karena `avg_logprob`-nya normal. Mode rekaman: rekaman
  hening kini masuk jalur `silent` (kandidat diminta rekam ulang).
- **Decoding berulang** ("saya akan melakukannya" ×26, `compression_ratio`
  14.18) ikut dibuang: batas `compression_ratio > 2.4` bawaan Whisper (ucapan
  sungguhan maks 1.73).
- Agen kini memakai `whisper_stt.WhisperSTT` (bukan plugin openai LiveKit):
  plugin meminta `response_format=json` untuk model selain `whisper-1`, jadi
  sinyal per segmen tidak pernah sampai, dan batas baca 30 dtk-nya membuat
  `STT_TIMEOUT_SEC` tidak berlaku.
- Env baru `STT_NO_SPEECH_THRESHOLD` (agen & backend; kosong = 0.6).
  Kalibrasi ulang bila `STT_MODEL` diganti (mis. large-v3 di server GPU).
- **Belum tertangani:** suara latar sungguhan (TV/orang lain di dekat
  mikrofon) tetap terbaca sebagai ucapan -- bukan halusinasi, butuh keputusan
  produk terpisah.

### Fixed — Cek gap PoC avatar video (Fase 67)

- **Video avatar hitam.** Track video avatar biasanya sudah diterima selagi
  kandidat masih memberi izin mikrofon, sebelum `<video>` dirender; effect
  attach tidak jalan ulang, jadi kotak avatar hitam sepanjang panggilan.
- **Avatar yatim.** Agen yang menyerah menunggu worker (timeout) jatuh ke
  voice-only tanpa melepas slot, sementara worker tetap join sebagai wajah
  bisu yang ditampilkan ke kandidat. Kini agen selalu mengirim DELETE, dan
  worker menserialkan start/DELETE per room. Dua start bersamaan untuk room
  yang sama juga tidak lagi menghasilkan dua avatar.
- **Slot tertahan.** Worker menunggu sampai 1 jam bila agen sudah pergi
  sebelum avatar tersambung; agen menunggu kandidat tanpa batas di mode avatar
  (kini `AVATAR_CANDIDATE_TIMEOUT`, default 120 dtk).
- **`<audio>` kosong menumpuk** di halaman tiap avatar keluar. livekit-client
  men-detach elemen sebelum event `TrackUnsubscribed` tapi tidak mencabutnya
  dari DOM; perbaikan pertama (`track.detach()` di handler) tidak berefek dan
  baru ketahuan saat uji di browser -- kini elemen dilacak per track.
- **Halaman kandidat macet "Panggilan berlangsung"** setelah AI menutup
  interview (juga mode voice-only, sejak Fase 2): room tidak pernah dihapus,
  jadi browser tidak pernah menerima `Disconnected`. Agen kini menghapus room
  saat interview selesai (pola `EndCallTool` LiveKit).
- Uji di Chrome 2026-10-29 (renderer static): video avatar tampil & berjalan,
  fallback saat worker dimatikan di tengah sesi, dan halaman pindah ke
  "jawaban sudah diterima" setelah interview selesai.
- **CI** kini menjalankan tes `agent/`, `avatar-worker/`, gerbang lisensi
  FlashHead, dan build image agent & avatar-worker (image flashhead-server
  tetap di luar CI).
- Keputusan sadar: persetujuan versi lama tetap sah (tidak diminta setuju
  ulang untuk teks avatar `2026-10-23.1`); dicatat di `_require_consent`.
- Skill agen tingkat proyek (`.agents/skills`) kini disertai teks lisensi MIT
  sumbernya (repo publik).
- Digest kepatuhan memakai satu tanggal acuan untuk semua bagian (dulu bagian
  kontrak berakhir selalu memakai tanggal sistem).

### Fixed — Cek semua gap siklus audit 2026-10-08

Sapuan seluruh 21 commit siklus dengan lensa: isolasi tenant & RBAC, uang/akuntansi, aksi tak terbatalkan, migrasi, aksesibilitas UI, dan CI.
- **Rekonsiliasi: periode tutup buku.** Aksi saran ("Tandai lunas", "Bayar bill", "Catat transaksi") memposting jurnal bertanggal MUTASI; bila periodenya sudah ditutup, `post_auto_event` diam-diam melewati jurnal sehingga invoice/bill menjadi lunas atau transaksi tercipta TANPA jurnal (piutang di buku besar tetap ada). Kini ditolak (422) sebelum ada perubahan.
- **Rekonsiliasi: lepas cocok.** Pencocokan yang keliru dulu tidak bisa dibatalkan (hanya dengan membalik jurnal yang sebenarnya benar). Baru: `POST /accounting/cashbank/statement/{id}/unmatch` + tombol "Lepas" berkonfirmasi; jurnal tidak diubah, transaksi kas-bank kembali belum terekonsiliasi, tercatat di audit.
- **A11y (axe-core WCAG 2.2 AA, 21 halaman + 8 tab Detail Karyawan + panel interaktif baru)**: tombol pengaturan di Talent Pool di bawah ukuran target 24 px; pesan "Belum ada kontak darurat" berada langsung di dalam `<ul>` (sejak 2026-09-14, lolos sapuan lama karena datanya tidak kosong). Sisanya 0 pelanggaran.
- **Test isolasi tenant** (`test_cycle_cross_tenant.py`) untuk semua endpoint baru siklus: tenant B tidak bisa membaca maupun MEMAKAI ID milik tenant A lewat URL/payload (rekonsiliasi invoice, draf pengingat, tinjauan payroll, cek margin, saran/aksi rekonsiliasi bank, nav-query), dengan kontrol positif.
- Diverifikasi tanpa perubahan: role router akuntansi = finance (aksi rekonsiliasi tidak melewati RBAC finance); tiga migrasi tulisan tangan unik & bersih; CI hijau sejak `1928289` termasuk build Docker dari lock.

### Fixed — Rekonsiliasi bank vs jurnal yang dibalik (cek gap #6)

- Jurnal kas/bank yang sudah DIBALIK (efek bersih nol) dan jurnal pembaliknya (`journal_reversed`) masih ditawarkan sebagai pasangan mutasi rekening koran; mutasi sungguhan bisa "tercocok" ke pembukuan yang sudah dibatalkan. Kini keduanya dikeluarkan dari kandidat dan konfirmasi manual ke jurnal seperti itu ditolak (422).
- Membalik jurnal yang SUDAH tercocok (langsung, atau lewat transaksi kas-bank pemilik jurnal) kini mengembalikan baris rekening koran ke "belum cocok" dengan alasan "Jurnal pasangannya dibalik -- cocokkan ulang". Transaksi kas-bank yang jurnalnya dibalik tidak lagi menjadi kandidat (celah lama sejenis).
- **Cek gap lanjutan**: membalik JURNAL PEMBALIK (membatalkan pembalikan yang keliru, diizinkan UI & backend) kini menghidupkan lagi jurnal aslinya sebagai kandidat (satu tingkat). Transaksi kas-bank yang dilepas karena jurnalnya dibalik tidak lagi tetap berstatus "terekonsiliasi". Alasan "tidak cocok" tidak lagi menghitung transaksi yang jurnalnya dibalik. Audit `accounting.journal_reversed` mencatat baris rekening koran yang dilepas.

### Added — Digest kepatuhan kontrak & BPJS mingguan (peluang AI #4 audit 2026-10-08)

- Digest deterministik per tenant (`hrd/compliance_digest.py`, `GET /employees/compliance-digest`): kontrak karyawan aktif yang berakhir ≤ 30 hari (≤ 7 hari: "segera putuskan"), kontrak yang SUDAH lewat padahal karyawan masih aktif dan tidak diperpanjang, dan karyawan aktif tanpa nomor BPJS Kesehatan/Ketenagakerjaan -- tiap butir dengan aksi yang disarankan.
- Dikirim sebagai notifikasi in-app (dan email bila aktif) ke admin & HR, sekali per tenant per minggu ISO; penanda idempotensi = notifikasi itu sendiri (`entity_type = compliance_digest:<tahun>-W<minggu>`), tanpa tabel baru.
- Tanpa scheduler in-process (mengikuti keputusan Fase 28): `POST /platform/internal/run-weekly-digest` untuk cron OS, plus safety-net saat admin/HR memuat badge notifikasi -- digest minggu berjalan tetap terbuat walau cron tidak dipasang. Tenant ditangguhkan dilewati. Cara memasang cron (termasuk login per eksekusi karena JWT kedaluwarsa) di `docs/DEPLOYMENT.md` §5c, sekaligus mendokumentasikan `run-cycle-charge` yang sebelumnya belum tertulis.
- Halaman Karyawan: kartu "Kepatuhan minggu ini" menggantikan callout "Reminder Kontrak ≤30 hari" (subset-nya); notifikasi digest di Kotak Masuk menautkan ke kartu itu.
- Batasan: dua admin/HR yang membuka aplikasi pada detik yang sama di awal minggu bisa memicu digest ganda (tanpa kunci antar-worker); dipersempit dengan cek per penerima sebelum mengirim. Batas minggu memakai tanggal server (UTC di container).
- **Fixed (cek gap)**: karyawan dengan beberapa kontrak lewat yang tidak saling ditautkan ditampilkan dengan kontrak TERLAMA; kini yang terakhir berakhir.
- **Fixed (cek gap, #5)**: saat AI belum aktif, palet ⌘K menampilkan "belum bisa diterjemahkan" (menyesatkan); `nav-query` kini mengembalikan `reason` (`ai_off` / `not_understood` / `ai_error`) dan palet menampilkan pesan yang sesuai.

### Added — Kalimat bebas di ⌘K → daftar terfilter (peluang AI #5 audit 2026-10-08)

- Palet ⌘K punya item "Tampilkan daftar: …" untuk kalimat ≥ 2 kata (mis. "karyawan PT Maju kontrak habis bulan depan"). LLM hanya dipanggil saat item dipilih, bukan per ketikan.
- `POST /ai/nav-query` (staf tenant; akun karyawan 403): LLM hanya memetakan kalimat ke skema tetap -- halaman (karyawan / invoice / job order) + filter dari daftar putih. Backend memvalidasi semuanya: status di luar daftar dibuang, nama klien dicocokkan ke ID secara deterministik (persis, lalu sebagian; ambigu → tidak dipilih), tanggal akhir kontrak dikonversi ke hari (1-365), `overdue` hanya untuk invoice. Yang dibuang dilaporkan (`ignored`). Tidak mengubah data apa pun; halaman tujuan menegakkan RBAC-nya sendiri.
- Halaman Karyawan (`status`, `client`, `contract_days`, `q`), Finance (`status`, `client`, `overdue`), dan Job Order (`status`, `client`) kini membaca filter dari URL. Filter yang tidak punya kontrol terlihat ditampilkan di baris "Filter aktif" dengan tombol "Hapus filter" -- daftar tidak pernah tersaring diam-diam. Toast menyebut filter yang diterapkan dan yang diabaikan.
- Cek "lewat jatuh tempo" memakai tanggal lokal, bukan UTC.

### Added — Isi otomatis dari foto KTP/NPWP di onboarding (peluang AI #9 audit 2026-10-08)

- Unggahan dokumen onboarding self-service menerima `extract`. Bila kandidat MENCENTANG izin (default mati; foto KTP = data pribadi, UU PDP) dan dokumennya foto PNG/JPEG KTP/NPWP, foto dibaca model vision (`onboarding.extract_ktp|npwp`) menjadi draf: NIK, alamat KTP (provinsi, kota, kecamatan, detail), nomor NPWP, dan nama di dokumen. PDF dan jenis lain tidak dikirim ke AI.
- Validasi deterministik atas hasil baca: NIK harus 16 digit dan tanggal lahir di NIK (digit 7-12, tanggal +40 untuk perempuan) dicek silang dengan tanggal lahir yang terbaca; NPWP harus 15/16 digit; nama di dokumen dibandingkan dengan nama kandidat. Nomor yang tidak lolos tidak diisikan dan muncul sebagai peringatan.
- Hasil baca TIDAK disimpan server: tampil di halaman sebagai "Hasil baca … (AI) -- periksa" dengan tombol "Isi ke form"; yang tersimpan tetap isian form yang kandidat submit. Gagal baca tidak menggagalkan unggahan. Opsi hanya tampil bila AI aktif (`ai_extraction_available`).

### Fixed — Link publik ber-token gagal dibuka di browser yang menyimpan JWT lain

- Link onboarding, portal klien, dan approval payroll klien dijawab 404 "tidak valid" bila browser menyimpan JWT tenant lain atau token basi: middleware menyetel konteks tenant dari klaim `tid` JWT, dan lookup token tersaring ke tenant itu (filter ORM; di PostgreSQL juga RLS). Kini lookup token publik berjalan tanpa konteks tenant (`tenant_context(None)`), lalu sisa request berjalan di tenant pemilik token. Ditemukan saat verifikasi #9 di browser; 3 test regresi (gagal tanpa perbaikan).

### Fixed/Added — Rekonsiliasi bank ke jurnal kas/bank + saran aksi (peluang AI #6 audit 2026-10-08)

- **Fixed**: rekonsiliasi bank hanya mencari pasangan di transaksi kas-bank, padahal pelunasan invoice (`invoice_paid`), pembayaran bill, eksekusi payment request, dan aset memposting jurnal kas/bank tanpa transaksi kas-bank. Baris mutasi untuk pembayaran klien selalu "belum cocok", dan "membereskannya" dengan membuat transaksi bank Dr Bank / Cr Piutang mengkredit piutang dua kali. Kini kandidat mencakup jurnal terposting yang menyentuh akun kas/bank (±14 hari, skor sama), kecuali jurnal milik transaksi kas-bank dan jurnal yang sudah tercocok. Kolom baru `suggested_journal_id` / `matched_journal_id` (migrasi `46effe939a61`); `POST .../match` menerima `journal_entry_id`.
- Baris tanpa pasangan punya "Saran…" (`GET /accounting/cashbank/statement/{id}/suggestions`): invoice terkirim bernominal sama → tandai lunas (tanggal bayar = tanggal mutasi), bill belum dibayar bernominal sama → bayar bill, selain itu akun lawan dari baris serupa yang sudah tercocok atau kata kunci keterangan (biaya admin → 5-9000, bunga masuk → 4-9000, bunga keluar → 6-1000). `POST .../apply` menjalankan aksi yang dipilih lewat alur bisnis yang sudah ada lalu langsung mencocokkan baris ke jurnal hasilnya. Tidak ada yang diposting tanpa klik + konfirmasi user; deterministik, tanpa AI.
- Alasan pada baris yang tercocok kini menyebut pasangannya (dulu tetap "Tidak ada mutasi sistem…").
- Logika "tandai lunas" invoice dikeluarkan dari `update_invoice` (`_mark_paid`) tanpa mengubah perilakunya.

### Added — Perubahan besar KPI di Dashboard (peluang AI #10 audit 2026-10-08)

- `GET /overview/anomalies` membandingkan dua bulan PENUH terakhir untuk kas masuk (invoice lunas, per bulan bayar), nilai invoice diterbitkan (per bulan terbit, tanpa draft/batal), dan bruto payroll difinalisasi (per bulan finalisasi, diatribusikan ke klien lewat run proyek atau placement). Bila berubah ≥20% (dan basis bulan sebelumnya ≥ Rp1 juta), kembalikan satu kalimat plus maksimal 3 klien penyumbang selisih terbesar.
- Dikelompokkan menurut bulan kejadian, bukan bulan periode: saat diuji di browser, pengelompokan per periode menampilkan "penagihan Sep turun 100%" palsu karena invoice periode September memang baru terbit di Oktober.
- Kartu "Perubahan besar bulan lalu" di Dashboard (hanya tampil bila ada perubahan di atas ambang), dengan tautan ke klien dan halaman sumber. Deterministik tanpa AI: dimuat setiap dashboard dibuka.

### Added — Cek margin quotation (peluang AI #7 audit 2026-10-08)

- Field template quotation kini boleh punya `role`: `base_salary`, `allowance`, `management_fee_pct`, `management_fee_amount`, `price_per_head`, `headcount` (diset lewat API template, sama seperti pembuatan template; field tanpa role tidak berubah). Role tak dikenal ditolak 422.
- `POST /quotations/pricing-check` (isian yang sedang diketik) dan `GET /quotations/{id}/pricing-check` (quotation tersimpan): biaya per orang = gaji + tunjangan + iuran BPJS perusahaan dari engine BPJS (tarif ber-versi Rates, sama dengan payroll), lalu harga, margin, dan total per bulan. Peringatan: rugi (harga < biaya), margin < 5%, harga per orang tidak sama dengan biaya + fee, nilai tidak terbaca (tidak dianggap 0), dan fee turun ≥25% dibanding quotation sebelumnya ke lead yang sama.
- Halaman Quotations: panel "Cek margin" di form (dihitung ulang saat mengetik, debounce 400 ms) dan di detail quotation untuk approver. Hanya peringatan -- tidak memblokir simpan atau approval; tidak tampil untuk template tanpa role harga.
- Asumsi yang ditampilkan di UI: fee % dihitung dari total biaya tenaga kerja; PPN/PPh 23 tidak masuk margin; JKK memakai kelas risiko default Rates. Deterministik, tanpa AI.

### Added — Alasan skor match kandidat (peluang AI #8 audit 2026-10-08)

- Hasil `POST /recruitment/job-orders/{id}/match` dan `GET .../matches` kini membawa `reasons`: rincian skor deterministik yang jumlahnya selalu sama dengan `match_score` -- skor dasar (skill cocok, atau kemiripan profil bila embedding AI aktif), domisili cocok +8, siap segera +5 / dalam beberapa minggu +2, ekspektasi gaji dalam rentang +7 (di luar rentang ditampilkan dengan 0 poin), dan baris "Dibatasi maksimum 100" bila mentahnya lewat 100. Bonus aturan dan penjelasannya kini satu sumber (`_rule_reasons`), jadi tidak bisa berbeda.
- `explain_source` (`ai` | `rules`): kalimat dari LLM rerank dulu tampil sama persis dengan penjelasan aturan; kini diberi label "Alasan AI".
- Panel "Cari Kandidat" di Job Orders menampilkan rincian sebagai chip berpoin plus persyaratan yang kurang; tooltip skor di Talent Pool memuat rincian yang sama (`components/MatchReasons.tsx`, 3 unit test).
- Tidak ditampilkan di Kanban Job Order: tiap tampilan akan menjalankan embedding untuk sampai 500 kandidat (biaya AI per buka halaman) karena hasil match belum disimpan.

### Security — Token dicabut saat password berubah

- Dulu JWT tetap berlaku sampai 480 menit setelah password diganti/di-reset, jadi pemegang token curian tetap masuk (temuan sejak Fase 57). Kini `users.token_version` (migrasi `c3d4e5f6a7b8`) dibawa token sebagai klaim `tv`; versi naik saat ganti password sendiri, reset via email, dan password diset admin -- semua token lama langsung ditolak (401), termasuk handshake WebSocket chat yang tidak lewat `get_current_user`.
- `POST /auth/change-password` kini 200 dengan token baru (dulu 204): perangkat yang dipakai tetap login, perangkat lain keluar. Portal Saya menyimpan token baru itu.
- Token terbit sebelum rilis ini (tanpa `tv`) dianggap versi 0, jadi rilis tidak memaksa siapa pun logout. Klaim `tv` yang bukan bilangan bulat ditolak. Re-hash password otomatis saat login tidak mencabut sesi.
- Batasan: koneksi WebSocket yang SUDAH terbuka tidak diputus saat revokasi (cek hanya saat handshake); JWT masih di `localStorage`.

### Changed — Dependensi agent AI Interview dipin

- `agent/requirements.lock` (universal, Python 3.12) kini dipakai `agent/Dockerfile`. Isinya persis versi di image agent yang sudah berjalan (livekit-agents 1.7.1, onnxruntime 1.30.0, numpy 2.5.3, ...), jadi build berikutnya tidak menarik rilis baru diam-diam. Cara regenerasi di `agent/README.md`.

### Fixed — Generate invoice saat satu periode punya beberapa run payroll

- **Error 500**: generate invoice tanpa `run_id` mencari run hanya berdasarkan tahun+bulan (`scalar_one_or_none`), sehingga periode dengan run internal + run proyek (klien mana pun) gagal dengan `MultipleResultsFound`. Kini `select_billing_run`: run umum dulu, lalu run proyek milik klien itu; run proyek klien lain tidak pernah dipakai; run final didahulukan.
- `run_id` eksplisit kini divalidasi: tidak ditemukan → 404, run proyek milik klien lain → 422. Run internal dengan `run_id` eksplisit dulu ditagih dari line-item Saltab SEMUA karyawan di run (lintas klien); kini dari bruto slip karyawan klien itu saja, sama seperti tanpa `run_id`.
- Kolom baru `invoices.payroll_run_id` (migrasi `b2c3d4e5f6a7`) menyimpan run sumber tagihan; rekonsiliasi invoice ↔ absensi memakainya alih-alih menebak. Invoice lama tetap NULL dan dipilih ulang seperti sebelumnya.

### Added — Rekonsiliasi invoice ↔ absensi (peluang AI #3 audit 2026-10-08)

- `GET /finance/invoices/{id}/reconciliation` mencocokkan yang DITAGIH (slip payroll karyawan klien pada periode invoice) dengan absensi yang DISETUJUI klien. Temuan deterministik: ditagih tanpa rekap absensi, absensi belum disetujui, 0 hari hadir, jam lembur slip ≠ absensi, absensi disetujui tetapi tidak ditagih, dan payroll di invoice ≠ total slip saat ini. Ringkasan AI 2-3 kalimat (`finance.invoice_attendance_reconciliation`) hanya bila AI aktif, diberi label, tidak mengubah apa pun; tanpa scheduler.
- Tabel invoice Finance punya kolom "Cek absensi" yang membuka panel rekonsiliasi tepat di bawah barisnya.
- **Fixed**: baris ekspansi `DataTable` (form faktur, panel rekonsiliasi, detail quotation/agreement) terpotong di kiri saat tabel lebar digulir ke kanan -- kini selebar area yang terlihat (sticky).

### Changed — Dependensi runtime dipin & migrasi tabel tersisa

- `backend/requirements.lock` (runtime, dipakai Dockerfile) dan `backend/requirements-dev.lock` (CI) dihasilkan `uv pip compile --universal` (Python 3.12; penanda platform sehingga juga bisa dipasang di Windows -- `uvloop` dilewati di sana), sesuai versi yang sudah hijau di CI (SQLAlchemy 2.1.4, pydantic 2.14, FastAPI 0.143). Paket aplikasi dipasang `--no-deps` di atas lock. Cara regenerasi di `AGENTS.md`.
- Semua tabel buatan tangan yang tersisa kini `DataTable` (Payroll, Rates, Tenant, Employees, Client/Employee detail, Absensi, Akuntansi AI, Users, Audit, Billing, Referral, Suppression, Payment Request, Job Order, Pipeline, Quotation, Agreement, Talent Pool, kedua portal klien). Pengecualian disengaja: grid Saltab, error impor absensi, ringkasan Dashboard/forecast, panel lisensi tenant, dialog tinjauan.
- Quotation & Agreement: detail dan form email/kirim tampil di bawah baris yang diklik (dulu di bawah seluruh tabel).
- Talent Pool: saat matching ke job order, urutan default kini skor match tertinggi.
- "Tangguhkan" tenant, nonaktifkan user, dan "Eksekusi Pembayaran" kini lewat `ConfirmDialog` (tenant & payment request wajib ketik slug/nomor).
- **Fixed**: Dashboard "invoice terbaru" menampilkan invoice TERLAMA (`.reverse()`).
- `DataTable` kembali ke halaman 1 saat jumlah baris berubah (filter).
- Tooltip `title` pada sel terpotong: nama klien di Job Order (sempat hilang saat migrasi) dan Detail di Audit.
- **Fixed (a11y)**: drawer navigasi mobile -- konten utama kini `inert` selama drawer terbuka (dulu bisa di-Tab di balik overlay) dan tombol menu menjadi toggle buka/tutup. Dialog draf pengingat kini mengembalikan fokus ke tombolnya (tombol disabled saat draf disusun, jadi `<dialog>` kehilangan target fokus).
- Keputusan: akun 2-1400 tetap liabilitas kliring (direklasifikasi akuntan), tanpa perubahan kode.

### Changed — Migrasi tabel Akuntansi ke DataTable

- 8 tabel Akuntansi (Bagan Akun, Periode, Neraca Saldo, Daftar Jurnal, Utang Jatuh Tempo, Aset Tetap, Pembelian, Kas & Bank) kini memakai `DataTable`: sort, header sticky, angka rata kanan, tanggal terformat, state loading/error/kosong, kartu di HP.
- **Neraca Saldo** kini punya baris total debit/kredit dan indikator "Seimbang" / "Tidak seimbang: selisih Rp…". Utang jatuh tempo, aset tetap (harga, akumulasi, nilai buku), dan pembelian (jumlah, PPN) juga diberi total.
- Daftar jurnal: kolom Jumlah, baris akun ditampilkan per baris (dulu satu string panjang), paginasi 50.
- **Fixed**: "Balik Jurnal" memakai `window.prompt()` -- menekan Batal tetap membalik jurnal yang sudah diposting. Kini dialog dengan kolom alasan; Batal benar-benar membatalkan.
- **Fixed**: "Lepas Aset" (tidak bisa dibatalkan) memakai `window.prompt()`; input seperti "Rp 1.500.000" diam-diam menjadi hasil pelepasan 0. Kini dialog konfirmasi dengan kolom nominal.
- **Fixed (cek gap)**: parser nominal versi pertama dialog itu membuang semua non-digit, sehingga "1.500.000,50" terbaca Rp150.000.050 dan "1,500,000.00" Rp150.000.000 (100× lipat). Kini `parseRupiahInput` (`api/client.ts`) membaca format Indonesia, Inggris, dan angka polos; format ambigu/tidak terbaca menonaktifkan tombol konfirmasi dengan pesan error (`ConfirmDialog` input `validate`). 15 unit test baru.
- "Buka Ulang" periode tutup buku kini lewat dialog konfirmasi.
- `ConfirmDialog` mendukung kolom teks opsional (`input`), nilainya diteruskan ke `onConfirm`.

### Fixed — CI hijau kembali (mypy & versi dependensi)

- CI merah sejak sebelum Fase 67 karena 7 error mypy yang hanya muncul di CI: CI memasang dependensi terbaru (SQLAlchemy 2.1.4, pydantic 2.14, mypy 2.4.0) sementara venv lokal masih SQLAlchemy 2.0 -- type hints SQLAlchemy 2.1 lebih ketat. Akibatnya langkah pytest di CI tidak pernah jalan.
- Diperbaiki di kode (bukan dibungkam): penjaga `None` untuk `source_ref_id` jurnal balik, `paid_at` di tren revenue Dashboard, dan `end_date` kontrak di daftar kontrak berakhir; variabel loop Dashboard tidak lagi dipakai ulang untuk tipe berbeda.
- `ruff==0.16.10` dan `mypy==2.4.0` kini dipin persis di dependensi dev supaya rilis baru tidak memerahkan CI tanpa perubahan kode.

### Added — Fase 73: Audit 2026-10-08 Phase 6 (AI di dalam alur kerja)

Prinsip: angka & temuan dihitung deterministik dari data; AI hanya merangkum/menyusun teks, diberi label, opsional (fitur tetap jalan tanpa `AI_BASE_URL`), dan tidak pernah mengubah data atau mengirim apa pun.
- **Tinjauan sebelum finalisasi payroll**: `GET /payroll/runs/{id}/review` membandingkan run dengan run FINAL sebelumnya (jenis & klien sama) -- total bruto/net/PPh21/jumlah slip beserta selisih, plus temuan per karyawan: net pay negatif, bruto nol, net berubah ≥20%, PPh21 naik ≥50%, karyawan baru, karyawan yang hilang. Dialog Finalisasi kini menampilkan tinjauan ini di atas kolom ketik-periode; ringkasan AI 2-3 kalimat (`payroll.pre_finalize_review`) muncul bila AI aktif, diberi label "Ringkasan AI".
- **Asisten penagihan**: daftar Aging di Finance diurutkan dari yang paling lama terlambat dan tiap baris punya "Draf pengingat" -- `POST /finance/invoices/{id}/reminder-draft` menyusun email pengingat (template; AI bila aktif, `finance.payment_reminder`). Draf AI ditolak & kembali ke template bila tidak memuat nomor invoice dan nominal persis dari sistem. Dialog menyediakan sunting, Salin, dan "Buka di email" -- aplikasi tidak mengirim apa pun.
- **Fixed**: prediksi pembayaran klien (Akuntansi AI) masih menghitung invoice draft sebagai outstanding; kini memakai definisi piutang tunggal `RECEIVABLE_STATUSES`.
- `ConfirmDialog` mendukung konten `details`.

### Fixed — Fase 72: Audit 2026-10-08 Phase 5 (uang Decimal di jurnal, data layer, unit test frontend)

Detail temuan di `docs/design/FULL_AUDIT-2026-10-08.md`.
- **Jurnal finalisasi payroll hilang diam-diam**: baris jurnal dihitung float & dibulatkan per baris, sedangkan sisi kredit hanya net + PPh21 + BPJS karyawan. Potongan lain (admin bank non-Mandiri, gaji ditahan, potongan manual) membuat debit ≠ kredit sehingga `post_auto_event` menolak jurnal -- run tetap final tanpa jurnal di buku besar (terbukti lewat test: debit 5.123.457 vs kredit 5.116.957, selisih = admin bank 6.500). Kini dihitung Decimal (pembulatan setengah-ke-atas) dan selisih potongan masuk akun baru **2-1400 Potongan Gaji Lain-lain (Kliring)** (liabilitas, untuk direklasifikasi akuntan; tenant lama mendapat akun ini otomatis saat jurnal pertama).
- `post_auto_event` menormalisasi semua baris ke Decimal sen sebelum cek keseimbangan, sehingga sisa biner float (0,1 + 0,2) tidak lagi menolak jurnal yang seimbang. Jurnal invoice terbit/lunas dan eksekusi payment request kini mengirim Decimal.
- **Frontend**: hook `useMe()` (`api/auth.ts`, tipe `Me`/`UserRole`) menggantikan 12 query `/auth/me` dengan 6 bentuk tipe berbeda; tipe `ClientRow` tidak lagi diduplikasi.
- Cache query dibersihkan saat logout & login -- dulu user berikutnya di browser yang sama sempat melihat data user sebelumnya.
- **Vitest** (dev dependency) + `npm test` di CI: test formatter tanggal/rupiah (dengan TZ America/New_York agar bug parsing tanggal lokal tertangkap), guard `safeNextPath`, `sortRows` DataTable, `currentPeriod`.
- Profil `/overview`: 17 ms / 27 query in-process dengan jumlah query konstan -- angka 4,1 dtk di audit berasal dari stack Docker, bukan endpoint; tidak ada perubahan.

### Changed — Fase 71: Audit 2026-10-08 Phase 4 (responsif & aksesibilitas)

Detail temuan di `docs/design/FULL_AUDIT-2026-10-08.md` §10–§11.
- **Tabel jadi kartu di HP**: `DataTable` menampilkan tiap baris sebagai kartu label: nilai di bawah breakpoint `sm` (total, baris ekspansi, klik baris, dan state loading/error ikut). Varian `plain` untuk tabel di dalam kartu lain.
- **Portal Saya** (permukaan utama karyawan di HP): 6 tabel (kontrak, dokumen, slip gaji, koreksi absensi, lembur, cuti) pindah ke `DataTable`; slip gaji menampilkan "Diterima" tepat di bawah periode; tanggal ISO mentah diformat.
- Form tanpa label terlihat diberi label (pengajuan lembur & cuti -- tanggal mulai/sampai dulu dua input tanggal tanpa keterangan; koreksi absensi; Tutup Bulan Akuntansi; Generate Invoice Finance). Placeholder bulan/tahun berisi defaultValue sehingga labelnya tidak pernah tampil. Sisa input angka bulan diganti pilihan bulan.
- **Navigasi keyboard**: skip link "Lewati ke konten utama"; drawer sidebar mobile `inert` saat tertutup (dulu ±25 link tak terlihat tetap bisa di-Tab), tombol menu dengan `aria-expanded`/`aria-controls`, fokus masuk ke drawer saat dibuka dan kembali ke tombol menu (atau ke konten bila menutup karena pindah halaman); cincin fokus `:focus-visible` konsisten untuk tombol/link/baris tabel; kotak pesan Chat kini menampilkan fokus.
- **Kontras & nama aksesibel**: token `--cat-workforce`/`--cat-finance` light naik ke shade 700 (label kategori Dashboard 3.2–3.8:1 → ≥5:1); teks saldo Billing tanpa opacity; tombol tutup PreflightAlert diberi nama; area gulir tabel (DataTable, Audit) bisa difokus keyboard.
- Sapuan axe-core (WCAG 2.0/2.1/2.2 AA termasuk target-size) di 12 halaman admin + 7 seksi Portal Saya pada 390 px: semua temuan di atas diperbaiki.

### Changed — Fase 70: Audit 2026-10-08 Phase 3 (Data UX, gelombang 1)

Detail temuan di `docs/design/FULL_AUDIT-2026-10-08.md` §8.
- **`DataTable`** (`components/ui/DataTable.tsx`): sort per kolom (`aria-sort`, nilai kosong selalu di akhir), header sticky dengan dasar solid (aman di dark mode), kolom angka rata kanan + digit tabular, baris total (footer sticky), state loading/error/403/kosong bawaan, baris yang bisa diklik & dijangkau keyboard, baris ekspansi (form inline), dan paginasi klien SETELAH sort.
- Dipakai di empat tabel prioritas: **Invoice Finance** (+ kolom Klien, total Payroll/PPN/Total), **Rekap Iuran BPJS** Payroll, **Karyawan** (+ pencarian nama/no. induk/telepon), **Klien** (+ pencarian perusahaan/PIC/NPWP).
- **Fixed**: "tandai lunas" invoice Finance langsung jalan sekali klik, padahal status lunas final dan memposting jurnal pelunasan; kini lewat dialog konfirmasi (terlewat di Fase 67).
- Form Klien Baru: label terlihat di atas field (dulu placeholder saja), error simpan ditampilkan (dulu diam), tombol "Menyimpan…" saat proses.
- 53 tabel lain (25 file) belum dimigrasi; prioritas berikutnya Akuntansi, Portal Saya, Absensi, Rates.

### Changed — Fase 69: Audit 2026-10-08 Phase 2 (UX inti)

Detail temuan di `docs/design/FULL_AUDIT-2026-10-08.md` §7, §9, §10.
- **Pipeline**: detail lead kini panel kanan yang langsung terlihat (dulu dirender di bawah seluruh tabel, di luar layar). Lead terpilih ada di URL (`/leads?lead=<id>`) sehingga bisa dibagikan/di-refresh; Escape menutup (kecuali saat mengetik), fokus kembali ke baris pemicu. Panel non-modal agar konfirmasi toast di dalamnya tetap bisa diklik.
- **Payroll — stepper per run**: tiap run menampilkan tahapnya (internal: Generate slip → Finalisasi → Payment Request; proyek: + Approval klien → Proses finance) dan SATU tombol langkah berikutnya, menggantikan 3–4 link teks sejajar. Finalisasi tidak lagi ditawarkan sebelum slip dibuat (dulu berakhir 422). `GET /payroll/runs` kini menyertakan `slip_count` (satu query COUNT).
- **Fixed**: periode Payroll di-hardcode Agustus 2026; tahun default Akuntansi & cashflow Finance di-hardcode 2026. Kini mengikuti tanggal berjalan.
- `PeriodPicker` (bulan sebagai pilihan bernama + tahun) menggantikan input angka bulan di Payroll, Absensi, rekap absensi Karyawan, susutan Akuntansi, dan portal klien.
- **Header**: tidak lagi melebar ke 1011 px di tablet 820 px (seluruh halaman tergeser horizontal); tombol periode "Oktober 2026" yang tidak berfungsi dihapus; nama user, chip workspace, dan tombol Top Up hanya tampil di layar lebar.
- FAB "Tanya AEOS AI" tidak lagi menutupi baris/tombol terakhir halaman (padding bawah konten); chip bantuan ⌘K tidak lagi menimpa tombol Mode Gelap di sidebar.
- **Label navigasi diseragamkan ke Bahasa Inggris** (keputusan produk): Clients, Quotations, Agreements, Referrals, Blacklist, Employees, Attendance, My Portal, Payment Requests, Accounting, Billing, Users, Tenant Management. Judul halaman belum diubah.

### Changed — Fase 68: Audit 2026-10-08 Phase 1 (fondasi design system)

Detail temuan di `docs/design/FULL_AUDIT-2026-10-08.md` §12–§13.
- **Code splitting per route** (`App.tsx`, `React.lazy`): JS awal turun dari 2,25 MB (610 KB gzip) satu chunk menjadi 315 KB (96 KB gzip). Portal publik (karier, onboarding) tidak lagi mengunduh LiveKit/Tiptap/Recharts. Suspense halaman internal ada di Layout sehingga sidebar tetap tampil saat chunk dimuat; chunk gagal (deploy baru saat tab terbuka) memicu satu kali reload otomatis.
- **Primitive state** `components/ui/states.tsx`: `Skeleton`, `EmptyState`, `ErrorState` (membedakan 403 "Tidak ada akses", 404, dan gagal jaringan/server dengan tombol Coba lagi), `QueryState`, `TableStateRow`, `DetailLoadState` (+ tautan kembali), dan `PageFallback`.
- Dipakai di halaman yang sebelumnya tidak menampilkan error query sama sekali: Klien, Pengguna, Audit, Billing, Black Lists, Referral, Dashboard, dan detail Klien/Karyawan/Kandidat/Job Order. Sebelumnya API gagal atau 403 tampil sebagai "Belum ada data"; Klien menampilkan "Tidak ada klien untuk status ini" saat masih memuat.
- **Fixed**: Dashboard dan detail Job Order menampilkan "Memuat..." selamanya bila request gagal atau record tidak ada.
- Query tidak lagi di-retry untuk respons 4xx (403/404/422 tidak akan berubah); retry sekali hanya untuk jaringan/5xx. Sebelumnya halaman 403 tertahan di status loading, karena retry ditunda TanStack saat tab tidak fokus.
- **Format tanggal tunggal** `formatDate` / `formatDateTime` / `formatTime` (`api/client.ts`) menggantikan 37 pemanggilan `toLocale*String` ad hoc dan ISO mentah di tabel Klien, Karyawan, Finance ("17 Agu 2026"). Tanggal `YYYY-MM-DD` diparse sebagai tanggal lokal.
- Token status semantik `--success/--warning/--danger/--info/--danger-tint` (lolos AA di kedua tema) dan utilitas `.num` (rata kanan, tabular, nowrap) untuk kolom angka.

### Fixed — Fase 67: Audit 2026-10-08 Phase 0 (angka keuangan & aksi tak terbatalkan)

Detail temuan di `docs/design/FULL_AUDIT-2026-10-08.md`.
- **Definisi piutang tunggal**: aging report ikut menghitung invoice *draft* (belum ditagihkan) sebagai piutang lewat jatuh tempo, sedangkan KPI Dashboard tidak — Finance menampilkan outstanding Rp10,1 M vs Dashboard Rp4,36 M untuk data yang sama. Kini `finance/service.py::RECEIVABLE_STATUSES` (hanya `terkirim`) + `receivables_summary()` dipakai aging, Dashboard, digest AI, dan KPI halaman Finance.
- Teks rupiah dari backend (urgent action Dashboard, digest AI) memakai format en-US (`Rp4,357,602,000`); kini `core/money.py::format_rupiah` (`Rp4.357.602.000`).
- **Dialog konfirmasi modal** (`components/ui/ConfirmDialog.tsx`, `<dialog>` native: fokus terkurung, Escape, fokus kembali ke pemicu) untuk aksi yang tidak bisa dibatalkan, yang sebelumnya langsung jalan sekali klik: finalisasi payroll (wajib ketik periode), batalkan faktur pajak (wajib ketik no. invoice), tandai reward referral dibayar, posting jurnal, kirim quotation ke klien, kirim slip gaji via email. Aksi-aksi ini kini juga menampilkan toast sukses/gagal (sebelumnya gagal diam-diam).
- `confirmToast` tidak lagi hilang sendiri setelah 4 detik.
- **Daftar karyawan terpotong diam-diam**: Payroll & Absensi memanggil `/employees` tanpa `limit` sehingga kena default backend 200 — jumlah "karyawan aktif", preflight anomali, dan teks konfirmasi Run Payroll salah untuk tenant >200 karyawan. Kini satu hook `api/employees.ts::useEmployeeLookup` (batas 1000) dipakai Payroll, Absensi, Karyawan, Referral, dengan peringatan "Data karyawan terpotong" bila `X-Total-Count` lebih besar.
- **Sesi kedaluwarsa**: 401 dulu hanya menghapus token, user tetap di halaman dengan KPI nol & tombol aksi aktif. Kini diarahkan ke `/login?expired=1&next=...` (path `next` divalidasi, tolak URL eksternal) dengan pesan "Sesi Anda berakhir", lalu kembali ke halaman semula setelah login.
- Pesan error login kini diumumkan screen reader (`role="alert"`).

### Added — deploy produksi interview suara
- `docker-compose.prod.yml` profile `voice`: LiveKit (konfigurasi produksi `deploy/livekit.yaml` -- IP publik via STUN, TURN bawaan dengan rentang relai kecil), STT whisper (CPU int8, model tetap dimuat), dan agen. Deploy biasa tidak berubah.
- `docker-compose.prod.gpu.yml`: override STT untuk server NVIDIA (image CUDA, float16). Belum diuji di mesin GPU.
- Caddy melayani `livekit.<DOMAIN>` (wss) untuk browser kandidat; `LIVEKIT_PUBLIC_URL` default `wss://livekit.<DOMAIN>`.
- `deploy/setup-vps.sh`: penyiapan VPS Ubuntu satu perintah (Docker, ufw, clone, `.env.production` dengan secret acak, build + jalankan termasuk profile suara/GPU) dan checklist server baru di `docs/DEPLOYMENT.md` bagian 5a (spesifikasi, DNS, firewall provider, uji dari jaringan luar).
- `docs/DEPLOYMENT.md` bagian 5b: DNS, port firewall (7881/tcp, 50000-50100/udp, 3478/udp, 40000-40100/udp), variabel env, verifikasi.

### Fixed — uji suara manual (mikrofon sungguhan)
- Panggilan suara dari browser tidak pernah tersambung di setup Docker: LiveKit mengiklankan IP container (172.x) dan IP publik internet, keduanya tidak bisa dijangkau browser di host. Kini `--node-ip` (setting `LIVEKIT_NODE_IP`, default dev `127.0.0.1`; produksi = IP publik server). Uji sintetis tidak menangkapnya karena berjalan di dalam jaringan Docker.
- Panggilan yang gagal tersambung menampilkan "Terima kasih, jawaban Anda sudah kami terima" padahal kandidat belum bicara; kini tampil pesan error + Coba Lagi (termasuk petunjuk bila mikrofon ditolak).

### Added — Fase 66: AI Interview — uji E2E suara & dengar bukti mode suara

Detail di `PRD.md` Fase 66.
- Kutipan bukti hasil interview suara real-time kini bisa diklik untuk memutar rekaman sesi di detik kandidat mulai mengucapkannya (agen mengirim offset waktu per baris transkrip; migrasi `ad1e2f3a4b5c`).
- Setting `LIVEKIT_PUBLIC_URL` (URL LiveKit untuk browser kandidat), `STT_TIMEOUT_SEC`, `VAD_MIN_SILENCE`, `ENDPOINTING_MIN_DELAY/MAX_DELAY` (agen), `STT_COMPUTE_TYPE` (stt-server).

### Fixed — Fase 66 (ditemukan uji E2E suara dengan kandidat sintetis)
- **Agen suara tidak pernah bisa mendengar kandidat**: plugin STT LiveKit 1.7 memakai model default `gpt-4o-mini-transcribe` yang ditolak faster-whisper self-hosted (500); percakapan selalu macet setelah pertanyaan pertama. Kini model whisper dikirim eksplisit (`STT_MODEL`).
- **Kandidat di browser tidak bisa terhubung ke LiveKit** di setup Docker: `voice/start` mengembalikan host internal `ws://livekit:7880`. Kini memakai `LIVEKIT_PUBLIC_URL` (default compose `ws://localhost:7880`).
- Jawaban pertama tiap interview hilang: model whisper dilepas setelah 5 menit idle dan memuat ulang 39 dtk (> batas 30 dtk plugin STT). Kini model tetap dimuat dan memakai `int8` di CPU (transkripsi 9 dtk audio: 21 dtk -> 4 dtk).
- Timeout STT 10 dtk bawaan LiveKit + ulang 3x membuat tiap jawaban ditranskripsi ulang sampai 4x (jeda 78 dtk); kini 60 dtk, 1x ulang.
- Jawaban 2 kalimat terpotong: jeda antarkalimat memecah jawaban jadi segmen STT terpisah dan agen pindah pertanyaan sebelum kalimat terakhir tertranskripsi. Kini VAD menunggu 1,2 dtk hening.
- "Nilai ulang" interview suara menilai jawaban kosong (skor hilang); kini menilai transkrip.
- Offset per baris transkrip tidak sejajar bila ucapan AI berisi baris baru; kini satu pesan = satu baris.

### Fixed — cek gap Fase 65
- Template AI Interview tidak bisa dikaitkan ke job order dari UI (form tanpa kolom job order, PATCH tidak menerima `job_order_id`, tombol "Mode AI" di Job Order hanya membawa kandidat) -- akibatnya keputusan pipeline di review (Fase 64) tidak pernah tersedia. Kini form punya pilihan job order (terkunci bila template sudah dipakai), tombol "Mode AI" membawa job order, template aktif job order itu terpilih otomatis, dan ada ajakan membuat template bila belum ada.
- `job_order_id` template tidak divalidasi: UUID sembarang -> error 500 di PostgreSQL, ID job order tenant lain diterima.
- Validasi struktur template (Fase 65) mengunci template lama yang tersimpan dengan ID pertanyaan ganda: tidak bisa diaktifkan, diarsipkan, atau diganti judul. Kini validasi hanya berjalan bila pertanyaan/kriteria benar-benar diubah.

### Added — Fase 65: AI Interview — edit, duplikat & arsip template

Detail di `PRD.md` Fase 65.
- Template AI Interview kini bisa diedit (sebelumnya hanya bisa dibuat). Template yang sudah dipakai kandidat mengunci pertanyaan, kriteria, dan mode supaya hasil lama tetap sebanding; judul, tujuan, pedoman percakapan, dan pengaturan pertanyaan susulan tetap bisa diubah.
- Tombol Duplikat (salinan draft langsung terbuka untuk diedit) dan Arsipkan.

### Fixed — Fase 65
- Form template membuat ID pertanyaan `q{jumlah+1}`: menghapus pertanyaan lalu menambah yang baru menghasilkan ID ganda, dan jawaban kandidat (dipetakan lewat ID) tertimpa diam-diam. Kini ID unik, dan backend menolak ID pertanyaan/kunci kriteria ganda serta pertanyaan yang merujuk kriteria tidak ada.

### Fixed — cek gap AI Interview (setelah Fase 62-64)
- Kandidat mode rekaman bisa terkunci permanen (tidak bisa rekam ulang maupun mengirim interview): saat 3x suara tidak tertangkap, saat STT server gangguan (kegagalan sistem ikut memakan jatah rekam), atau saat proses transkripsi hilang (status "diproses" abadi). Kini gangguan sistem mengembalikan jatah, transkripsi macet >10 menit dianggap gagal sistem, dan jawaban yang jatahnya habis boleh dikirim kosong.
- Endpoint jawaban teks tidak memeriksa mode template: di mode rekaman, jawaban teks menimpa rekaman sehingga file suaranya tertinggal di storage tanpa ikut terhapus retensi/penarikan persetujuan; di mode suara real-time, kandidat bisa melewati percakapan dengan mengetik jawaban lalu submit. Pertanyaan yang tidak ada di template juga kini ditolak.
- Unggahan rekaman jawaban (endpoint publik) dibaca utuh ke memori sebelum ukurannya dicek; kini dibatasi selama streaming (413).
- "Nilai ulang" setelah review membuat status "disetujui" menempel pada skor baru yang belum dilihat reviewer; kini review kembali ke "menunggu review" (diaudit).
- Kandidat yang datanya sudah dihapus (UU PDP) masih bisa diundang AI Interview lagi; kini dilewati dan disembunyikan dari daftar undangan.
- Daftar respons AI Interview tidak lagi membawa timestamp per kata (bisa ribuan per respons).

### Added — Fase 64: AI Interview — bukti bertimestamp, konsistensi skor, integrasi pipeline

Fase 5 roadmap AI Interview. Detail di `PRD.md` Fase 64.
- Kutipan bukti di halaman review bisa diklik untuk memutar rekaman jawaban tepat di detik kutipan (timestamp per kata dari faster-whisper; WhisperX tidak diperlukan).
- Penilaian AI dijalankan 2x secara independen (`AI_INTERVIEW_SCORING_RUNS`); skor dirata-rata dan kriteria yang hasilnya berbeda jauh ditandai "tidak stabil".
- Ringkasan kalibrasi per template: berapa hasil AI yang disetujui/dikoreksi reviewer dan rata-rata koreksinya. Skor AI asli kini tersimpan saat disesuaikan (migrasi `9c0d1e2f3a4b`).
- Saat review, staf bisa sekaligus memindahkan kandidat di pipeline job order (submit ke klien, interview klien, atau tidak lolos). Selalu keputusan manusia.

### Added — Fase 63: AI Interview — alur terstruktur & pedoman percakapan

Fase 4 roadmap AI Interview. Detail di `PRD.md` Fase 63.
- Agen suara kini mengajukan pertanyaan satu per satu sesuai urutan template; kuota pertanyaan susulan per pertanyaan (0-3, dengan fokus yang digali) dan syarat penutupan dijaga kode, bukan hanya prompt. Agen tidak bisa pindah pertanyaan atau menutup interview sebelum kandidat menjawab (ditemukan lewat simulasi dengan LLM sungguhan).
- Penutup interview berupa kalimat baku yang selalu terucap sebelum panggilan diakhiri.
- Setting opsional `AI_AGENT_MODEL` untuk model agen suara (disarankan `gpt-4.1-mini`, paling patuh di simulasi).
- Pedoman percakapan (jika kandidat ... -> jawaban baku): aturan bawaan terkunci (atribut dilindungi, skor, manipulasi), pedoman per template, dan jawaban default (gaji, info tidak tersedia, minta berhenti, minta ulang). Aturan bawaan tampil di editor template.
- Pertanyaan/pedoman yang menanyakan agama, suku, status pernikahan, kehamilan, usia, orientasi seksual, atau pandangan politik ditolak saat template disimpan.
- Transkrip suara diberi penanda per pertanyaan, tampil sebagai judul bagian di halaman review.
- Penilaian mengabaikan pertanyaan kandidat soal gaji dan info pribadi yang dilindungi (`RUBRIC_VERSION` 2026-09-25). Migrasi `8b9c0d1e2f3a`.

### Fixed — Fase 63
- Agen suara memutus panggilan (`room.disconnect()`) langsung di dalam tool `end_interview`, sehingga apa pun yang diucapkan sesudahnya terpotong.
- Template lama yang melanggar aturan validasi yang ditambahkan belakangan membuat daftar template error 500; validasi kini hanya saat menyimpan.

### Added — Fase 62: AI Interview — mode rekaman jawaban

Fase 3 roadmap AI Interview. Detail di `PRD.md` Fase 62.
- Mode template `async_recording`: kandidat merekam jawaban suara per pertanyaan di browser (meter level, pratinjau, batas 3 menit), ditranskripsi di background lewat STT (`STT_BASE_URL`, setting baru `STT_MODEL`), lalu dinilai dengan rubrik berbukti.
- Rekam ulang maksimal 3x per pertanyaan (rekaman lama dihapus); kirim ditolak selama ada jawaban yang masih diproses atau suaranya tidak tertangkap.
- Staf bisa memutar rekaman tiap jawaban di halaman review (akses diaudit, tanpa cache).
- Penghapusan data ikut menghapus audio jawaban; versi persetujuan `2026-09-24.3`.

### Fixed — Fase 62
- Halaman sesi kandidat bisa kena 429 karena rate limit 30/jam per IP berlaku juga untuk GET/polling. Sekarang baca 1200/jam dan tulis 60/jam, per IP+token.

### Added — Fase 61: AI Interview — rekaman sesi, transkrip rapi, auth agent

Fase 2 roadmap AI Interview. Detail di `PRD.md` Fase 61.
- Rekaman sesi suara 2 kanal (kandidat / pewawancara AI) direkam agent, disimpan di object storage, diputar di halaman review (WaveSurfer.js); akses diaudit, link 15 menit, tanpa cache browser. Agent menolak merekam bila terhubung ke LiveKit Cloud.
- Transkrip dirapikan LLM untuk dibaca; transkrip asli tetap dasar penilaian (bisa di-toggle).
- Interview yang diputus kandidat tetap terkirim (transkrip parsial).
- Penghapusan data (retensi/penarikan/forget) ikut menghapus file rekaman.

### Security — Fase 61
- Endpoint khusus agent suara (`voice/context`, `voice/complete`, `voice/recording`) wajib tanda tangan HMAC agent; dulu kandidat bisa mengirim transkrip karangan dan membaca kriteria/bobot penilaian dengan invite token-nya.

### Fixed — Fase 61
- Semua link unduhan file (CV, dokumen, kontrak, selfie, rekaman) di setup Docker menunjuk ke host internal `minio:9000` sehingga tidak bisa dibuka browser. Setting baru `STORAGE_PUBLIC_ENDPOINT`; produksi melayani MinIO lewat `files.<DOMAIN>` di Caddy (butuh DNS record).

### Added — Fase 60: AI Interview — turn detector, rubrik berbukti, tampilan review

Fase 1 roadmap AI Interview. Detail di `PRD.md` Fase 60.
- Agen suara: turn detector lokal `v1-mini` (mendukung Bahasa Indonesia, tanpa LiveKit Cloud) + endpointing lebih sabar untuk jeda berpikir kandidat; STT dipaksa bahasa Indonesia; dependensi LiveKit dipin 1.7.x; bobot model diunduh saat build.
- Penilaian berbasis rubrik: tiap kriteria wajib punya kutipan persis jawaban kandidat, diverifikasi server; kutipan karangan/kalimat pewawancara dibuang; kriteria tanpa bukti tidak dihitung; skor total dihitung server (rata-rata berbobot).
- `AI_SCORING_MODEL` opsional untuk uji A/B model penilai (mis. Sahabat-AI/SEA-LION).
- Halaman review: kartu per kriteria dengan bar skor, alasan, kutipan bukti; jawaban kandidat mode teks kini bisa dilihat.
- Fix test flaky `test_match_job_order_ranking_dan_reuse` (bergantung detik pembuatan kandidat di SQLite).

### Added — Fase 59: AI Interview — fondasi kepatuhan (persetujuan, retensi, larangan analisis emosi)

Fase 0 roadmap AI Interview, prasyarat sebelum fitur rekaman suara. Detail di `PRD.md` Fase 59.
- Kandidat wajib menyetujui ketentuan pemrosesan data (UU PDP) sebelum interview; semua aksi sesi ditolak tanpa persetujuan. Versi ketentuan & waktu tersimpan per respons.
- Kandidat bisa menarik persetujuan kapan saja: jawaban, transkrip, dan hasil AI dihapus, link terkunci.
- Retensi per tenant (default 180 hari, 30–730, diubah role management) dengan pembersihan otomatis.
- Kriteria template yang menilai emosi/nada suara/aksen/ekspresi ditolak; prompt penilaian melarang inferensi dari cara bicara.
- Halaman admin: status persetujuan & penghapusan per respons, kartu privasi + pengaturan retensi, dan error simpan template kini tampil (sebelumnya gagal diam-diam).
- Migrasi `6f7a8b9c0d1e` (kolom persetujuan/pembersihan + tabel `ai_interview_settings` dengan RLS).

### Changed — Fase 58: Redesign Chat (review UI/UX)

**Bug yang ditemukan saat review**
- Pengirim pesan tampil sebagai potongan UUID (`dc3c770c…`) -- API cuma mengirim `sender_id`. Kini `sender_name`, `sender_role`, `is_bot` (akun @AEOS), `reply_count`, `my_reactions` ikut di payload pesan.
- Membuka channel menampilkan area pesan **kosong** sampai polling 4 dtk berikutnya: Virtuoso merender nol item saat mount (props data terisi, rentang internal kosong -- terukur lewat fiber props di browser). Diperbaiki dengan `initialItemCount` + scroll eksplisit ke pesan terbaru.
- Tombol "Balas" hanya muncul di pesan milik sendiri -- tidak bisa membalas orang lain di thread.
- Kartu PR mengulang judulnya sebagai teks pesan tepat di atas kartu.

**Struktur & layout**
- Tinggi penuh (`100vh - 7rem`) menggantikan `64vh` + header halaman bersubjudul marketing ("Gratis di semua paket").
- Sidebar dikelompokkan (Channel / Pesan langsung / Proyek klien / Payroll / Job order, bisa dilipat, prefiks "JO:"/"Proyek:" dibuang), pencarian channel, pratinjau pesan terakhir, unread tebal + badge aksen. Form "channel baru" jadi tombol `+`.
- Header percakapan: nama + jumlah anggota, aksi jadi ikon (cari, disematkan, digest, menu notifikasi dgn penjelasan tiap level). Tombol "Tandai dibaca" dihapus (sudah otomatis saat channel dibuka).
- Mobile: daftar channel dan percakapan bergantian penuh-lebar dengan tombol kembali.

**Pesan**
- Avatar inisial + nama + jam (HH.mm, tanggal lengkap di tooltip), pemisah hari ("Hari ini", "Kemarin", "Kamis, 3 September"), pesan beruntun pengirim sama digabung (< 5 menit).
- 6 emoji + pin + edit + hapus yang dulu menempel permanen di bawah SETIAP pesan jadi toolbar hover/fokus; chip reaksi hanya bila ada, reaksi milik sendiri disorot.
- Bot @AEOS: avatar Sparkles + badge "AI"; @mention disorot; kartu aksi dengan aksen kiri dan area tombol terpisah; tautan "N balasan" ke thread; pesan induk ditampilkan di atas thread.
- Composer: textarea auto-tinggi (Enter kirim, Shift+Enter baris baru), tombol kirim ikon, petunjuk pintasan, error unggah lampiran ditampilkan.
- Empty/loading state yang benar (dulu "Belum ada pesan. Mulai percakapan!" tampil walau belum memilih channel).

Validasi: `tsc` + build bersih; diverifikasi live (light/dark, iframe 400px utk mobile karena jendela browser tak bisa di-resize -- DES-014); kontras WCAG dihitung per pasangan warna baru (semua >= 4.5:1; inisial avatar sempat 2.31:1 di light mode, sudah diperbaiki).

### Fixed — Fase 57: Audit backend keamanan & logika + uang Decimal

Audit modul-per-modul backend (bagian yang paling jarang diaudit dibanding UI).

**Keamanan**
- **[Kritis] Eskalasi ke platform_admin**: admin tenant bisa `POST /auth/register` atau `PATCH /auth/users/{id}` dengan `role=platform_admin` lalu lolos `require_platform_admin()` -> kuasai `/platform/*` lintas tenant (suspend/provisioning/billing tenant lain). Ditolak di `create_user` & `update_user`; guard platform kini juga mewajibkan akun tanpa tenant.
- `/files/{path}`: cek traversal pakai `str.startswith` (lolos ke folder saudara `uploads-*`) -> `Path.is_relative_to`.
- Billing: subscribe/top up/auto-reload bisa dipanggil role apa pun (termasuk karyawan) -> `BILLING_MANAGE_ROLES` (finance/management + admin), sama dengan menu.
- `GET /overview` (revenue, piutang, pipeline, klien) terbaca akun karyawan outsourcing -> 403; mereka tetap pakai `/overview/personal`.
- Pages (wiki internal): baca daftar/isi halaman terbuka untuk karyawan -> staf saja.
- Chat: reaksi tanpa cek akses channel; `add_member` menerima id user tenant lain/fiktif; pesan terhapus masih bisa diedit.
- ESS: HR yang juga karyawan bisa menyetujui cuti/lembur/koreksi absensinya sendiri -> ditolak (pemisahan tugas).

**Payroll & keuangan (uang)**
- Perhitungan PPh 21, BPJS, slip, invoice kini `Decimal` + pembulatan rupiah setengah-ke-atas (`app/core/money.py`). Dulu `float` + `round()` bawaan (banker's rounding): mis. 5.500.200 x 0,25% = 13.750,5 -> 13.750, seharusnya 13.751.
- PKP Pasal 17 dibulatkan ke bawah ribuan penuh sebelum tarif.
- Menambah bonus/THR/insentif di grid Saltab dulu tidak menghitung ulang PPh 21 (kurang potong). Kini `pph21` yang masih `auto` dihitung ulang dari bruto kena pajak; reimbursement, perdin, dan pencairan gaji ditahan dikecualikan (bukan objek / sudah dipajaki).
- Komponen baru yang ditambahkan ke slip terhitung dobel di agregat `gross`/`net_pay` tersimpan (append setelah flush).
- Kode komponen sistem (`pph21`, `gaji_pokok`, dst) bisa dipakai komponen manual -> menimpa pajak asli. Nominal tahan gaji bisa diubah dari grid (tidak lagi sama dgn `SalaryHold`). Tahan gaji melebihi gaji bersih. Allowance/potongan/tarif lembur negatif saat generate. Semua kini ditolak.
- Kegagalan query tarif PPh 21/BPJS/biaya admin bank dulu ditelan diam-diam -> jatuh ke konstanta/0. Lookup biaya bank kini case-insensitive.
- Jurnal otomatis `invoice_issued` timpang sebesar PPh 23 (Dr piutang sudah net) -> akun baru `1-1350 PPh 23 Dibayar di Muka`; `post_auto_event` kini menolak jurnal tidak seimbang dan melengkapi akun template yang belum ada di tenant lama.

**Keandalan**
- WebSocket chat menahan satu koneksi pool DB sepanjang sesi -> ~15 user online menghabiskan pool seluruh API.
- `_get_admin_user_id` `MultipleResultsFound` di tenant dengan >1 admin/user -> channel JO/proyek/payroll tak pernah dibuat (error ditelan).
- Cek tabrakan cuti -> 500 bila ada >=2 pengajuan bertabrakan.
- Impor CSV (absensi, rekening koran, lead): file Excel cp1252 -> 500; tanpa batas ukuran -> kini fallback cp1252 + batas 5 MB.

### Fixed — Fase 56: DES-015 — 4 aksi destruktif lain tanpa konfirmasi

Ditemukan saat sweep DES-008 (Sprint 1) tapi sengaja tidak difix saat itu (di luar scope yang disepakati) -- dikerjakan sekarang atas permintaan eksplisit.

- `revokePortalAccess` (`ClientDetail.tsx`) -- cabut akses portal klien, sebelumnya langsung jalan tanpa konfirmasi. Paling severe: klien bisa mendadak tidak bisa login ke portalnya sendiri karena satu misklik.
- `revokeOnboardingInvite` (`JobOrderDetail.tsx`) -- tombolnya sudah `variant="danger"` (merah) tapi itu cuma gaya visual, bukan konfirmasi sungguhan.
- `removeLeadContact` (`Leads.tsx`) -- hapus kontak dari lead.
- `removeLogo` (`TalentPool.tsx`) -- hapus logo klien, severity paling rendah (cuma gambar).

Semua dibungkus `confirmToast()`, pola identik dengan DES-008. Diverifikasi live pada `revokePortalAccess` (yang paling severe): toast konfirmasi "Cabut akses portal klien ini? Klien tidak akan bisa login ke portalnya lagi sampai link baru dibuat." muncul, klik Batal mempertahankan akses. `tsc --noEmit` + `npm run build` bersih.

### Fixed — Fase 55: Sprint 4 audit desain 2026-09-15 (polish — badge dark-mode, urutan form, zero-state, AI UX)

- **DES-005**: badge `bg-{hue}-50/100 + text-{hue}-600/700` yang tidak pernah dimigrasi dark mode sama sekali (`Finance.tsx` kotak risiko/rekomendasi/aging, `AccountingAi.tsx` badge status jurnal AI, `TalentPoolPanels.tsx` badge "CV belum diunggah") ditambah pasangan `dark:bg-{hue}-500/10 dark:text-{hue}-400`, mengikuti pola `CALLOUT_TONES` yang sudah ada di `components/workspace.tsx`. Sweep app-wide mengonfirmasi tidak ada instance lain -- ketemu 1 bonus: `Pages.tsx` tombol hapus halaman (`hover:bg-rose-50` tanpa varian dark).
- **DES-012**: form "buat baru" dipindah ke bawah daftar/pencarian existing di Talent Pool (`Tambah Kandidat`) dan Accounting tab Jurnal (`Jurnal Umum Baru`) -- isi form tidak berubah sama sekali, cuma urutan render, karena browse adalah tugas yang lebih sering di kedua halaman ini.
- **DES-006**: kartu KPI "Revenue MTD" (Dashboard) sekarang bilang "Belum ada invoice — buat dari Quotation" saat tenant benar-benar belum punya invoice sama sekali, bukan cuma "0 invoice tercatat" yang tidak membedakan "baru mulai" dari "genuinely nol".
- **DES-002**: widget "Tanya Kontrak (AI)" di Employees.tsx dapat ikon `Sparkles` yang sama dengan FAB "Tanya AEOS AI" dan kartu "AI Executive Digest" Dashboard -- supaya ketiganya kebaca sebagai satu kapabilitas AI, bukan fitur lepas-lepas. `@AEOS` di Chat sudah punya hint yang cukup lewat placeholder input pesannya sendiri, tidak disentuh.
- Validasi: `tsc --noEmit` + `npm run build` bersih di tiap tahap; diverifikasi live browser (Finance dark mode, Talent Pool, Accounting Jurnal, Dashboard, Employees).

### Fixed — Fase 54: Sprint 3 audit desain 2026-09-15 (lanjutkan rollout design system)

Bukan temuan baru — menuntaskan rollout pola dashboard yang sudah direncanakan sejak 2026-09-12 (`design.md` §5a) tapi belum sempat menjangkau semua halaman target.

- **DES-004** (`HeaderCanvas`): diterapkan ke `JobOrders.tsx`, `Employees.tsx`, `Payroll.tsx` (sebelumnya cuma Dashboard.tsx). Komponen `HeaderCanvas` ditambah prop opsional `actions?: ReactNode` (backward-compatible -- Dashboard.tsx yang tidak mengisinya tetap sama persis) supaya tiap halaman bisa taruh primary action (tombol "+ Job Order Baru", dst.) atau filter sendiri berdampingan dengan header, tanpa perlu date-range picker (`showRangePicker={false}` di ketiga halaman ini -- belum ada kebutuhan filter tanggal, beda dari Dashboard).
- **DES-003** (restyle tabel): `JobOrders.tsx` dan tabel run `Payroll.tsx` dapat perlakuan `py-1.5` per-sel (32-36px target, sama seperti `Employees.tsx`) -- avatar+nama TIDAK ditambahkan (barisnya job order/payroll run, bukan orang, jadi pattern itu genuinely tidak relevan). `StatusPill` dapat domain baru `payroll_run` menggantikan `STATUS_LABELS` lokal di `Payroll.tsx`.
- **DES-013**: AI Interview (`AIInterview.tsx`) dapat KPI row (Total Template/Aktif/Draft/Arsip) yang sebelumnya tidak ada sama sekali di halaman ini, beda dari hampir semua modul lain. Filter tabs SENGAJA tidak ditambahkan -- daftar template biasanya cuma segelintir baris, filter tidak menambah nilai di list sekecil itu.
- Validasi: `tsc --noEmit` + `npm run build` bersih di tiap tahap; diverifikasi live browser (light mode) di keempat halaman.

### Fixed — Fase 53: Sprint 2 audit desain 2026-09-15 (bracket PPh21, Kanban, label Referral)

- **DES-010**: form "Versi Baru PPh 21" (Rates) sebelumnya minta admin ketik 4 tabel bracket pajak (Pasal 17 + TER A/B/C, TER masing-masing ~26-27 baris di kode Python) lewat textarea JSON mentah tanpa validasi apa pun -- salah ketik sekali berarti salah potong PPh 21 semua karyawan tanpa ketahuan sampai payroll jalan. Diganti `BracketRowsEditor` (baru, lokal di `Rates.tsx`): baris per-bracket (batas atas Rp + tarif %, checkbox "tak terbatas" cuma di baris terakhir), validasi ascending + tarif 0-100% sebelum submit, tidak ada JSON yang terekspos ke user. Form juga sekarang otomatis terisi dari versi PALING BARU yang sudah ada (`pph21.data[0]`) begitu dibuka, jadi admin EDIT tabel existing (26-27 baris) alih-alih ngetik dari nol.
- **DES-009**: Kanban Job Orders (tab Candidates) bisa terlihat kosong padahal kandidatnya ada, cuma tersembunyi di kolom tahap ke-9 yang perlu discroll horizontal jauh. Ditambah auto-scroll ke kolom terisi pertama begitu data termuat (`JobOrderDetail.tsx`) -- terverifikasi live di job order "Operator Produksi" yang jadi bukti temuan aslinya.
- **DES-011**: input nominal reward di Referral tidak pernah menampilkan placeholder-nya ("Nominal reward (Rp)") karena `defaultValue`-nya `0` (bukan string kosong) -- placeholder browser cuma tampil saat field genuinely kosong, jadi field ini terlihat seperti angka polos tanpa arti. Diganti jadi `<label>` persisten yang selalu terlihat, bukan bergantung ke placeholder.
- Validasi: `tsc --noEmit` + `npm run build` bersih (frontend-only, tidak ada perubahan backend di sprint ini).

### Fixed — Fase 52: Sprint 1 audit desain 2026-09-15 (reminder kontrak & konfirmasi hapus)

- **DES-001**: `GET /employees/contracts/expiring` tidak punya batas bawah tanggal dan tidak sadar rantai perpanjangan kontrak -- kontrak yang sudah kedaluwarsa bertahun-tahun lalu, atau yang sudah digantikan lewat `previous_contract_id` (Tier 2), tetap ikut tampil di banner "Reminder Kontrak ≤30 hari" (Karyawan) & KPI "Kontrak Akan Berakhir" (Overview) sebagai "0 hari lagi" karena `max(days_left, 0)` menutupi tanggal yang sudah lewat. Diperbaiki: tambah `end_date >= today`, exclude kontrak yang direferensikan sebagai `previous_contract_id` kontrak lain, hapus clamp. Diverifikasi live: banner & KPI yang sebelumnya salah tampil sekarang kosong/benar untuk data dummy yang memicu bug ini.
- **DES-008**: 6 tombol hapus (bukan 5 -- ditemukan 1 lagi saat perbaikan) langsung memanggil `mutate()` tanpa dialog konfirmasi sama sekali, atau (khusus `Accounting.tsx`) pakai `window.confirm()` native alih-alih `confirmToast()` yang sudah jadi standar app sejak audit 2026-09-12. Dibungkus `confirmToast()` di `Chat.tsx` (hapus pesan), `EmployeeDetail.tsx` (hapus kontak darurat), `ClientDetail.tsx` (hapus site), `TalentPoolPanels.tsx` (hapus pengalaman kerja), `Payroll.tsx` (hapus komponen payroll), `Accounting.tsx` (hapus jurnal draft). Diverifikasi live di EmployeeDetail. Sweep lanjutan menemukan 4 aksi destruktif lain yang masih tanpa konfirmasi (`revokePortalAccess`, `revokeOnboardingInvite`, `removeLeadContact`, `removeLogo`) -- sengaja TIDAK diperbaiki di fase ini, dicatat sbg DES-015 di `docs/design/PRODUCT_DESIGN_AUDIT-2026-09-15.md` menunggu approval terpisah.
- Regresi backend: `test_expiring_contracts_excludes_past_and_superseded` (baru, `test_hrd.py`); full suite + ruff + mypy + `tsc --noEmit` bersih.

### Added — Fase 51: HRD — validasi otomatis rekening bank karyawan (api.co.id)

- Integrasi vendor opsional baru `app/core/bank_validation/` (adapter interface + factory `get_adapter()`, provider `""`/`sandbox`/`api_co_id`) -- mirror persis pola `app/core/payment/` (Xendit) yang sudah ada. api.co.id dipilih (Rp 50rb/bulan flat, bukan platform disbursement penuh) setelah riset provider mana yang paling murah/gampang diintegrasikan.
- `Employee` dapat 4 field baru: `bank_code` (slug bank kanonik provider, berdampingan dgn `bank_name` teks bebas lama yg TIDAK di-backfill) dan 3 field server-computed `bank_account_verified`/`_name`/`_at`.
- Validasi jalan **otomatis** saat HR menyimpan `bank_code`+`bank_account` di form edit karyawan (bukan tombol terpisah) -- best-effort, pola sama `core/geocoding.py::reverse_geocode`: kegagalan/nonaktifnya provider TIDAK PERNAH menggagalkan simpan data karyawan utama. Mengubah `bank_code`/`bank_account` lagi otomatis mereset status verifikasi lama sebelum dihitung ulang.
- Endpoint baru `GET /employees/bank-options` -- daftar bank diambil LIVE dari provider (`GET /validation/bank/available`), bukan di-hardcode (hindari risiko salah slug).
- UI: field "Nama Bank" yg dulu teks bebas jadi `<select>` terisi dari endpoint di atas; badge status "✓ Terverifikasi (nama di bank: ...)" / "⚠ Rekening tidak ditemukan/tidak aktif" / "belum diverifikasi" di Employee Detail.
- Nama pemilik rekening dari api.co.id SENGAJA tersamar sebagian (kebijakan privasi provider, mis. "Rif\*\*\*\* Eln\*\*\*\*") -- tidak ada logika pencocokan nama otomatis, HR yang eyeball manual.
- Migrasi `4d5e6f7a8b9c`, tervalidasi lewat `test_upgrade_head_identik_dengan_create_all`. Di luar cakupan (sengaja): form onboarding self-service kandidat, wiring ke anomali Payroll, adapter Xendit utk bank validation (trivial ditambah nanti, reuse `xendit_api_key` yg sudah ada).
- Cek-gap saat implementasi: `BANK_VALIDATION_PROVIDER` sempat lupa didaftarkan di `conftest.py` (daftar provider berbayar yang di-blank paksa utk tiap test run, pola sama `AI_BASE_URL`/`GOOGLE_OAUTH_*`) -- tanpa ini, kalau developer set `api_co_id`+API key asli di `.env` lokalnya, seluruh test suite diam-diam akan memanggil vendor berbayar sungguhan. Ditemukan lewat test suite penuh yang gagal 1 kasus, diperbaiki di akar.

### Added — Fase 50: HRD — gap-fill profil karyawan dari audit MYOHRIS

- Field identitas baru di `Employee`: `email`, `birthdate`, `birthplace`, `gender`, `kk_no`, `religion`, `blood_type`, `education`, `current_position` -- yang punya padanan di `Candidate` (`birthdate`/`gender`/`education`/`current_position`/`blood_type`/`birthplace`, sejak Fase 24) sekarang disalin otomatis saat onboarding, bukan ditinggal begitu saja.
- Kontak darurat jadi tabel one-to-many (`employee_emergency_contacts`, CRUD sendiri) menggantikan 3 kolom flat yang cuma nampung satu kontak; data lama di-backfill sbg kontak utama.
- `placement_client_name`/`placement_job_title` (properti model, join lewat placement->job_order->client) supaya klien penempatan karyawan eksternal kebaca di profil.
- `ptkp_label` (computed, reuse rumus `payroll/tax.py`) supaya status PTKP kebaca langsung di profil.
- Kontrak kerja bisa diperpanjang (`POST /contracts/{id}/extend`) dengan rantai riwayat (`previous_contract_id`); `contract_type` (PKWT/PKWTT) + validasi total durasi PKWT maksimal 5 tahun termasuk semua perpanjangan (UU Cipta Kerja), dihitung dari kontrak AWAL rantai. Validasi & guard "cuma kontrak terbaru boleh diperpanjang" ditegakkan di satu tempat (`create_contract`) supaya berlaku di semua jalur yang menulis `previous_contract_id`/`contract_type`/tanggal -- bukan cuma endpoint `/extend`, termasuk: `PATCH /contracts/{id}` langsung, `previous_contract_id` yang ditulis manual lewat `POST /contracts` biasa (bisa bikin cabang ganda atau rantai lintas-karyawan kalau tidak dicek), dan penghapusan kontrak yang masih dirujuk perpanjangannya (409, bukan sukses diam-diam meninggalkan referensi menggantung -- SQLite tidak menegakkan FK secara default).
- `division`/`position` jadi field live di `Employee` (dulu cuma snapshot before/after di `EmployeeMovement`); mencatat movement baru sekarang otomatis mensinkron grade/level/division/position ke Employee.
- UI Employee Detail: header menampilkan jabatan/divisi/tanggal masuk/kontrak aktif + link klien penempatan; baris Data Pribadi, Rekening Bank (field sudah ada di backend tapi sebelumnya tidak ada UI sama sekali), PTKP; kartu Kontak Darurat; tab Absensi baru (rekap bulanan + tabel harian per karyawan, reuse endpoint attendance/payroll yang sudah ada); badge rantai perpanjangan & PKWT/PKWTT di tab Kontrak Kerja.
- Migrasi: `7fffe60cc637`, `9a1c2e3f4b5d`, `2b3c4d5e6f7a`, `3c4d5e6f7a8b` -- semua tervalidasi lewat `test_upgrade_head_identik_dengan_create_all`.
- Sengaja tidak termasuk: field `manager_id` (atasan langsung) -- dilewati atas keputusan eksplisit.
- Diverifikasi hidup di browser (data dummy) untuk semua alur: isi field baru, tambah/hapus/jadikan-utama kontak darurat, buat & perpanjang kontrak PKWT sampai kena batas 5 tahun, tab Absensi menampilkan rekap nyata.

### Fixed — Fase 49: Absensi — RBAC endpoint tulis/baca tanpa pembatasan role

- `POST/GET /attendance/records` dan `POST /attendance/import` sebelumnya cuma dicek `get_current_user` tanpa `require_roles` sama sekali -- role `karyawan` bisa melihat rekap absensi siapa pun atau memalsukan record lewat form admin. Menu sidebar "Absensi" juga tidak punya `roles` (beda dari item admin lain di `NAV_ITEMS`), jadi celah ini juga terlihat di UI.
- Command Palette (Ctrl/Cmd+K) punya daftar `QUICK_ACTIONS` internal terpisah yang tidak ikut difilter role sama sekali -- lolos dari fix sidebar di atas. Dipindah ke `Layout.tsx` supaya reuse logika filter role yang sama dengan `NAV_ITEMS`, bukan sumber ganda yang gampang divergen lagi.
- Ditambahkan `ATTENDANCE_ROLES` (admin/hr/operations/management) di `core/permissions.py`, diterapkan ke ketiga endpoint + nav item + terdaftar di `test_rbac_matrix.py`. Tes HTTP eksplisit ditambahkan yang membuktikan role karyawan mendapat 403 di ketiga endpoint tersebut.

### Added — Fase 48: CRM — Ringkasan AI Lead

- Redesain dari "AI enrichment" trycompai/crm (agent riset web + evidence-scoring) yang tadinya ditandai out-of-scope: `core/llm.py` Aeos tidak punya web search/tool-calling, jadi meniru apa adanya berisiko halusinasi fakta perusahaan. Diganti: LLM cuma merangkum data yang staf sendiri sudah masukkan (catatan, aktivitas, kontak & peran, nilai potensi) -- bukan riset fakta baru.
- Tabel baru `ai_lead_briefs` (riwayat ringkasan, pola sama `AIScreening`). Endpoint `POST/GET /ai/leads/{lead_id}/brief` (guard `AI_PRESALES_ROLES`, di dalam `ai/router.py` existing).
- UI: seksi "Ringkasan AI" di panel detail Lead -- tombol "Buat Ringkasan AI"/"Buat Ulang Ringkasan". Diverifikasi hidup di browser dengan AI sungguhan: ringkasan yang dihasilkan berpijak pada data lead asli.

### Added — Fase 47: CRM — sync Gmail/Google Calendar ke Activity lead

- Modul baru `integrations/` (OAuth per-user, bukan tenant-wide): koneksi Google milik staf sendiri, tabel baru `google_mailbox_connections`. Config `GOOGLE_OAUTH_CLIENT_ID/SECRET/REDIRECT_URI` kosong => fitur nonaktif (503), pola sama `AI_BASE_URL`/`SMTP_HOST`.
- Sync manual per-lead (tombol "Sync Lead Ini") -- BUKAN polling otomatis, mengikuti konvensi codebase ini yang memang tidak punya scheduler background sama sekali.
- `LeadActivity` dapat `external_source`/`external_id` untuk dedup sync berulang. Endpoint `GET/POST /integrations/google/*` (authorize, callback publik, status, connection, sync/{lead_id}).
- 2 bug ditemukan & diperbaiki lewat 11 tes yang mock API Google: callback OAuth kehilangan konteks tenant (di-fix lewat `state` JWT bawa tenant_id), dan datetime naive dari SQLite bikin perbandingan kedaluwarsa token error.
- UI: seksi "Sync Google" di panel detail Lead. Belum diverifikasi ke Google sungguhan (perlu OAuth app + akun asli, di luar cakupan sesi ini).

### Added — Fase 46: CRM — multi-currency untuk nilai potensi lead

- `Lead` dapat `currency` (ISO 4217, default IDR) dan `fx_rate_to_idr` (kurs manual snapshot, bukan API live), terinspirasi `Deal.amount/currency/baseAmount/baseCurrency/fxRate` trycompai/crm.
- Fix bug nyata: `funnel_stats` sebelumnya menjumlah `estimated_value` mentah lintas currency -- sekarang menjumlah nilai IDR-nya (`estimated_value * fx_rate_to_idr`) supaya tidak mencampur satuan uang.
- Validasi: IDR selalu kurs 1 (tidak bisa di-override); ganti ke currency asing wajib sertakan kurs di request yang sama.
- UI: tampilan per-lead format sesuai currency aslinya, semua agregat (KPI/kanban) pakai nilai IDR. Field "Mata Uang" edit-di-tempat di panel detail Lead.

### Added — Fase 45: CRM — suppression list (company/contact "jangan hubungi lagi")

- Tabel baru `suppressed_contacts` (menunjuk company ATAU contact, XOR), terinspirasi `SuppressedDomain`/`SuppressedContact` trycompai/crm. Beda sengaja dari "Black Lists" rekrutmen yang sudah ada: administratif ringan, aktif langsung tanpa approval, tidak memblokir hard proses lain — murni daftar + peringatan visual.
- Endpoint `GET/POST /suppressed-contacts`, `DELETE /suppressed-contacts/{id}`.
- UI: halaman baru `/suppressed-contacts` (nav CRM), banner peringatan kuning di panel detail Lead kalau company/kontaknya ada di daftar ini.

### Added — Fase 44: CRM — tampilan Pipeline tersimpan (Saved Views)

- Tabel baru `saved_lead_views` (filter tersimpan: tahap/pemilik/pencarian/mode tampilan, opsional dibagikan ke tim), terinspirasi `SavedView` trycompai/crm.
- Sekalian menutup 2 celah UI nyata: input pencarian nama perusahaan (backend sudah lama dukung `q`, belum pernah ada UI-nya) dan filter "Pemilik" deal.
- Endpoint `GET/POST /leads/saved-views`, `DELETE /leads/saved-views/{id}` (privat vs dibagikan; hanya pembuat yang bisa hapus).
- UI: pill "Tampilan Tersimpan" di atas tabel Pipeline untuk menerapkan/menghapus, tombol "+ Simpan Tampilan Ini".

### Added — Fase 43: CRM — follow-up terjadwal & widget "Tugas Jatuh Tempo"

- `LeadActivity` dapat `due_at`/`completed_at` + tipe aktivitas baru `tugas`, terinspirasi `Activity.dueAt`/`completedAt` trycompai/crm.
- Endpoint `GET /leads/activities/due` (daftar tugas lintas semua lead, filter `overdue_only`/`include_completed`) dan `PATCH /leads/activities/{id}` (toggle selesai).
- UI: form Aktivitas dapat input jadwal opsional, badge "Terlambat" untuk tugas lewat tempo, widget baru "Tugas Jatuh Tempo" di halaman Pipeline (klik untuk buka lead, checkbox tandai selesai tanpa pindah halaman).

### Added — Fase 42: CRM — bundel field sales-ops (target closing, alasan menang/kalah, kecepatan tahap)

- 4 kolom baru di `Lead`: `expected_close_date` (manual), `closed_reason` (manual, kondisional saat deal/gagal), `stage_changed_at`/`last_activity_at` (auto, tidak bisa dipalsukan lewat PATCH klien) — terinspirasi `Deal.stageChangedAt`/`closedReason`/`expectedCloseDate`/`lastActivityAt` trycompai/crm.
- UI: indikator "sudah N hari di tahap ini", input Target Closing, field Alasan Menang/Kalah kondisional, baris read-only Aktivitas Terakhir.

### Added — Fase 41: CRM — field kustom admin-configurable (Company/Contact/Lead)

- Tabel baru `custom_field_definitions`/`custom_field_options`/`custom_field_values` (satu tabel value polimorfik untuk 3 entitas), terinspirasi `FieldDefinition`/`FieldValue` trycompai/crm. 9 tipe field dengan validasi per tipe.
- Endpoint CRUD definisi + upsert nilai (`/custom-fields/definitions`, `/custom-fields/values`).
- UI: komponen reusable `CustomFieldsSection` dipasang di level Lead, Company, dan per-kontak (expandable) di `Leads.tsx`. Hapus field pakai `confirmToast`, bukan `window.confirm`.

### Added — Fase 40: CRM — multi-contact per lead dengan peran (LeadContact)

- Tabel baru `lead_contacts` (junction Lead↔Contact + `role` teks bebas), terinspirasi pola `DealContact` trycompai/crm — satu lead/deal bisa punya beberapa PIC dengan peran berbeda (Decision Maker, Champion, dst.), beda dari `Company.contacts` yang cuma satu PIC "primary" per company.
- Endpoint `GET/POST /leads/{id}/contacts`, `PATCH/DELETE /leads/contacts/{lead_contact_id}`.
- UI: seksi "Kontak Terlibat" di panel detail Lead — tambah/hapus PIC, edit peran inline.

### Added — Fase 39: Pola Dashboard Baru (KpiCard/DonutChart/StatusPill/HeaderCanvas) + fix kontras warna semantik

- `KpiCard` diperluas: ikon jadi lingkaran tinted + delta indicator opsional (belum dipasang di mana pun — `/overview` belum punya data perbandingan periode sungguhan).
- `DonutChart` baru (library recharts, dipilih via skill `/pick-ui-library`): total di tengah cincin + legend persentase. Diterapkan di Overview "Status Kandidat".
- `StatusPill` baru: konsolidasi mapping status→warna (payment request, invoice, margin, status karyawan) yang sebelumnya tersebar per halaman. Job Order status (select interaktif) dan tahap `PlacementStatus` (sistem dot multi-tahap) sengaja tidak dipaksa ke pola ini.
- `HeaderCanvas` baru: greeting + headline + subtext + date-range picker (presentasional, backend belum dukung filter tanggal) — diterapkan di Overview.
- Sidebar: nav aktif dari fill solid ke tint lembut + teks `var(--accent)`; struktur/urutan menu tidak berubah.
- Restyle tabel (avatar+nama, `tabular-nums`, `StatusPill`, tinggi baris 32-36px): `Employees.tsx` dan tabel invoice Overview.
- Fix kontras: `text-red/rose/emerald/amber-{500,600,700}` sebagai teks polos gagal WCAG AA di salah satu tema — ~140 titik di 33 file diperbaiki (dihitung exact via rumus luminance, bukan tebakan); `emerald-600`/`amber-600` base dinaikkan ke 700 karena gagal light mode sama sekali.

### Added — Fase 37-38: Audit UI/UX menyeluruh — priority backlog, aksesibilitas (axe-core), siklus "cek gap"

- **Fase 37**: quick-win (state `:active` tombol, crossfade tema, transisi progress bar, `prefers-reduced-motion`), medium polish (`color-scheme` native control, `sonner` toast + `confirmToast`/`promptToast` menggantikan `window.confirm`/`prompt`), EmployeeDetail mode lihat/edit per field (Ringkasan lalu BPJS & Cuti), pre-flight confirm sebelum cancel Job Order/Run Payroll beranomali, migrasi token warna dituntaskan (`PlacementStatus` disatukan ke `lib/pipelineStages.ts`).
- **Fase 38**: audit `axe-core` live ke seluruh halaman internal + 5 portal token-based. Temuan sistemik: teks putih di atas `--accent` gagal kontras dark mode (token `--accent-contrast` baru), warna kategori sidebar gagal kontras di kartu gelap (token `--cat-*`), `.th`/`--text-muted` di atas `--hover` gagal kontras app-wide (token `--th-color`), label `<label>` tak terhubung `htmlFor`/`id` (accessible name salah/kosong, tidak terdeteksi axe), kartu/baris `onClick` tanpa `tabIndex`/keyboard access (7 titik).

### Added — Fase 36: Portal ESS — shift default per karyawan, reverse geocoding, halaman Absensi tersendiri

- `Employee.shift_start_time`/`shift_end_time` ditampilkan di Portal Saya sebagai jam kerja standar.
- Reverse geocoding best-effort (Nominatim) untuk alamat clock-in/out dari GPS — tidak pernah memblokir absensi.
- Portal Saya: absensi dipindah ke halaman tersendiri (tombol "Buka Absensi"), menggantikan widget selalu-terbuka di beranda.
- Fix bug: `mobile_clock()` tidak memanggil `recompute_month_summary()` — absensi mobile tidak muncul di riwayat/rekap bulanan.
- Sidebar jadi drawer overlay di mobile (hamburger + backdrop, tutup otomatis saat pindah halaman).

### Added — Fase 35: Klien — halaman detail bertab + kolom Jobs count

- Halaman baru `ClientDetail.tsx` (`/clients/:id`), mirror arketipe tab horizontal `EmployeeDetail.tsx`/`JobOrderDetail.tsx`: tab Ringkasan (+ form edit `PATCH /clients/{id}` yang sebelumnya tidak pernah dipanggil dari UI), Jobs, Karyawan (endpoint baru — employee eksternal yang pernah ditempatkan di klien), Dokumen, Portal & Lokasi (pindahan dari panel inline lama), Riwayat (audit log, admin/management saja).
- `create_client`/`update_client`/`delete_client` sekarang mencatat `audit.log_event`.
- `Clients.tsx` disederhanakan jadi list-only (mirror `Employees.tsx`); tabel tambah kolom Jobs dari `job_count` (satu query outerjoin+group_by).
- Dibandingkan langsung ke referensi MyOHRIS; field yang di luar cakupan (Client Reference/Code/Type/Industry, Fee Settings, Team/multi-Contact) sengaja tidak ditambahkan.

### Added — Fase 34: Geofencing absensi (radius per lokasi klien)

- Model `ClientSite` (`client_sites`, RLS) — klien multi-cabang bisa punya banyak lokasi, masing-masing radius sendiri. Migrasi `4eae323acbfb`.
- `Employee.site_id` nullable — kosong = absen bebas (perilaku lama, nol regresi), terisi = wajib dalam radius site itu saat clock-in/out (validasi haversine di `ess/service.py::mobile_clock`). Fail-open kalau site dihapus tapi `site_id` tersisa.
- CRUD lokasi (`/clients/{id}/sites`, `/clients/sites` lintas klien) + kartu "Lokasi Kantor" di halaman Klien (tombol "Pakai Lokasi Saat Ini" via GPS browser) + dropdown "Lokasi Kerja" di Employee Detail.

### Added — Fase 33: Sederhanakan Pipeline Penempatan + Tutup Celah Email Dokumen HR

- `PlacementStatus` disederhanakan 13→11 tahap (kirim/screening klien digabung `submitted`; diusulkan/disetujui klien digabung `offering`); OJT jadi kondisional lewat `JobOrder.requires_ojt`; `rejection_note` wajib diisi saat placement gagal/dibatalkan.
- Surat penawaran dan kontrak kerja (TTE) sekarang benar-benar mengirim email ke kandidat/calon karyawan — sebelumnya cuma tersimpan/di-upload provider tanpa notifikasi nyata. Mengirim surat penawaran otomatis memindahkan kandidat ke status `hired`.
- Undangan onboarding punya daftar dokumen per-undangan (bukan 3 jenis tetap); placement otomatis pindah ke `onboarded` begitu kandidat selesai mengisi form, tidak lagi menunggu HR klik "Terapkan" manual.
- `OfferingSettings` digeneralisasi jadi `HrDocumentSettings` (satu setting per tenant untuk alamat pengembalian dokumen, dipakai bersama offering letter + kontrak).

### Added — Fase 32: Portal Klien (monitoring kehadiran & lembur read-only, tanpa akun)

- Model `ClientPortalAccess` — link ber-token **persisten** (beda dari token sekali-pakai payroll/onboarding), satu baris per klien, regenerate mencabut token lama. Migrasi `a7b8c9d0e1f2`.
- Endpoint publik `GET /clients/portal/{token}` (rate-limited) + endpoint internal generate/status/revoke di bawah role Clients.
- Halaman publik `ClientPortal.tsx` (`/clients/portal/:token`, tanpa Layout/sidebar) — read-only murni, tidak ada tombol approve (approval kehadiran/lembur tetap jalur internal HR/Ops).
- Kartu "Portal Klien" di halaman Klien (HR) untuk generate/salin link, cabut akses.

### Added — Fase 31: Portal ESS clock-in/out (UI web) + alur pengajuan lembur

- `GET /me/attendance/today` + seksi "Absen Masuk/Keluar" di Portal Saya (GPS + selfie kamera) — backend sudah ada dari sesi sebelumnya, sekarang punya UI web.
- Model `OvertimeRequest` baru (mirror `LeaveRequest`): karyawan ajukan/batalkan, HR setujui/tolak; disetujui → jam otomatis masuk `AttendanceRecord.overtime_hours` (reuse `recompute_month_summary`, ikut otomatis ke Rekap Kehadiran portal, CSV absensi HR, dan Portal Klien). Migrasi `f6a7b8c9d0e1`.

### Added — Fase 30: AI Interview Fase 2 — percakapan suara real-time, self-hosted

- Stack: LiveKit (WebRTC self-hosted) + `faster-whisper-server` (STT self-hosted) + OpenAI (LLM, reuse `core/llm.py`) + TTS OpenAI `gpt-4o-mini-tts` (diganti dari self-hosted `facebook/mms-tts-ind` setelah kualitas suara dinilai tidak layak).
- Worker baru `agent/` (`livekit-agents` SDK Python) — proses long-running pertama di codebase ini; tidak akses Postgres langsung, memanggil REST backend via `invite_token` yang sama seperti kandidat browser. Reuse `_score_transcript()` yang sama dengan mode async teks.
- 4 service Docker baru di bawah profile `voice` (tidak start default). Diverifikasi end-to-end Docker sungguhan; 3 bug nyata ditemukan+diperbaiki (tabrakan port UDP LiveKit, healthcheck `stt-server` salah binary, bit-depth WAV self-hosted TTS vs decoder agent).
- **Status: kode selesai, wiring terverifikasi — performa belum divalidasi** (butuh akses server ber-GPU untuk STT self-hosted).

### Added — Fase 29: Black Lists kandidat

- Alur request→approve untuk menandai kandidat bermasalah (shortlist riset arsitektur MyOHRIS item #3). Model `BlacklistEntry`/`BlacklistStatus`, migrasi `f7g8h9i0j1k2`, halaman `Blacklist.tsx`.
- Diperkecil sengaja dari versi MyOHRIS: satu tabel (bukan request-batch+entry terpisah), tanpa whitelist, belum jadi blocking check di sourcing/matching.

### Added — Fase 23-28: Employee expansion ala MYOHRIS, Contract Generator, Referral, Opsi G billing

- Gelombang polish arketipe (KPI row, tab/pill status filter, Kanban) di atas Component Library Fase 22 (lihat entri "Fase 22" di bawah), diterapkan ke hampir seluruh halaman utama (Blacklist, Quotations, Agreements, Clients, Candidates, TalentPool, JobOrders, Employees, Users, PaymentRequests, Referral, PlatformTenants, Finance/Invoice) serta redesign topbar (kredit widget, menu akun menggantikan tombol "Action Baru" duplikat search) dan rename label sidebar Dashboard→Overview.
- **Fase 23** — Employee: perbaikan RBAC Ops, field SKCK, Warning Letter, kirim Saltab ke klien.
- **Fase 24** — Perluasan field `JobOrder`/`Candidate` ala MYOHRIS (remote, office_address, experience_level, industry, position+level, package_detail; reference kode unik, gender, current_position, alamat lengkap, ktp_no, dll) + stage baru `hired` di `PlacementStatus`. `frequency` (JobOrder) dan `industry`/`current_department` (Candidate) sengaja di-drop dari referensi MYOHRIS.
- **Fase 25** — Employee Contract Generator (template engine terpisah dari generator dokumen Job Order Fase 20).
- **Fase 26** — Employee Detail: riwayat mutasi (movements), data vaksin, kontak darurat, kunci payroll per karyawan, kirim slip gaji via email.
- **Fase 27** — Program Referral karyawan: kode referral, insentif, toggle on/off per tenant.
- **Fase 28** — Migrasi Opsi F→Opsi G (model komersial baru, §4.4 PRD): `TenantSubscription`/`TenantBudgetCycle`/`TenantCreditAccount`/`CreditTransaction`, hapus guard lisensi per-SKU, indikator saldo credit, integrasi Xendit Subscriptions (checkout manual penuh; auto-reload charge sungguhan belum — baru preferensi tersimpan), halaman pembayaran self-service. Script migrasi tenant existing `backend/scripts/fase28_migrate_opsi_f_to_g.py` (`--dry-run` default).
- Perbaikan lintas-fase: employee/candidate detail page bertab, preview PDF slip gaji in-app, form onboarding self-service kandidat via link ber-token, field kandidat Talent Pool bisa dikonfigurasi admin, email pengiriman Quotation/Agreement ke klien, komponen payroll baru (Bonus/Insentif/THR/UUCK/Reimbursement/Perdin/Kasbon + Tahan-Cairkan Gaji), lead sourcing via impor CSV massal, fix bypass RLS di endpoint platform-admin + perluasan RLS ke 14 tabel yang belum tercakup, retire 4 halaman landing "4-Cloud" yang sudah tidak dipakai.

> Detail lengkap tiap fase di atas: `docs/02-product/PRD.md` §5.

### Added — Fase 20 (item 1-4) & Fase 21: Presales Documents, Job Order Enhancements

- **Company/Contact refactor**: `Lead.company_id` jadi FK ke `Company`
  (dengan `Contact[]` multi-kontak per company), menggantikan field bebas
  `company_name`/`contact_*` — migrasi backfill data lama otomatis
  (`b0946b216ff2`). API tetap backward-compatible lewat properti Python.
- **Quotation generator**: `QuotationTemplate` + `Quotation` (state machine
  `draft → pending_approval → approved/rejected → sent`), approval
  single-level, render PDF via `reportlab`. Halaman `Quotations.tsx`.
- **Agreement generator + perluasan Esign**: `AgreementTemplate` +
  `Agreement` (state machine `draft → internal_review → approved/declined
  → sent → signed`), output `.docx` (ground baru, python-docx baru dipakai
  untuk *authoring* pertama kali). `EsignRequest.agreement_id` — modul
  esign sekarang tuntas menandatangani 3 jenis dokumen (kontrak, offering
  letter, agreement). Halaman `Agreements.tsx`.
- **Job Order — field terstruktur**: `benefits`/`working_days`/
  `working_hours_start`/`working_hours_end`, dulunya numpang di teks bebas
  description/requirements.
- **Offering call**: `Placement.offering_call_done`/`offering_call_at` —
  aksi tercatat terpisah dari offering letter+esign yang sudah ada.
- **Unifikasi UI interview**: halaman baru `JobOrderDetail.tsx`
  (`/job-orders/:id`) — pipeline placement via `ProgressStep`, satu tombol
  "Jadwalkan Interview" bercabang ke mode human (form inline) atau AI
  (deep-link ke `AIInterview.tsx` dengan kandidat ter-pre-select). Backend
  tetap 2 sistem terpisah, tidak digabung.
- **Invite kalender `.ics`**: dependency baru `icalendar`; kapabilitas
  attachment email baru di `notifications/service.py` (belum pernah ada
  sebelumnya) — interview terjadwal otomatis kirim `.ics` ke kandidat +
  interviewer, bukan OAuth Google Calendar (keputusan eksplisit).
- **Generate dokumen Job Order**: `JobOrderTemplate` (tanpa `field_schema`
  — isi dokumen 100% dari field JobOrder sendiri, beda dari
  Quotation/AgreementTemplate) + `JobOrder.generated_document_object_key`/
  `generated_document_at`, reuse penuh `presales/rendering.py`.
- **Belum dikerjakan**: Fase 20 item 5 (lead sourcing scraping LinkedIn) —
  menunggu konsultasi legal (UU PDP), sengaja di luar cakupan batch ini.
- Detail keputusan lengkap di `PRD.md` Fase 20 & 21.

### Added — Fase 22: Component Library Frontend (Button, Badge, Card, ProgressStep)

- 4 komponen dasar baru di `frontend/src/components/ui/`: `Button`,
  `Badge`, `Card`, `ProgressStep` (yang terakhir benar-benar baru, 3
  lainnya reuse token `.btn`/`.pill`/`.card` yang sudah ada di
  `index.css`, sekarang lewat API komponen bukan className manual).
- 2 varian baru `.btn-ghost`/`.btn-danger` ditambahkan ke `index.css`.
- Migrasi 3 halaman auth (`Login.tsx`, `ForgotPassword.tsx`,
  `ResetPassword.tsx`) dari hardcode Tailwind `slate-*` ke token
  `var(--...)` + komponen baru — memperbaiki bug tidak merespons dark
  mode yang ditemukan saat audit design-system 2026-09-03.
- Detail keputusan di `PRD.md` Fase 22.

### Added — Polish: Foto Kandidat pada CV Standar & Page Tree Notion

- **Foto kandidat (§10.3)**: unggah/hapus foto (`/talentpool/candidates/{id}/photo`,
  PNG/JPEG ≤5 MB); tampil di header CV standar hanya bila branding tenant
  mengaktifkan `show_photo`; kegagalan baca foto tidak menggagalkan render PDF.
- **Page tree ala Notion (Fase 7 polish)**: modul `pages` — halaman buatan user
  berhierarki (parent/child, ikon emoji, konten) dengan anti-siklus induk dan
  hapus kaskade; editor `/pages/:id` + grup "📄 Halaman" dinamis di sidebar;
  gratis untuk staf internal. Kolom `candidates.photo_object_key` + tabel
  `notion_pages` (migrasi `r8s9t0u1v2w3`).
- Tes: `test_pages.py` (+2), `test_talentpool.py::test_foto_kandidat_toggle_show_photo`.

### Added — Fase 12: AI Kolaborasi (gelombang 2 chat)

- **Asisten @AEOS**: mention `@AEOS` di channel/DM memicu jawaban dari data
  lintas aplikasi terverifikasi (pipeline, job order, kandidat, karyawan, PR,
  invoice, payrol, laba rugi) — LLM sebagai lapisan bahasa dengan fallback
  deterministik; saran routing ke tim yang tepat (Finance / HR-Ops / HR /
  Recruiter / Business Dev) bila pertanyaan di luar cakupan data.
- **Rangkuman thread**: `POST /chat/messages/{id}/summarize` merangkum diskusi
  menjadi poin keputusan/tugas; hasil diposting bot AEOS ke thread.
- **Digest harian** `GET /chat/digest`: item deterministik — PR menunggu
  approval, payrol menunggu persetujuan klien, SLA job order ≤7 hari, kontrak
  berakhir ≤14 hari, invoice overdue; karyawan mendapat versi portal sendiri.
- **Slash command server-side**: `/help`, `/pr status`, `/jo status [kw]`,
  `/cuti sisa`, `/cuti ajukan <jenis> <mulai> <selesai> [alasan]` — dijawab
  bot AEOS sebagai thread reply; perintah personal (`/cuti*`) hanya boleh di DM.
- **Pemisahan paket**: fitur AI ter-guard lisensi `ai_addon`; slash command &
  digest gratis mengikuti chat. Identitas AEOS = user bot per tenant tanpa
  password aktif (tidak bisa login).
- Frontend Chat: tombol 🧵 Rangkum, panel 📋 Digest, hint slash/@AEOS.
- Modul baru `ai/collab.py`; tes `test_fase12_ai_kolaborasi.py` (+6).

### Added — Mobile GPS+selfie Absensi & Logo Branding CV

- **Absensi mobile GPS+selfie (Fase 8 lanjutan)**: `POST /me/attendance/clock-in|clock-out`
  (multipart selfie + koordinat) — satu record per hari (duplikat → 409), selfie
  JPG/PNG ≤5 MB tersimpan sebagai bukti, koordinat divalidasi, notifikasi otomatis
  ke HR/Ops tiap clock. HR/Ops melihat flag selfie + geo di daftar harian dan dapat
  membuka bukti (`GET /attendance/records/{id}/selfie/{which}/download-url`,
  role-gated + audit). Portal `/me` memuat URL selfie milik sendiri. Kolom baru
  `attendance_records` (migrasi `q7r8s9t0u1v2`).
- **App mobile**: tab "Absensi Saya" di Portal karyawan (`self_attendance_screen.dart`)
  — izin lokasi (geolocator) → foto depan (image_picker) → unggah multipart;
  `ApiClient.postMultipart` baru; deps pubspec bertambah geolocator & image_picker
  (verifikasi build butuh Flutter SDK).
- **Logo branding CV (§10.3)**: unggah/hapus logo perusahaan
  (`POST|DELETE /talentpool/branding/logo`, PNG/JPEG ≤2 MB, admin/management);
  logo tampil di header PDF CV standar; preview via panel "🎨 Branding CV Standar"
  pada halaman Talent Pool.
- Tes: `test_mobile_absensi.py` (+4), `test_talentpool.py::test_logo_upload_render_dan_hapus`.

### Added — Fase 13: Talent Pool & CV Standardization

- **Pipeline intake CV** (`POST /talentpool/intake`, modul `talentpool` baru,
  migrasi `p6q7r8s9t0u1`): unggah PDF (teks/scan), DOCX, atau gambar → deteksi
  jenis dokumen → ekstraksi LLM ke **skema tetap berversi** (scan/gambar via satu
  panggilan vision). File asli tersimpan sebagai bukti sumber dan tidak pernah
  ditimpa; intake gagal tetap tercatat dan bisa diproses ulang (`/reprocess`).
- **Confidence per kelompok field + review wajib**: skor model dikoreksi
  deterministik (validasi email/telepon, kelengkapan data); kelompok di bawah
  ambang 0.7 wajib dicek recruiter sebelum finalisasi; koreksi inline tersimpan.
- **Dokumen CV standar berversi**: finalisasi merender PDF struktur konsisten
  (identitas → ringkasan → pengalaman → pendidikan → skill/sertifikasi/bahasa →
  data penempatan) dengan **branding per tenant** (warna aksen + footer,
  configurable); tiap finalize membuat versi baru; **placement baru otomatis
  mengunci versi terbaru** sebagai bukti submission ke klien (§10.3).
- **Facet talent pool**: `GET /talentpool?q=&domisili=&skill=&readiness=&tp_status=`
  sesuai skema seragam §10.2.
- **Kepatuhan UU PDP**: consent wajib saat unggah; hak hapus subjek
  (`POST /talentpool/candidates/{id}/forget`) menghapus profil/snapshot dan
  membersihkan PII kandidat dengan jejak audit.
- Frontend: halaman "🧬 Talent Pool" (nav Recruitment) — unggah+consent, filter
  facet, badge "perlu cek", panel review, unduh versi PDF.
- Deps baru: `python-docx`. Tes: `backend/tests/test_talentpool.py`.

### Added — Fase 10 sisa AI: OCR Faktur, Rekonsiliasi Bank Cerdas, Prediksi Pembayaran

- **OCR faktur + auto-kategori (§8.8 #1)**: `POST /accounting/ai/ocr-bill` — foto
  faktur/nota (PNG/JPEG/WebP) diekstraksi satu panggilan model vision
  (`vision_completion` di `app/core/llm.py`) menjadi draft pembelian + saran COA
  dari riwayat tenant. Hasil berupa draft — bill tetap dibuat lewat endpoint
  pembelian agar jurnal terkontrol.
- **Rekonsiliasi bank cerdas (§8.8 #2)**: impor CSV rekening koran
  (`GET /cashbank/statement/template`, `POST /cashbank/statement/import`) dengan
  laporan baris gagal & duplikat; matching fuzzy deterministik ke transaksi kas-bank
  belum terekonsiliasi — skor = nominal 60% (toleransi ≤0,5%) + jarak tanggal ≤14 hari
  25% + kemiripan token deskripsi 15%, ambang usulan 75%. Konfirmasi usulan
  (`POST .../{id}/match`) menandai transaksi terekonsiliasi dan membersihkan usulan
  basi; baris tanpa pasangan diberi alasan yang bisa dibaca. Model baru
  `BankStatementLine` (migrasi `o5p6q7r8s9t0`).
- **Prediksi pembayaran klien (§8.8 #6)**: `GET /accounting/ai/payment-prediction` —
  skor risiko telat bayar per klien dari histori invoice (rasio keterlambatan +
  rata-rata hari telat + paparan overdue) → prioritas collection = outstanding × risiko.
- **Frontend**: tab baru "🤖 AI & Rekonsiliasi" pada halaman Akunting berisi Scan
  Faktur, Rekonsiliasi Bank Cerdas, dan tabel Prediksi Pembayaran Klien.
- Tes: `backend/tests/test_fase10_ai_sisa.py`.

### Added — Fase 9 penutup: Rantai Approval PR Multi-level per Tenant

- **Konfigurasi rantai** (`pr_approval_steps`, migrasi `n4o5p6q7r8s9`): urutan tahap
  approval per tenant — tiap tahap menunjuk satu user spesifik atau satu peran staf.
  `GET|PUT /payment-requests/approval-chain` (PUT khusus admin/management).
- **Eksekusi bertahap**: PR berjalan tahap demi tahap; hanya approver tahap berjalan
  yang dapat memutus (403 bila bukan); setujui tahap non-akhir melanjutkan ke approver
  berikutnya (notifikasi otomatis); tolak di tahap mana pun menggugurkan seluruh PR.
- **Jejak keputusan per tahap** (`pr_approvals`): step, approver, keputusan + catatan,
  waktu — tercatat juga di audit log. Progres `Tahap X/Y` tampil di daftar PR.
- **Kompatibilitas legacy**: tanpa konfigurasi rantai → perilaku lama (management/
  admin mana pun memutus). Kartu aksi chat PR ikut tunduk pada validasi rantai.
- Frontend: panel "Rantai Approval" di halaman Payment Request (tambah/hapus/simpan
  tahap), badge progres tahap per baris PR.
- Tes: rantai 2 tahap (peran → user), 403 approver salah tahap, penolakan per tahap,
  validasi config (422), reset ke legacy.

### Added — Saltab Export Excel/PDF + Pencarian & Mention Chat

- **Ekspor Saltab**: `GET /payroll/runs/{id}/saltab/export-excel` (openpyxl) dan
  `/export-pdf` (reportlab landscape A4); CSV tetap tersedia.
- **Pencarian pesan chat** + **autocomplete mention** ter-scope (karyawan hanya bisa
  menyebut sesama scope proyeknya).

### Added — Fase 11: Chat Workspace (gratis, WebSocket real-time — v1 REST polling)

- **Model chat** (`chat_channels`, `chat_channel_members`, `chat_messages`, `chat_message_reactions`, migrasi `l3m4n5o6p7q8`): Channel tipe `public/private/dm/broadcast`, pesan thread (`parent_id`), soft delete, reaksi emoji, anggota channel.
- **Akses ter-scope (PRD §9.2) dipaksakan server-side**: staff melihat semua channel tenant; karyawan outsourcing hanya channel yang dia member — penegakan di semua endpoint.
- **Broadcast channel** (📢 read-only untuk karyawan; hanya admin/Ops/management bisa posting).
- **Thread reply + reaksi**: kirim pesan ke channel/ke thread via `parent_id`; filter thread; toggle reaksi emoji; edit/hapus pesan milik sendiri.
- **Unread**: `unread_count` per channel untuk karyawan; `POST /channels/{id}/read-all`.
- **Channel gratis** (tanpa guard lisensi); rilis v1 memakai polling — WebSocket pluggable menyusul.
- **Halaman Chat** (`/chat`, nav 💬 Chat): layout dua panel (channel list + pesan), thread view Balas↩, polling 2.5–4 detik, reaksi per pesan, edit/hapus pesan milik sendiri.
- **Sisa Fase 11 lanjutan**: channel otomatis per job order / payroll periode / proyek penempatan; kartu notifikasi interaktif (PR & payroll) dengan tombol aksi dari chat; WebSocket real-time native FastAPI (bertahan sebagai fallback polling).
- Tes: channel CRUD, scope karyawan (403 → 200 setelah diinvite), broadcast hanya Ops/admin, thread + reaksi, unread count.

### Added — Fase 10: AI Layer Akuntansi (§8.8)

- **Asisten tutup buku** `GET /accounting/ai/close-checklist?year=&month=` — checklist deterministik tanpa LLM: jurnal memorial belum diposting, invoice/payrol/PR tanpa jurnal otomatis.
- **Deteksi anomali** `GET /accounting/ai/anomalies?year=&month=` — duplikasi bill vendor (nama+nominal dalam 7 hari), transaksi >3× median, sanity PPN (ppn ≠ rate×amount).
- **Kategori bill cerdas** `POST /accounting/ai/categorize-bill` — saran COA berdasarkan keyword + riwayat vendor serupa.
- **Narasi eksekutif** `GET /accounting/ai/executive-summary?year=[&month=]` — angka terverifikasi → narasi Bahasa Indonesia via LLM (fallback template bila AI tidak dikonfigurasi).
- **Tanya laporan** `POST /accounting/ai/ask` — pertanyaan natural → pre-computed data terverifikasi (laba rugi, neraca, per klien) → jawaban dirangkai LLM.
- Semua fitur AI berbasis data terstruktur yang bisa diverifikasi, bukan teks bebas; LLM opsional — checklist & anomali sepenuhnya deterministik.

### Added — Fase 10 lanjutan: Kas & Bank, Pembelian, Aset Tetap, Arus Kas Tidak Langsung

- **Kas & Bank** (`BankTransaction`, migrasi `k2l3m4n5o6p7`): penerimaan/pembayaran/transfer antar rekening dengan jurnal otomatis; rekonsiliasi manual per transaksi.
- **Pembelian** (`PurchaseBill`): bill vendor → Dr Beban/Aset + PPN Masukan / Cr Utang Usaha; pembayaran → Dr Utang / Cr Bank.
- **Aset tetap** (`FixedAsset`): perolehan (Dr Aset / Cr sumber dana), penyusutan garis lurus bulanan idempoten (Dr Beban Penyusutan / Cr Akum Penyusutan), disposisi dengan gain/loss otomatis.
- **Arus kas metode tidak langsung**: `GET /accounting/reports/cash-flow-indirect?year=` dari perubahan saldo grup akun — CFO/CFI/CFF terpisah.
- `ensure_coa` kini sync-upsert: menambah akun/rule template baru ke tenant lama tanpa duplikasi.
- Frontend Akunting: tab Kas & Bank / Pembelian / Aset Tetap + laporan arus kas tidak langsung.

### Added — Fase 10 (core): Accounting ala Accurate

- **Bagan akun dinamis per tenant** (`accounts`, migrasi `j1k2l3m4n5o6`): kode, kelompok 10 jenis ala Accurate, saldo normal, flag `is_cash_bank`/`is_control_ar_ap`; template default outsourcing di-seed otomatis; CRUD dengan guard "akun termutasi tidak boleh dihapus".
- **Jurnal memorial → posted**: `POST /accounting/journal?status=memorial` lalu `POST /accounting/journal/{id}/post` dengan validasi seimbang, periode open, akun aktif. Baris jurnal kini punya `account_id` FK, dimensi klien (`client_dim_id`), dan memo.
- **Periode & tutup buku**: `GET /accounting/periods`, `POST /periods/{y}/{m}/close|reopen` — input backdate ke periode tertutup ditolak; buka ulang tercatat di audit.
- **Mesin auto-journal idempoten** `post_auto_event()`: event unik per dokumen sumber (unique event+ref); rule aktif per tenant (`journal_rules`). Hook aktif: `invoice_issued`, `invoice_paid`, `payroll_finalized_internal/proyek`, `pr_executed`.
- **Laporan berbasis akun DB + hanya posted**: neraca saldo, buku besar, laba rugi (tahun/bulan), neraca; **laba rugi per klien** dari dimensi baris jurnal.
- **Frontend Akunting**: tab Jurnal (form memorial/posted, filter event, tombol Posting), Bagan Akun (+tambah akun), Periode & Tutup Buku (tutup/buka ulang).
- Sisa Fase 10 (irisan lanjut): kas-bank & rekonsiliasi, pembelian, aset tetap + penyusutan otomatis, arus kas tidak langsung, AI akuntansi.

### Added — Fase 9b-c: Saltab Line-item, BPJS Dua Sisi & Payment Request

- **Line-item Saltab** (`PayslipComponent`, migrasi `i0j1k2l3m4n5`): setiap slip kini punya rincian komponen (gaji pokok, tunjangan, lembur, PPh21, potongan lain, admin bank) yang dibangun otomatis saat generate — komponen ↔ agregat slip selalu "nol selisih".
- **Prorata absensi (opt-in)**: `prorata_absensi=true` pada `POST /payroll/runs/{id}/generate` memprorata gaji pokok & tunjangan dari hari hadir rekap tervalidasi ÷ hari kerja Sen–Jum bulan tsb (jejak di notes komponen).
- **BPJS dua sisi (opt-in)**: `bpjs_enabled=true` menambah potongan karyawan (Kesehatan/JHT/JP) + passthrough tanggungan perusahaan dari mesin BPJS ber-versi.
- **Grid Saltab**: `GET /payroll/runs/{id}/saltab` + override manual per komponen `PATCH /payroll/saltab/components/{id}` (gross/net recompute + audit) + ekspor CSV.
- **Invoice draft otomatis** saat payrol proyek disetujui klien (Σ earnings + BPJS employer; fee diatur Finance; idempoten per periode+klien).
- **Workflow Payment Request**: `PaymentRequest` dengan state machine diajukan → menunggu_atasan → disetujui → dieksekusi / ditolak (+catatan wajib); endpoint `/payment-requests` (create dari run final, list+filter, approve/reject management, execute finance); notifikasi approver & pemohon; nomor PR/ tahun berurutan.
- **Frontend**: grid Saltab editable inline di halaman Payroll; halaman "🧾 Payment Request" dengan aksi per status; tombol "+ Payment Request" pada run final.
- Tes: komponen/prorata/BPJS dua sisi, override + recompute, invoice otomatis, PR lifecycle lengkap.

### Added — Fase 9a: Payrol Dua Jalur + Approval Klien Ber-Token (ADR-0006)

- **`PayrollRun.run_type`** (`internal|proyek`) + `client_id` wajib untuk run proyek; duplikat diperiksa per (periode, jenis, klien). Migrasi `h9i0j1k2l3m4`.
- **State machine** sesuai PRD: proyek `draft → submitted_to_client → client_approved/rejected → finance_processing → final` (ditolak → perbaiki → kirim ulang); internal `draft → finance_processing → final` (finalisasi langsung dari draft tetap didukung).
- **Approval klien ber-token tanpa akun**: `POST /payroll/runs/{id}/submit-to-client` menghasilkan link `/payroll/client/{token}` (token disimpan sebagai hash SHA-256, masa berlaku 1–90 hari, link baru mencabut yang lama). Endpoint publik read-only `GET /payroll/client/{token}` + keputusan `POST .../decision` (nama & catatan wajib; kedaluwarsa 410; sudah diputus 409). Semua tercatat di audit + notifikasi HR.
- **Guard ADR-0006 dieksekusi**: shell `/payroll` jadi OR (`hr_payroll` ATAU `operations_billing`, role operations/management/hr), mutasi divalidasi lisensi per `run_type` di service.
- **Generate slip proyek** hanya menarik karyawan yang ditempatkan di klien run tersebut.
- **Frontend Payroll**: pilih jenis payrol + klien saat buat run; badge status 6 state; aksi kontekstual per status (Kirim ke Klien / Mulai Proses Finance / Finalisasi) + callout link approval dengan tombol salin URL.
- Tes: lifecycle internal & proyek lengkap, tolak→perbaiki→kirim ulang, token kedaluwarsa/terpakai, guard lisensi per jenis.

### Added — Rates ber-versi untuk pajak, BPJS, billing, bank fee (NFR §11)

- **Tabel rate ber-versi** (`pph21_configs`, `bpjs_configs`, `billing_tax_configs`, `bank_fee_configs`) dengan `effective_from` — tarif terpisah dari kode, versi dicatat per periode agar laporan historis konsisten. Migrasi `g1h2i3j4k5l6` (seed 2025-01-01 dari konstanta kode).
- **Payroll & BPJS memakai DB**: `TaxProfile.from_db(db, effective_date)` dan `compute_contribution(db, effective_date)` → fallback ke konstanta bila DB kosong; snapshot `pph21_snapshot`/`bpjs_snapshot` disimpan di `payroll_runs` saat generate.
- **Billing**: `generate_invoice` memakai `billing_tax_configs` efektif per periode (PPN/PPh23/due_days) dengan fallback `finance/tax_config.py`.
- **Bank fee**: `POST/GET /rates/bank-fees` — potongan admin otomatis di slip gaji (non-Mandiri, default Rp 3.500, configurable per bank). Endpoint `GET /rates/{pph21,bpjs,billing}` list, `POST` buat versi baru (admin/finance/management).
- **CRUD rates**: `GET /rates/{pph21,bpjs,billing,bank-fees}` + `POST` (admin) — versi untuk tanggal yang sama ditolak 409.
- **Halaman "🧮 Tarif & Rate"** (`/rates`, role admin/finance/management): tab PPh21/BPJS/Billing/Bank Fee, tabel riwayat versi + form buat versi baru (bracket JSON), edit fee bank inline.
- **ADR-0006** — guard lisensi payrol per `run_type`: shell `/payroll` menjadi OR (`hr_payroll` ATAU `operations_billing`), mutasi divalidasi per objek; BPJS recap tetap any-of.

### Added — Fase 8: Absensi Harian (Clock-in/out)

- **Model harian `AttendanceRecord`** (`date`, `clock_in`, `clock_out`, `overtime_hours`, `status`, `source`, `notes`) dengan unique `(employee_id, date)`; kolom `employees.employment_type` (`internal/eksternal`, default eksternal). Migrasi `b4d5e6f7a8b9`.
- **Guard multi-app**: absensi dilindungi `require_any_licensed_app("hr_payroll", "operations_billing")` — cukup salah satu aplikasi berlisensi.
- **Input manual + agregasi otomatis**: `POST /attendance/records` upsert satu hari langsung menghitung ulang `AttendanceSummary` bulanan; angka berubah me-reset approval (`client_approved`).
- **Impor CSV mesin fingerprint**: template `GET /attendance/template` (delimiter `;`), upload `POST /attendance/import` mengembalikan `{inserted, updated, failed[]}` dengan laporan baris gagal.
- **Validasi dua jalur**: `POST /attendance/summaries/{id}/validate?lane=hr|klien` — internal divalidasi HR, eksternal divalidasi Operations/klien; endpoint legacy `/payroll/attendance/.../client-approval` kini menolak karyawan internal (422).
- **Integrasi ESS**: cuti/izin yang disetujui di portal otomatis membuat record harian ber-status `cuti/izin/sakit` (source `ess`, tidak menimpa record manual/impor).
- **Halaman Absensi** (`/attendance`, nav "📅 Absensi"): periode picker, rekap bulanan + tombol Validasi HR / Approval Klien, form input manual, panel impor CSV dengan tabel baris gagal, daftar record harian.
- Tes: CRUD + agregasi, dua jalur, impor CSV dengan baris gagal, template, sinkron cuti ESS.

### Added — Fase 7: View Papan, Callout & Properti Notion (bagian 3 dari 3)

- **View papan/kanban Pipeline**: toggle "Tabel | Papan" di halaman Pipeline; kolom per tahapan dengan jumlah lead + total nilai potensi, kartu lead dengan tombol pindah tahap cepat (←/→) dan dropdown tahapan.
- **Primitif komponen ala Notion** (`src/components/notion.tsx`): `PageHeader` (emoji besar + judul), `CalloutBlock` (4 tone berwarna lembut), `PropertyRow`/`PropertiesPanel` (properti metadata dengan pemisah putus-putus).
- **Properti metadata pada halaman detail**: detail lead terpilih dan header karyawan terpilih kini memakai panel properti ala Notion; reminder kontrak berubah menjadi callout warning.
- Fase 7 selesai penuh (entitlement, guard, launcher, design system, kanban pipeline + kandidat, properti & emoji judul).

### Added — Fase 7: Design System Notion-style (bagian 2 dari 3)

- **Token desain**: font Inter, teks hangat `#37352F`, border/hover sangat halus, radius kecil, sidebar abu lembut (`#f7f6f3`) — semua via CSS variables di `index.css`.
- **Dark mode paralel** dengan toggle 🌙/☀️ di sidebar (tersimpan di localStorage); aturan retro-fit memetakan kelas slate-* lama agar seluruh halaman ikut gelap tanpa rewrite per file.
- **Shell baru**: sidebar workspace dengan grup per aplikasi berlisensi (aksen warna khas tiap app pada item aktif), topbar breadcrumb (Workspace / App / Halaman + emoji), tombol ⌘K.
- **Command palette ⌘K**: cari & lompat ke halaman/aplikasi apa pun, navigasi panah + Enter, termasuk aksi ganti tema.
- Irisan tersisa Fase 7 (polish): view papan (kanban pipeline), callout block, properti metadata ala Notion.

### Added — Fase 7: Entitlement Multi-App (bagian 1 dari 3)

- **App registry** (`app/core/apps.py`): 7 aplikasi portofolio (Sales CRM, Recruitment, HR & Payroll, Operations & Billing, Finance & Accounting, E-Sign, AI Add-on) dengan metadata, dependensi, dan pemetaan prefix route — single source of truth.
- **Lisensi per tenant**: tabel `tenant_app_licenses` (status `trial/aktif/kedaluwarsa`, trial 14 hari sekali per aplikasi). Migrasi `a1b2c3d4e5f6`; tenant lama di-seed paket penuh.
- **Guard backend 403**: endpoint aplikasi tanpa lisensi ditolak; dipasang via `include_router(dependencies=[...])`. Tenant provisioning baru kini mulai tanpa lisensi — admin mengaktifkan trial mandiri dari menu Aplikasi; tenant default/dev tetap full package.
- **API**: `GET /apps` (nav dinamis + launcher), `POST /apps/{key}/trial` (admin/management), `GET|PATCH /platform/tenants/{id}/licenses/{app_key}` (platform admin).
- **Frontend**: halaman "Aplikasi" (launcher + upsell trial 14 hari), nav sidebar dinamis mengikuti lisensi, editor lisensi per tenant di halaman platform.
- Tes: pemetaan registry, guard 403 + pemulihan, alur trial/provisioning/expiry.

> Irisan berikutnya Fase 7: design system Notion-style (shell baru, ⌘K, dark mode) — sesi terpisah.

### Added — Lampiran Surat Sakit, Koreksi Absensi, dan Email Notifikasi

- **Lampiran pengajuan cuti**: karyawan dapat mengunggah berkas pendukung (mis. surat dokter, maks. 10 MB) pada pengajuan berstatus menunggu via `POST /me/leave-requests/{id}/attachment`; unduh lewat `/me/.../attachment/download-url` (karyawan) atau `/employees/leave-requests/{id}/attachment/download-url` (HR). Migrasi `e8b4c7d1a952`.
- **Koreksi absensi oleh karyawan**: alur ajukan → approval HR. Karyawan mengusulkan angka hadir/lembur per periode (`POST /me/attendance-corrections`); saat disetujui angka diterapkan ke rekap absensi dan approval klien di-reset agar diverifikasi ulang. Duplikat pending per periode ditolak. Migrasi `f9c2e6b8d314`.
- **Email notifikasi (opsional)**: isi `SMTP_HOST` (+ port/user/password/from) untuk meneruskan notifikasi keputusan/pengajuan ke email penerima; dikirim fire-and-forget di thread terpisah, gagal SMTP tidak memengaruhi bisnis. Tanpa SMTP_HOST fitur nonaktif.
- UI: kartu "Koreksi Absensi" di Portal Saya; tabel "Koreksi Absensi (Portal)" di halaman Karyawan; tombol lampiran di kedua sisi.
- Tes: alur lampiran (upload/unduh/isolasi/kunci setelah diputus) dan koreksi absensi (approve menerapkan angka, reset approval klien, duplikat 409).

### Added — Notifikasi & Ekspor CSV

- Modul `notifications` (tabel `notifications`, migrasi `d6e3f2a8c471`) dengan endpoint `/me/notifications`: daftar, unread-count, tandai dibaca per item, dan read-all.
- Pengajuan cuti/izin kini menotifikasi semua akun admin & HR tenant; keputusan HR (setujui/tolak) menotifikasi karyawan pemohon lewat portal.
- Ekspor CSV untuk HR di `/employees/reports/*` (pola sama dengan ekspor BPJS, delimiter `;`):
  - `GET /employees/reports/leave?year=` — rekap pengajuan cuti satu tahun.
  - `GET /employees/reports/attendance?year=&month=` — rekap kehadiran/lembur.
- Tombol unduh CSV di kartu "Pengajuan Cuti / Izin" halaman Karyawan; kartu "Notifikasi" di Portal Saya.

### Added — Jatah Cuti Tahunan (kuota)

- Model `LeaveBalance` (per karyawan per tahun) + migrasi `c5d1f8a9b263`.
- HR: `POST|GET /employees/{id}/leave-balance` untuk mengatur/melihat jatah; UI form di halaman Karyawan.
- Approval cuti tahunan otomatis memotong kuota dan ditolak (422) bila sisa tidak cukup; izin/sakit/unpaid bebas kuota; tanpa baris balance, approval tidak dibatasi (opt-in HR).
- Portal: kartu "Sisa Cuti Tahunan" via `GET /me/leave-balance`.
- Tes: alur potong kuota, penolakan melebihi jatah, kenaikan jatah, proteksi jatah di bawah pemakaian.

### Added — Portal Self-Service Karyawan (v2)

- Modul backend `ess` dengan endpoint `/api/v1/me/*`:
  - `GET /me/profile` — data pribadi karyawan.
  - `GET /me/contracts`, `GET /me/contracts/{id}/download-url` — kontrak kerja.
  - `GET /me/documents`, `GET /me/documents/{id}/download-url` — dokumen HR.
  - `GET /me/payslips` — slip gaji dari payroll run final saja.
  - `GET /me/attendance` — rekap kehadiran bulanan sendiri.
  - `POST|GET /me/leave-requests`, `POST /me/leave-requests/{id}/cancel` — pengajuan cuti/izin beserta pembatalan saat masih menunggu.
- Endpoint HR di `/api/v1/employees/*`:
  - `PATCH /employees/{id}` kini menerima `user_id` untuk menaut/melepas akun login self-service (validasi role, tenant, dan kepemilikan).
  - `GET /employees/selfservice-accounts` — daftar akun role karyawan yang belum tertaut.
  - `GET /employees/leave-requests?status=` dan `PATCH /employees/leave-requests/{id}/decision` — approval cuti/izin.
- Halaman frontend **Portal Saya** (`/portal-saya`) untuk role `karyawan`: profil, kontrak, dokumen, slip gaji, rekap kehadiran, form cuti/izin, dan ganti password sendiri. Login role karyawan langsung diarahkan ke portal.
- Halaman **Karyawan**: kartu "Akun Portal Karyawan" (aktifkan/lepas tautan) dan tabel "Pengajuan Cuti / Izin" (setujui/tolak).
- Migrasi: `a7f2d94c1e58` (kolom `employees.user_id`), `b3c8e5a2f741` (tabel `leave_requests`).
- Tes: `backend/tests/test_ess.py` mencakup isolasi data antar karyawan, blokir platform_admin, alur cuti lengkap, dan tautan akun via HR.

### Security

- Semua endpoint `/me/*` hanya melayani data milik akun login (resolusi via `Employee.user_id`), tanpa parameter employee_id dari klien; akses lintas karyawan mengembalikan 404.
- Unduhan dokumen/kontrak lewat portal diverifikasi kepemilikannya dan tercatat sebagai event audit (`ess.*`).

## [0.2.0]

### Added

- Modul HRD, Payroll (+ mesin PPh21 TER/Pasal 17), BPJS, E-Sign, Akunting, Finance, Audit, AI (RAG kontrak & forecast).
- Multi-tenant shared-schema dengan RLS PostgreSQL dan middleware konteks tenant.
- Platform admin: provisioning tenant via `/platform/*`.
