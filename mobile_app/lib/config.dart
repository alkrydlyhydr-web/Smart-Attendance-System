/// Runtime configuration for the Smart Attendance mobile app.
///
/// Override the API base URL at build/run time, e.g.:
///   flutter run --dart-define=API_BASE_URL=https://attendance.university.edu/api/v1
///   flutter build apk --release --dart-define=API_BASE_URL=https://...
///
/// Defaults:
///  - Android emulator -> 10.0.2.2 maps to the host machine's localhost.
///  - Physical device / desktop / web -> change via --dart-define (use your
///    PC's LAN IP for local testing, e.g. http://192.168.1.50:5000/api/v1).
class AppConfig {
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:5000/api/v1',
  );

  static const String appName = 'نظام الحضور الذكي';
  static const String universityName = 'جامعة الحضارة';
}
