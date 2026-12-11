import 'package:flutter/material.dart';

import 'api_service.dart';
import 'models.dart';
import 'theme.dart';

String _err(Object e) =>
    e is ApiException ? e.message : 'حدث خطأ غير متوقع. حاول مرة أخرى.';

/// Weekly schedule page (Sun–Thu) for student / doctor / admin.
class WeeklySchedulePage extends StatefulWidget {
  final ApiService api;
  const WeeklySchedulePage({super.key, required this.api});

  @override
  State<WeeklySchedulePage> createState() => _WeeklySchedulePageState();
}

class _WeeklySchedulePageState extends State<WeeklySchedulePage> {
  Future<List<WeeklySchedule>>? _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.weeklySchedule();
  }

  void _reload() => setState(() => _future = widget.api.weeklySchedule());

  Widget _tile(WeeklySchedule w) => Card(
        child: ListTile(
          leading: CircleAvatar(
            backgroundColor: AppColors.primary,
            child: Text(
              w.dayOfWeek >= 0 && w.dayOfWeek < 5
                  ? WeeklySchedule.dayNames[w.dayOfWeek][0]
                  : '?',
              style: const TextStyle(
                  color: Colors.white, fontWeight: FontWeight.bold),
            ),
          ),
          title: Text('${w.courseCode} — ${w.courseName}',
              style: const TextStyle(fontWeight: FontWeight.w600)),
          subtitle: Text(
            '${w.dayName} • ${w.timeRange}'
            '${w.room != null ? ' • ${w.room}' : ''}'
            '${w.batch != null ? ' • شعبة ${w.batch}' : ''}'
            '${w.doctorName != null ? '\nالدكتور: ${w.doctorName}' : ''}',
          ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: () async {
        _reload();
        await _future;
      },
      child: FutureBuilder<List<WeeklySchedule>>(
        future: _future,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return ListView(children: [
              Padding(
                padding: const EdgeInsets.all(24),
                child: Column(children: [
                  Text(_err(snapshot.error!), textAlign: TextAlign.center),
                  const SizedBox(height: 12),
                  OutlinedButton(onPressed: _reload, child: const Text('إعادة المحاولة')),
                ]),
              ),
            ]);
          }
          final items = snapshot.data ?? const <WeeklySchedule>[];
          if (items.isEmpty) {
            return ListView(children: const [
              Padding(
                padding: EdgeInsets.all(32),
                child: Text(
                  'لا توجد محاضرات مجدولة في جدولك الأسبوعي بعد.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.black54),
                ),
              ),
            ]);
          }
          return ListView(
            padding: const EdgeInsets.only(top: 8, bottom: 24),
            children: items.map(_tile).toList(),
          );
        },
      ),
    );
  }
}


/// Active attendance sessions (student): tap to check in with the shown code.
class ActiveSessionsPage extends StatefulWidget {
  final ApiService api;
  const ActiveSessionsPage({super.key, required this.api});

  @override
  State<ActiveSessionsPage> createState() => _ActiveSessionsPageState();
}

class _ActiveSessionsPageState extends State<ActiveSessionsPage> {
  Future<List<ActiveSession>>? _future;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _future = widget.api.activeSessions();
  }

  void _reload() => setState(() => _future = widget.api.activeSessions());

  Future<void> _checkIn(ActiveSession s) async {
    if (s.alreadyCheckedIn || _busy) return;
    setState(() => _busy = true);
    try {
      await widget.api.checkIn(s.code);
      _reload();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
        content: Text('تم تسجيل حضورك بنجاح ✅'),
        backgroundColor: AppColors.success,
      ));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text(_err(e)),
        backgroundColor: AppColors.danger,
      ));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _tile(ActiveSession s) => Card(
        color: s.alreadyCheckedIn ? null : AppColors.primaryDark,
        child: ListTile(
          leading: Icon(
            s.alreadyCheckedIn ? Icons.check_circle_rounded : Icons.qr_code_2_rounded,
            color: s.alreadyCheckedIn ? AppColors.success : Colors.white,
          ),
          title: Text(
            '${s.courseCode} — ${s.courseName}',
            style: TextStyle(
              fontWeight: FontWeight.w600,
              color: s.alreadyCheckedIn ? null : Colors.white,
            ),
          ),
          subtitle: Text(
            s.alreadyCheckedIn
                ? 'تم تسجيل حضورك ✅'
                : 'الكود: ${s.code} • ينتهي في ${s.expiresAt ?? ''}'
                  '${s.doctorName != null ? '\nالدكتور: ${s.doctorName}' : ''}',
            style: TextStyle(color: s.alreadyCheckedIn ? null : Colors.white70),
          ),
          trailing: s.alreadyCheckedIn
              ? null
              : ElevatedButton(
                  onPressed: _busy ? null : () => _checkIn(s),
                  child: const Text('تسجيل الآن'),
                ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: () async {
        _reload();
        await _future;
      },
      child: FutureBuilder<List<ActiveSession>>(
        future: _future,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return ListView(children: [
              Padding(
                padding: const EdgeInsets.all(24),
                child: Column(children: [
                  Text(_err(snapshot.error!), textAlign: TextAlign.center),
                  const SizedBox(height: 12),
                  OutlinedButton(onPressed: _reload, child: const Text('إعادة المحاولة')),
                ]),
              ),
            ]);
          }
          final items = snapshot.data ?? const <ActiveSession>[];
          if (items.isEmpty) {
            return ListView(children: const [
              Padding(
                padding: EdgeInsets.all(32),
                child: Text(
                  'لا توجد جلسات حضور مفتوحة الآن 🎉',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.black54),
                ),
              ),
            ]);
          }
          return ListView(
            padding: const EdgeInsets.only(top: 8, bottom: 24),
            children: items.map(_tile).toList(),
          );
        },
      ),
    );
  }
}
