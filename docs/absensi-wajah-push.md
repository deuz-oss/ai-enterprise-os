# Absensi mobile: lokasi palsu, pengenalan wajah, notifikasi push

Tiga fitur anti-curang dan notifikasi untuk absensi GPS + selfie. Semuanya
**nonaktif sampai dikonfigurasi**, kecuali penolakan lokasi palsu yang langsung
aktif. Tanpa konfigurasi, absensi berjalan persis seperti sebelumnya.

## 1. Lokasi palsu (aktif otomatis)

- App Android mengirim `is_mocked` dan `accuracy` dari GPS HP. Lokasi tiruan
  (aplikasi fake GPS / "mock location" di opsi developer) ditolak di HP dan di
  server, dan tercatat di audit (`attendance.mock_location_blocked`).
- Perpindahan mustahil (lebih cepat dari `ATTENDANCE_MAX_SPEED_KMH`, bawaan
  250 km/jam, sejak absen terakhir) dan akurasi GPS > 500 m **tidak ditolak**,
  hanya ditandai di `attendance_records.anomaly_note`. HR/Ops mendapat
  notifikasi berjudul "Perlu dicek", dan halaman Absensi menampilkan label
  "Perlu dicek".
- Catatan: HP yang sudah di-root bisa menyembunyikan tanda mock location.
  Deteksi ini menutup cara curang yang umum, bukan semua cara.
- Matikan penolakan dengan `ATTENDANCE_REJECT_MOCK_LOCATION=false`.

## 2. Pengenalan wajah (self-hosted, perlu disiapkan)

Selfie dicocokkan dengan wajah yang didaftarkan karyawan sendiri. Pencocokan
memakai **CompreFace** (open source) yang dipasang di server milik perusahaan,
jadi foto wajah tidak dikirim ke layanan pihak ketiga.

Yang perlu disiapkan:

1. Jalankan CompreFace di server sendiri (Docker Compose, butuh RAM ± 4 GB).
   Panduan: https://github.com/exadel-inc/CompreFace
2. Di dashboard CompreFace buat aplikasi dan layanan **Recognition**, salin
   API key-nya.
3. Isi `.env` backend:
   ```
   FACE_RECOGNITION_PROVIDER=compreface
   FACE_RECOGNITION_URL=http://compreface-server:8000
   FACE_RECOGNITION_API_KEY=<api key layanan Recognition>
   FACE_MATCH_THRESHOLD=0.9
   FACE_RECOGNITION_MODE=flag   # atau block
   ```
4. Mulai dengan mode `flag` (wajah tidak cocok hanya ditandai) selama beberapa
   minggu untuk melihat skor nyata, baru pertimbangkan `block`.

Alur karyawan: app Android > Absensi Saya > kartu "Daftarkan wajah" >
membaca teks persetujuan > Setuju > foto wajah. Karyawan bisa menghapus data
wajahnya kapan saja (tombol "Hapus"), dan absensi tetap bisa tanpa wajah.

Perilaku:
- Karyawan yang belum mendaftar tidak diverifikasi.
- Server wajah mati tidak pernah memblokir absensi; record ditandai
  "Verifikasi wajah gagal".
- Mode `block`: wajah tidak cocok ditolak dan tercatat di audit
  (`attendance.face_mismatch_blocked`); selfie yang ditolak tidak disimpan.

### UU PDP (UU 27/2022): yang perlu dicek pengacara

Data wajah untuk identifikasi adalah data biometrik, termasuk **data pribadi
yang bersifat spesifik**. Kode ini sudah:

- meminta persetujuan eksplisit sebelum mendaftar, dengan teks yang tampil di
  app (`FACE_CONSENT_TEXT` di `backend/app/modules/ess/service.py`), dan
  menyimpan waktu serta versi teks yang disetujui (`face_enrollments`);
- memberi jalan menarik persetujuan dan menghapus data (`DELETE /me/face`);
- tetap menyediakan absensi tanpa wajah bagi yang tidak setuju;
- menyimpan data wajah di server sendiri, bukan layanan pihak ketiga.

Yang belum dan perlu ditinjau ahli hukum sebelum dipakai:

- Teks persetujuan di app (draf, belum ditinjau pengacara). Bila diubah, naikkan
  `FACE_CONSENT_VERSION`.
- Kebijakan privasi perusahaan/klien perlu menyebut pemrosesan data biometrik,
  tujuan, lama penyimpanan, dan hak karyawan.
- Penilaian dampak pelindungan data (DPIA), yang diwajibkan UU PDP untuk
  pemrosesan data pribadi spesifik.
- Siapa pengendali data (perusahaan outsourcing atau klien) dan perjanjian
  pemrosesan datanya.
- Penghapusan data wajah saat karyawan keluar (belum otomatis).

## 3. Notifikasi push (perlu akun Firebase)

Setiap notifikasi in-app (cuti disetujui, absensi perlu dicek, dll.) juga
dikirim sebagai push ke HP penerima lewat Firebase Cloud Messaging.

Yang perlu disiapkan:

1. Buat project di Firebase console (gratis untuk FCM) dan tambahkan app
   Android dengan package `id.aeos.aeos_mobile`.
2. **Untuk app** (nilai publik, bukan rahasia): di GitHub repo > Settings >
   Secrets and variables > Actions > Variables, isi `FCM_API_KEY`,
   `FCM_APP_ID`, `FCM_SENDER_ID`, `FCM_PROJECT_ID` dari Project settings >
   General > app Android. Workflow "Mobile APK" memasukkannya saat build.
   File `google-services.json` tidak diperlukan.
3. **Untuk server** (rahasia): Project settings > Service accounts > Generate
   new private key. Simpan file JSON di server (jangan di-commit), lalu isi:
   ```
   FCM_PROJECT_ID=<project id>
   FCM_SERVICE_ACCOUNT_FILE=/path/rahasia/firebase-sa.json
   ```

App mendaftarkan token perangkat setelah login dan melepasnya saat logout.
Token yang sudah tidak berlaku dihapus otomatis.
