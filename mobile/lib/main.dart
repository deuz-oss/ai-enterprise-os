import 'package:flutter/material.dart';

import 'api/api_client.dart';
import 'push/push_service.dart';
import 'screens/home_shell.dart';
import 'screens/login_screen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await ApiClient.instance.loadSession();
  await PushService.instance.init();
  if (ApiClient.instance.isLoggedIn) {
    // Tidak ditunggu: izin notifikasi & pendaftaran token berjalan di latar.
    PushService.instance.registerCurrentUser();
  }
  runApp(const AeosMobileApp());
}

class AeosMobileApp extends StatelessWidget {
  const AeosMobileApp({super.key});

  @override
  Widget build(BuildContext context) {
    final seed = Colors.indigo;
    return MaterialApp(
      title: 'AEOS Mobile',
      scaffoldMessengerKey: scaffoldMessengerKey,
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: seed),
        useMaterial3: true,
        inputDecorationTheme: const InputDecorationTheme(
          border: OutlineInputBorder(),
          isDense: true,
        ),
      ),
      home:
          ApiClient.instance.isLoggedIn ? const HomeShell() : const LoginScreen(),
    );
  }
}
