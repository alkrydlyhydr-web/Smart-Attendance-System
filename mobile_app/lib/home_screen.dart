import 'package:flutter/material.dart';

import 'api_service.dart';
import 'config.dart';
import 'doctor_screens.dart';
import 'login_screen.dart';
import 'models.dart';
import 'student_screens.dart';
import 'theme.dart';
import 'weekly_screens.dart';

/// Role-based home shell.
/// - student: Check-in / Notifications / Absence tabs
/// - doctor:  Sessions tab
/// - admin:   overview (courses + recent lectures, read-only)
class HomeScreen extends StatefulWidget {
  final ApiService api;
  const HomeScreen({super.key, required this.api});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _index = 0;

  AppUser get _user => widget.api.currentUser!;

  List<Widget> _pages() {
    switch (_user.role) {
      case 'doctor':
        return [
          DoctorHomePage(api: widget.api),
          WeeklySchedulePage(api: widget.api),
        ];
      case 'admin':
        return [_AdminOverviewPage(api: widget.api)];
      default: // student
        return [
          StudentHomePage(api: widget.api),
          ActiveSessionsPage(api: widget.api),
          WeeklySchedulePage(api: widget.api),
          NotificationsPage(api: widget.api),
          AbsenceStatsPage(api: widget.api),
        ];
    }
  }

  List<Widget> _destinations() {
    switch (_user.role) {
      case 'doctor':
        return const [
          NavigationDestination(
              icon: Icon(Icons.qr_code_2_rounded), label: 'الجلسات'),
          NavigationDestination(
              icon: Icon(Icons.calendar_month_rounded), label: 'الجدول الأسبوعي'),
        ];
      case 'admin':
        return const [
          NavigationDestination(
              icon: Icon(Icons.admin_panel_settings_rounded),
              label: 'نظرة عامة'),
        ];
      default:
        return const [
          NavigationDestination(
              icon: Icon(Icons.fact_check_rounded), label: 'التحضير'),
          NavigationDestination(
              icon: Icon(Icons.live_tv_rounded), label: 'جلسات نشطة'),
          NavigationDestination(
              icon: Icon(Icons.calendar_month_rounded), label: 'الجدول الأسبوعي'),
          NavigationDestination(
              icon: Icon(Icons.notifications_rounded),
              label: 'الإشعارات'),
          NavigationDestination(
              icon: Icon(Icons.bar_chart_rounded), label: 'الغياب'),
        ];
    }
  }

  Future<void> _logout() async {
    await widget.api.logout();
    if (!mounted) return;
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute(builder: (_) => LoginScreen(api: widget.api)),
      (_) => false,
    );
  }

  Future<void> _showProfile() async {
    final user = _user;
    await showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              CircleAvatar(
                radius: 26,
                backgroundColor: AppColors.primary,
                child: Text(
                  user.fullName.isNotEmpty
                      ? user.fullName[0].toUpperCase()
                      : '?',
                  style: const TextStyle(
                      color: Colors.white,
                      fontSize: 22,
                      fontWeight: FontWeight.bold),
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(user.fullName,
                        style: const TextStyle(
                            fontSize: 18, fontWeight: FontWeight.w600)),
                    Text(user.email,
                        style: const TextStyle(color: Colors.black54)),
                  ],
                ),
              ),
            ]),
            const SizedBox(height: 16),
            _infoRow('Role', roleLabel(user.role)),
            _infoRow('University ID', user.universityId ?? '—'),
            _infoRow('Server', AppConfig.baseUrl),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton.icon(
                onPressed: () {
                  Navigator.of(ctx).pop();
                  _logout();
                },
                icon: const Icon(Icons.logout_rounded),
                label: const Text('Sign out'),
                style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.danger),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _infoRow(String label, String value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Row(
          children: [
            SizedBox(
                width: 120,
                child: Text(label,
                    style: const TextStyle(color: Colors.black54))),
            Expanded(child: Text(value)),
          ],
        ),
      );
  @override
  Widget build(BuildContext context) {
    final pages = _pages();
    final destinations = _destinations();
    final safeIndex = _index.clamp(0, pages.length - 1);
    return Scaffold(
      appBar: AppBar(
        title: const Text('جامعة الحضارة'),
        actions: [
          IconButton(
            icon: const Icon(Icons.account_circle_rounded),
            tooltip: 'الملف الشخصي',
            onPressed: _showProfile,
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Container(
              color: AppColors.primaryDark,
              padding: const EdgeInsets.fromLTRB(20, 4, 20, 16),
              child: Text(
                'Hello, ${_user.fullName}  •  ${roleLabel(_user.role)}',
                style: const TextStyle(color: Colors.white, fontSize: 15),
              ),
            ),
            Expanded(child: pages[safeIndex]),
          ],
        ),
      ),
      bottomNavigationBar: destinations.length > 1
          ? NavigationBar(
              selectedIndex: safeIndex,
              onDestinationSelected: (i) => setState(() => _index = i),
              destinations: destinations,
            )
          : null,
    );
  }
}

