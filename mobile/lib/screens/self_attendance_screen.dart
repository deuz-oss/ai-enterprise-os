import 'dart:io';

import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';

import '../api/api_client.dart';

/// Absensi diri via mobile (Fase 8 lanjutan): clock-in/out wajib disertai
/// selfie kamera + koordinat GPS. Endpoint: POST /me/attendance/clock-{in,out}.
class SelfAttendanceScreen extends StatefulWidget {
  const SelfAttendanceScreen({super.key});

  @override
  State<SelfAttendanceScreen> createState() => _SelfAttendanceScreenState();
}

enum _ClockStep { idle, locating, camera, uploading }

class _SelfAttendanceScreenState extends State<SelfAttendanceScreen> {
  _ClockStep _step = _ClockStep.idle;
  String? _message;
  Position? _position;
  bool _isClockIn = true;
  Map<String, dynamic>? _face;
  bool _faceBusy = false;

  @override
  void initState() {
    super.initState();
    _loadFace();
  }

  Future<void> _loadFace() async {
    try {
      final data = await ApiClient.instance.get('/me/face') as Map<String, dynamic>;
      if (mounted) setState(() => _face = data);
    } on ApiException {
      // Server lama / akun tanpa data karyawan: kartu wajah disembunyikan.
    }
  }

