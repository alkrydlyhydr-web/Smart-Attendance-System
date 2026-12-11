import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'api_service.dart';
import 'home_screen.dart';
import 'login_screen.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final api = ApiService();
  await api.loadSession();
  runApp(SmartAttendanceApp(api: api));
}

class SmartAttendanceApp extends StatelessWidget {
  final ApiService api;
  const SmartAttendanceApp({super.key, required this.api});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      locale: const Locale('ar'),
      supportedLocales: const [Locale('ar'), Locale('en')],
      // Arabic Material/Cupertino localizations (required by TextField etc.
      // when the app locale is Arabic; without these Flutter shows the red
      // "No MaterialLocalizations found" error screen.)
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      // Arabic RTL interface (جامعة الحضارة)
      title: 'جامعة الحضارة - نظام الحضور الذكي',
      debugShowCheckedModeBanner: false,
      theme: buildAppTheme(),
      home: api.isLoggedIn ? HomeScreen(api: api) : LoginScreen(api: api),
    );
  }
}
