/// Konfigurasi global aplikasi mobile.
library;

/// URL API default.
///
/// - Android emulator: `http://10.0.2.2:8000/api/v1` (loopback host)
/// - iOS simulator / perangkat di jaringan yang sama: `http://<IP-LAN>:8000/api/v1`
const String kDefaultApiUrl = String.fromEnvironment(
  'AEOS_API_URL',
  defaultValue: 'http://10.0.2.2:8000/api/v1',
);

/// Firebase Cloud Messaging (notifikasi push). Semua kosong = push nonaktif
/// dan app tetap jalan normal. Nilainya dari project Firebase perusahaan
/// (Project settings > General > app Android), diisi saat build:
/// `--dart-define=FCM_API_KEY=... --dart-define=FCM_APP_ID=...`
/// `--dart-define=FCM_SENDER_ID=... --dart-define=FCM_PROJECT_ID=...`
const String kFcmApiKey = String.fromEnvironment('FCM_API_KEY');
const String kFcmAppId = String.fromEnvironment('FCM_APP_ID');
const String kFcmSenderId = String.fromEnvironment('FCM_SENDER_ID');
const String kFcmProjectId = String.fromEnvironment('FCM_PROJECT_ID');

bool get kFcmConfigured =>
    kFcmApiKey.isNotEmpty &&
    kFcmAppId.isNotEmpty &&
    kFcmSenderId.isNotEmpty &&
    kFcmProjectId.isNotEmpty;
