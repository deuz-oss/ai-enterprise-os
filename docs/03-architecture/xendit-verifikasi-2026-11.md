# Verifikasi adapter Xendit (2026-11-29)

Audit 2026-11-11 Top-20 #8: `core/payment/xendit.py` bertumpu pada 9 asumsi
"TODO verifikasi Xendit". Pemeriksaan ini dilakukan **tanpa akun Xendit**:
membaca dokumentasi publik, lalu mengunci bentuk request & parsing webhook
dengan tes tanpa jaringan (`backend/tests/test_xendit_contract.py`).
Semua yang butuh panggilan sungguhan tetap ditandai di bawah.

Sumber yang dibaca (2026-11-29):

- https://docs.xendit.co/apidocs/create-payment-request
- https://docs.xendit.co/apidocs/get-payment-request
- https://docs.xendit.co/docs/migrate-payment-api-v2-to-v3
- https://docs.xendit.co/apidocs/create-customer-request
- https://docs.xendit.co/apidocs/get-customer-id
- https://docs.xendit.co/apidocs/create-payment-token
- https://archive.developers.xendit.co/api-reference/customers/customer-object/
- https://archive.developers.xendit.co/api-reference/

## Temuan utama

Adapter ditulis untuk **Payments API v2** (`/v2/payment_methods`,
`POST /payment_requests`). Panduan migrasi resmi menyebut v2 digantikan
**v3** dengan nama berbeda:

| v2 (kode sekarang) | v3 |
|---|---|
| `POST /v2/payment_methods` | `POST /v3/payment_tokens` (`api-version: 2024-11-11`) |
| `POST /payment_requests` | `POST /v3/payment_requests` (`api-version: 2024-11-11`) |
| `amount` | `request_amount` |
| `payment_method_id` | `payment_token_id` (+ `type: "PAY"`) |
| id charge `id` | `payment_request_id` |
| webhook `payment.succeeded` / `payment.failed` | `payment.capture` / `payment.failure` |
| webhook `payment_method.activated` | `payment_token.activation` (juga `.expiry`, `.failure`) |

Dokumen **tidak** menyebut tanggal penghentian v2 atau larangan v2 untuk
merchant baru. Pindah ke v3 adalah keputusan terpisah yang perlu diuji di
sandbox; belum dilakukan.

## Status per asumsi

| # | Asumsi | Status | Tindakan di kode |
|---|---|---|---|
| 1 | `POST /customers`, `type=BUSINESS`, `business_detail` | **Terkonfirmasi**. `business_name` maks 50 karakter | Nama dipotong 50 (dulu 255) |
| 2 | Header `API-VERSION` di Customers | **Terkonfirmasi**: `api-version` = `2020-10-31` atau `2020-05-19` | Header dipatok `2020-10-31` |
| 3 | `GET /customers?reference_id=` | **Sebagian**: hanya di dokumen arsip (versi 2020-05-19), respons berupa array | Menerima array maupun `{data: [...]}`; `idempotency-key` (terdokumentasi, opsional) dikirim saat membuat customer |
| 4 | v2 vs v3 untuk metode bayar | **Terjawab**: v3 `payment_tokens` adalah pengganti | Belum migrasi (lihat di atas) |
| 5 | Field kartu ber-token `card.card_information.token_id`, letak 3DS | **Belum**: halaman v2 tidak terbaca | Tetap TODO sandbox |
| 6 | `POST /v2/payment_methods/{id}/expire` | **Belum** | Tetap TODO sandbox |
| 7 | MIT kartu tanpa 3DS ulang, limit GoPay tokenized, `idempotency-key` di payment request | **Belum**; `idempotency-key` tidak tercantum di halaman create v3 | Tetap TODO sandbox |
| 8 | `GET /payment_requests?reference_id=` + `data: [...]` | **Sebagian**: endpoint list v3 ada, filter & bentuk respons tidak tercantum | Tetap TODO sandbox |
| 9 | Field tampilan kartu/e-wallet | **Sebagian**: `masked_card_number`, `expiry_month`, `expiry_year`, `network` terkonfirmasi di v3 di bawah `channel_properties.card_details` | `extract_display` membaca jalur v2 dan v3 |
| — | Nama event webhook | **Terjawab** (tabel di atas) | Parser menerima nama v2 dan v3 |
| — | Header `webhook-id` untuk dedup, `x-callback-token` | **Terkonfirmasi** di dokumen arsip | Tidak berubah |
| — | `payment_request_id` di payload webhook `payment.*` | **Belum**: ada di objek payment request, payload webhook tidak terbaca | Parser membaca `payment_request_id` lalu `id` |

Perubahan perilaku kecil: status payment request v3 `CANCELED` dan
`EXPIRED` kini dipetakan ke `failed` (dulu jatuh ke `pending`), `AUTHORIZED`
dan `ACCEPTING_PAYMENTS` ke `pending`.

## Sebelum billing komersial aktif (butuh akun sandbox)

1. Putuskan v2 atau v3. Bila v3: ganti `create_payment_method` ke
   `/v3/payment_tokens`, `charge_saved_method` ke `/v3/payment_requests`
   dengan `request_amount`/`payment_token_id`/`type=PAY`.
2. Uji ujung ke ujung di sandbox: simpan kartu (Xendit.js + 3DS), simpan
   GoPay, charge auto-reload (MIT), expire metode bayar, cari charge per
   `reference_id` setelah timeout, dan setiap webhook (rekam payload asli
   sebagai fixture tes).
3. Pastikan `idempotency-key` dihormati di endpoint charge yang dipakai;
   bila tidak, andalkan `reference_id` unik + rekonsiliasi.
4. Belum dibaca: https://docs.xendit.co/apidocs/payment-webhook-notification
   dan halaman "Get customers list" di docs.xendit.co.
