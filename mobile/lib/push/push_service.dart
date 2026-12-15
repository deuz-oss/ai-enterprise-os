import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../config.dart';

/// Kunci global supaya notifikasi yang datang saat app terbuka bisa
/// ditampilkan sebagai SnackBar dari mana saja.
final GlobalKey<ScaffoldMessengerState> scaffoldMessengerKey =
    GlobalKey<ScaffoldMessengerState>();

/// Notifikasi push lewat Firebase Cloud Messaging.
///
/// Tanpa konfigurasi FCM (dart-define kosong) semua method diam saja,
/// jadi build tanpa akun Firebase tetap berjalan normal.
class PushService {
  PushService._();
  static final PushService instance = PushService._();

  bool _ready = false;
  String? _token;
  StreamSubscription<String>? _refreshSub;

  /// Inisialisasi Firebase sekali saat app dibuka. Gagal = push nonaktif.
  Future<void> init() async {
    if (!kFcmConfigured || _ready) return;
    try {
      await Firebase.initializeApp(
        options: const FirebaseOptions(
          apiKey: kFcmApiKey,
          appId: kFcmAppId,
          messagingSenderId: kFcmSenderId,
          projectId: kFcmProjectId,
        ),
      );
      FirebaseMessaging.onMessage.listen((RemoteMessage message) {
        final n = message.notification;
        if (n == null) return;
        scaffoldMessengerKey.currentState?.showSnackBar(
          SnackBar(content: Text([n.title, n.body].whereType<String>().join('\n'))),
        );
      });
      _ready = true;
    } catch (_) {
      _ready = false;
    }
  }

  /// Minta izin notifikasi lalu daftarkan token perangkat ke server.
  /// Dipanggil setelah login (dan saat app dibuka dalam keadaan login).
  Future<void> registerCurrentUser() async {
    if (!_ready || !ApiClient.instance.isLoggedIn) return;
    try {
      await FirebaseMessaging.instance.requestPermission();
      final token = await FirebaseMessaging.instance.getToken();
      if (token == null) return;
      await _send(token);
      await _refreshSub?.cancel();
      _refreshSub = FirebaseMessaging.instance.onTokenRefresh.listen(_send);
    } catch (_) {
      // Push best-effort: gagal daftar tidak mengganggu pemakaian app.
    }
  }

  Future<void> _send(String token) async {
    if (!ApiClient.instance.isLoggedIn) return;
    _token = token;
    await ApiClient.instance.post('/me/notifications/devices', {
      'token': token,
      'platform': 'android',
    });
  }

  /// Lepas token saat logout supaya HP ini tidak menerima push akun lama.
  Future<void> unregister() async {
    if (!_ready) return;
    await _refreshSub?.cancel();
    _refreshSub = null;
    final token = _token;
    if (token == null) return;
    try {
      await ApiClient.instance.post('/me/notifications/devices/remove', {'token': token});
    } catch (_) {
      // Server tidak terjangkau: token tetap dihapus lokal.
    }
    _token = null;
  }
}