  /// Daftar wajah: tampilkan teks persetujuan dari server dulu (UU PDP,
  /// data biometrik), baru buka kamera bila karyawan setuju.
  Future<void> _enrollFace() async {
    final face = _face;
    if (face == null) return;
    final agreed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Persetujuan data wajah'),
        content: SingleChildScrollView(child: Text(face['consent_text'] as String)),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Tidak setuju'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Setuju'),
          ),
        ],
      ),
    );
    if (agreed != true || !mounted) return;
    final picked = await ImagePicker().pickImage(
      source: ImageSource.camera,
      preferredCameraDevice: CameraDevice.front,
      imageQuality: 85,
    );
    if (picked == null || !mounted) return;
    setState(() => _faceBusy = true);
    try {
      final data = await ApiClient.instance.postMultipart(
        '/me/face',
        [await http.MultipartFile.fromPath('file', picked.path, filename: 'wajah.jpg')],
        fields: {'consent': 'true'},
      ) as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _face = data;
        _message = 'Wajah terdaftar. Selfie absensi akan dicocokkan dengan wajah ini.';
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _message = e.message);
    } finally {
      if (mounted) setState(() => _faceBusy = false);
    }
  }

  Future<void> _withdrawFace() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Hapus data wajah?'),
        content: const Text(
          'Data wajah Anda dihapus dari server dan selfie absensi tidak lagi '
          'dicocokkan. Absensi tetap bisa dengan selfie dan GPS.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Batal'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Hapus'),
          ),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    setState(() => _faceBusy = true);
    try {
      final data = await ApiClient.instance.delete('/me/face') as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _face = data;
        _message = 'Data wajah sudah dihapus.';
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _message = e.message);
    } finally {
      if (mounted) setState(() => _faceBusy = false);
    }
  }

  Widget _faceCard(BuildContext context) {
    final face = _face;
    if (face == null || face['enabled'] != true) return const SizedBox.shrink();
    final enrolled = face['enrolled'] == true;
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      child: ListTile(
        leading: Icon(enrolled ? Icons.face_retouching_natural : Icons.face_outlined),
        title: Text(enrolled ? 'Wajah terdaftar' : 'Daftarkan wajah'),
        subtitle: Text(
          enrolled
              ? 'Selfie absensi dicocokkan dengan wajah Anda.'
              : 'Perusahaan memakai pencocokan wajah untuk absensi.',
        ),
        trailing: _faceBusy
            ? const SizedBox(
                width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
            : TextButton(
                onPressed: enrolled ? _withdrawFace : _enrollFace,
                child: Text(enrolled ? 'Hapus' : 'Daftar'),
              ),
      ),
    );
  }

  Future<void> _startClock({required bool clockIn}) async {
    setState(() {
      _isClockIn = clockIn;
      _step = _ClockStep.locating;
      _message = null;
    });

    // 1) Izin lokasi + ambil posisi GPS
    LocationPermission permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }
    if (permission == LocationPermission.denied ||
        permission == LocationPermission.deniedForever) {
      setState(() {
        _step = _ClockStep.idle;
        _message = 'Izin lokasi ditolak — absensi butuh bukti GPS.';
      });
      return;
    }
    try {
      final position = await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.high,
      );
      if (!mounted) return;
      // Lokasi tiruan (aplikasi fake GPS / opsi developer) langsung ditolak;
      // server juga menolaknya bila dikirim.
      if (position.isMocked) {
        setState(() {
          _step = _ClockStep.idle;
          _message = 'Lokasi palsu terdeteksi. Matikan aplikasi pengubah '
              'lokasi (fake GPS) lalu coba lagi.';
        });
        return;
      }
      setState(() {
        _position = position;
        _step = _ClockStep.camera;
      });
    } catch (_) {
      setState(() {
        _step = _ClockStep.idle;
        _message = 'Gagal mengambil posisi GPS. Coba ke area terbuka.';
      });
      return;
    }

    // 2) Foto selfie via kamera
    try {
      final picked = await ImagePicker().pickImage(
        source: ImageSource.camera,
        preferredCameraDevice: CameraDevice.front,
        imageQuality: 70,
      );
      if (!mounted) return;
      if (picked == null) {
        setState(() => _step = _ClockStep.idle);
        return;
      }
      await _upload(File(picked.path));
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _step = _ClockStep.idle;
        _message = 'Kamera tidak tersedia atau izin ditolak.';
      });
    }
  }

  Future<void> _upload(File photo) async {
    setState(() => _step = _ClockStep.uploading);
    final pos = _position!;
    final direction = _isClockIn ? 'in' : 'out';
    try {
      final result = await ApiClient.instance.postMultipart(
        '/me/attendance/clock-$direction',
        [
          await http.MultipartFile.fromPath('file', photo.path,
              filename: 'selfie.jpg'),
        ],
        fields: {
          'latitude': pos.latitude.toStringAsFixed(6),
          'longitude': pos.longitude.toStringAsFixed(6),
          'is_mocked': pos.isMocked.toString(),
          'accuracy': pos.accuracy.toStringAsFixed(1),
        },
      ) as Map<String, dynamic>;
      if (!mounted) return;
      // Jam ditampilkan dalam zona waktu perangkat (respons server UTC).
      final local = DateTime.parse(result['time'].toString()).toLocal();
      final jam =
          '${local.hour.toString().padLeft(2, '0')}:${local.minute.toString().padLeft(2, '0')}';
      final late = (result['late_minutes'] as num?)?.toInt() ?? 0;
      final anomaly = result['anomaly'] as String?;
      setState(() {
        _step = _ClockStep.idle;
        _message = 'Clock-$direction tercatat pukul $jam · ${result['status']}'
            '${late > 0 ? ' ($late menit dari jam mulai shift)' : ''}'
            '${anomaly != null ? '\nDitandai untuk dicek HR: $anomaly' : ''}';
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _step = _ClockStep.idle;
        _message = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final busy = _step != _ClockStep.idle;
    return Scaffold(
      appBar: AppBar(title: const Text('Absensi Saya')),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Bukti absensi',
                        style: Theme.of(context).textTheme.titleMedium),
                    const SizedBox(height: 4),
                    const Text(
                      'Setiap clock-in/out mengirim selfie kamera depan dan '
                      'koordinat GPS sebagai bukti kehadiran. Rekap harian '
                      'divalidasi HR/Ops sebelum masuk payrol.',
                    ),
                    if (_position != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 8),
                        child: Text(
                          'GPS: ${_position!.latitude.toStringAsFixed(5)}, '
                          '${_position!.longitude.toStringAsFixed(5)}',
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ),
                  ],
                ),
              ),
            ),
            _faceCard(context),
            const SizedBox(height: 16),
            FilledButton.icon(
              icon: const Icon(Icons.login),
              label: const Text('Clock In'),
              onPressed: busy ? null : () => _startClock(clockIn: true),
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              icon: const Icon(Icons.logout),
              label: const Text('Clock Out'),
              onPressed: busy ? null : () => _startClock(clockIn: false),
            ),
            const SizedBox(height: 16),
            if (_step == _ClockStep.locating) const LinearProgressIndicator(),
            if (_step == _ClockStep.uploading) ...[
              const LinearProgressIndicator(),
              const SizedBox(height: 8),
              const Text('Mengunggah bukti absensi…', textAlign: TextAlign.center),
            ],
            if (_message != null)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(_message!, textAlign: TextAlign.center),
              ),
          ],
        ),
      ),
    );
  }
}