/// Read-only admin overview: all courses + recent lectures (web dashboard
/// remains the primary admin tool; this mirrors it on mobile).
class _AdminOverviewPage extends StatefulWidget {
  final ApiService api;
  const _AdminOverviewPage({required this.api});

  @override
  State<_AdminOverviewPage> createState() => _AdminOverviewPageState();
}

class _AdminOverviewPageState extends State<_AdminOverviewPage> {
  Future<List<Course>>? _coursesFuture;
  Future<List<Lecture>>? _lecturesFuture;

  @override
  void initState() {
    super.initState();
    _coursesFuture = widget.api.courses();
    _lecturesFuture = widget.api.lectures();
  }

  Future<void> _refresh() async {
    setState(() {
      _coursesFuture = widget.api.courses();
      _lecturesFuture = widget.api.lectures();
    });
    await _coursesFuture;
    await _lecturesFuture;
  }

  Widget _sectionTitle(String t) => Padding(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 4),
        child: Text(t,
            style:
                const TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
      );

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _refresh,
      child: ListView(
        padding: const EdgeInsets.only(bottom: 24),
        children: [
          _sectionTitle('All courses'),
          FutureBuilder<List<Course>>(
            future: _coursesFuture,
            builder: (context, snapshot) {
              if (snapshot.connectionState == ConnectionState.waiting) {
                return const Padding(
                    padding: EdgeInsets.all(24),
                    child: Center(child: CircularProgressIndicator()));
              }
              if (snapshot.hasError) {
                return Padding(
                    padding: const EdgeInsets.all(20),
                    child: Text(snapshot.error.toString()));
              }
              final items = snapshot.data ?? const <Course>[];
              if (items.isEmpty) {
                return const Padding(
                    padding: EdgeInsets.all(20),
                    child: Text('No courses yet.'));
              }
              return Column(
                children: items
                    .map((c) => Card(
                          child: ListTile(
                            leading: const CircleAvatar(
                              backgroundColor: AppColors.primary,
                              child: Icon(Icons.book_rounded,
                                  color: Colors.white, size: 18),
                            ),
                            title: Text(
                                '${c.courseCode} — ${c.courseName}',
                                style: const TextStyle(
                                    fontWeight: FontWeight.w600)),
                            subtitle: Text(
                                'Max absence rate: ${c.maxAbsenceRate.toStringAsFixed(0)}%'),
                          ),
                        ))
                    .toList(),
              );
            },
          ),
          _sectionTitle('Recent lectures'),
          FutureBuilder<List<Lecture>>(
            future: _lecturesFuture,
            builder: (context, snapshot) {
              if (snapshot.connectionState == ConnectionState.waiting) {
                return const Padding(
                    padding: EdgeInsets.all(24),
                    child: Center(child: CircularProgressIndicator()));
              }
              if (snapshot.hasError) {
                return Padding(
                    padding: const EdgeInsets.all(20),
                    child: Text(snapshot.error.toString()));
              }
              final items = snapshot.data ?? const <Lecture>[];
              if (items.isEmpty) {
                return const Padding(
                    padding: EdgeInsets.all(20),
                    child: Text('No lectures yet.'));
              }
              return Column(
                children: items
                    .map((l) => Card(
                          child: ListTile(
                            leading: const CircleAvatar(
                              backgroundColor: Colors.black26,
                              child: Icon(Icons.history_rounded,
                                  color: Colors.white, size: 18),
                            ),
                            title: Text(l.courseCode,
                                style: const TextStyle(
                                    fontWeight: FontWeight.w600)),
                            subtitle: Text(
                                '${l.lectureDate ?? ''} • ${l.status} • code ${l.code}'),
                          ),
                        ))
                    .toList(),
              );
            },
          ),
        ],
      ),
    );
  }
}
