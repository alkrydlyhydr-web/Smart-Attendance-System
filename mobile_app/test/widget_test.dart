import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:smart_attendance/api_service.dart';
import 'package:smart_attendance/main.dart';

void main() {
  testWidgets('App boots to the login screen when signed out',
      (WidgetTester tester) async {
    SharedPreferences.setMockInitialValues({});
    final api = ApiService();
    await api.loadSession();
    await tester.pumpWidget(SmartAttendanceApp(api: api));
    await tester.pump();
    expect(find.text('Smart Attendance'), findsWidgets);
    expect(find.text('Sign In'), findsOneWidget);
  });
}
