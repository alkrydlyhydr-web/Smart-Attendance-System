import 'package:flutter/material.dart';

import 'api_service.dart';
import 'models.dart';
import 'theme.dart';

String _err(Object e) =>
    e is ApiException ? e.message : 'Unexpected error. Please try again.';

/// Student home: enter the 6-digit lecture code + recent attendance list.
class StudentHomePage extends StatefulWidget {
  final ApiService api;
  const StudentHomePage({super.key, required this.api});

  @override
  State<StudentHomePage> createState() => _StudentHomePageState();
}

class _StudentHomePageState extends State<StudentHomePage> {
  final _codeCtrl = TextEditingController();
  final _formKey = GlobalKey<FormState>();
  bool _checkingIn = false;
  Future<List<RecentAttendance>>? _recentFuture;

  @override
  void initState() {
    super.initState();
    _recentFuture = widget.api.recentAttendance();
  }

  @override
  void dispose() {
    _codeCtrl.dispose();
    super.dispose();
  }

  void _reload() => setState(() {
        _recentFuture = widget.api.recentAttendance();
      });

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _checkingIn = true);
    try {
      await widget.api.checkIn(_codeCtrl.text);
      _codeCtrl.clear();
      _reload();
      if (!mounted) return;
      showDialog<void>(
        context: context,
        builder: (_) => AlertDialog(
          title: const Row(children: [
            Icon(Icons.check_circle, color: AppColors.success),
            SizedBox(width: 8),
            Text('Checked in'),
          ]),
          content:
              const Text('Your attendance was recorded successfully.'),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(),
              child: const Text('OK'),
            ),
          ],
        ),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
            content: Text(_err(e)), backgroundColor: AppColors.danger),
      );
    } finally {
      if (mounted) setState(() => _checkingIn = false);
    }
  }
  Widget _checkInCard() => Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Row(children: [
                  Icon(Icons.qr_code_2_rounded, color: AppColors.primary),
                  SizedBox(width: 8),
                  Text('Check in to a lecture',
                      style: TextStyle(
                          fontSize: 18, fontWeight: FontWeight.w600)),
                ]),
                const SizedBox(height: 8),
                const Text(
                  'Enter the 6-digit code shown by your doctor.',
                  style: TextStyle(color: Colors.black54),
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _codeCtrl,
                  keyboardType: TextInputType.number,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                      fontSize: 24,
                      letterSpacing: 6,
                      fontWeight: FontWeight.bold),
                  decoration: const InputDecoration(
                    labelText: 'Lecture code',
                    prefixIcon: Icon(Icons.pin_rounded),
                    counterText: '',
                  ),
                  maxLength: 6,
                  validator: (v) {
                    final t = (v ?? '').trim();
                    if (t.length != 6 || int.tryParse(t) == null) {
                      return 'Enter the 6-digit code';
                    }
                    return null;
                  },
                  onFieldSubmitted: (_) => _submit(),
                ),
                const SizedBox(height: 16),
                ElevatedButton.icon(
                  onPressed: _checkingIn ? null : _submit,
                  icon: _checkingIn
                      ? const SizedBox(
                          height: 18,
                          width: 18,
                          child: CircularProgressIndicator(
                              color: Colors.white, strokeWidth: 2.5))
                      : const Icon(Icons.check_rounded),
                  label: const Text('Confirm attendance'),
                ),
              ],
            ),
          ),
        ),
      );
  Widget _recentTile(RecentAttendance r) {
    final present = r.status == 'present';
    return Card(
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor:
              present ? AppColors.success : AppColors.danger,
          child: Icon(present ? Icons.check : Icons.close,
              color: Colors.white, size: 18),
        ),
        title: Text('${r.courseCode} — ${r.courseName}',
            style: const TextStyle(fontWeight: FontWeight.w600)),
        subtitle: Text(r.recordedAt ?? ''),
        trailing: Chip(
          label: Text(present ? 'Present' : 'Absent',
              style: const TextStyle(color: Colors.white, fontSize: 12)),
          backgroundColor:
              present ? AppColors.success : AppColors.danger,
          side: BorderSide.none,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: () async {
        _reload();
        await _recentFuture;
      },
      child: ListView(
        padding: const EdgeInsets.only(top: 8, bottom: 24),
        children: [
          _checkInCard(),
          const Padding(
            padding: EdgeInsets.fromLTRB(20, 16, 20, 4),
            child: Text('Recent attendance',
                style: TextStyle(
                    fontSize: 17, fontWeight: FontWeight.w600)),
          ),
          FutureBuilder<List<RecentAttendance>>(
            future: _recentFuture,
            builder: (context, snapshot) {
              if (snapshot.connectionState == ConnectionState.waiting) {
                return const Padding(
                  padding: EdgeInsets.all(32),
                  child: Center(child: CircularProgressIndicator()),
                );
              }
              if (snapshot.hasError) {
                return Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    children: [
                      Text(_err(snapshot.error!),
                          textAlign: TextAlign.center),
                      const SizedBox(height: 12),
                      OutlinedButton(
                          onPressed: _reload,
                          child: const Text('Retry')),
                    ],
                  ),
                );
              }
              final items = snapshot.data ?? const <RecentAttendance>[];
              if (items.isEmpty) {
                return const Padding(
                  padding: EdgeInsets.all(24),
                  child: Text('No attendance records yet.',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: Colors.black54)),
                );
              }
              return Column(
                children: items.map(_recentTile).toList(),
              );
            },
          ),
        ],
      ),
    );
  }
}

/// Student notifications list (tap to mark as read).
class NotificationsPage extends StatefulWidget {
  final ApiService api;
  const NotificationsPage({super.key, required this.api});

  @override
  State<NotificationsPage> createState() => _NotificationsPageState();
}

class _NotificationsPageState extends State<NotificationsPage> {
  Future<List<AppNotification>>? _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.notifications();
  }

  void _reload() => setState(() => _future = widget.api.notifications());

  Future<void> _markRead(AppNotification n) async {
    if (n.isRead) return;
    try {
      await widget.api.markNotificationRead(n.notificationId);
      _reload();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text(_err(e)), backgroundColor: AppColors.danger));
    }
  }
  Widget _tile(AppNotification n) => Card(
        child: ListTile(
          onTap: () => _markRead(n),
          leading: Icon(
            n.isRead
                ? Icons.notifications_none_rounded
                : Icons.notifications_active_rounded,
            color: n.isRead ? Colors.black38 : AppColors.primary,
          ),
          title: Text(n.message,
              style: TextStyle(
                  fontWeight:
                      n.isRead ? FontWeight.normal : FontWeight.w600)),
          subtitle: Text(n.createdAt ?? ''),
          trailing: n.isRead
              ? null
              : const Chip(
                  label: Text('New',
                      style: TextStyle(color: Colors.white, fontSize: 11)),
                  backgroundColor: AppColors.warning,
                  side: BorderSide.none,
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
      child: FutureBuilder<List<AppNotification>>(
        future: _future,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return ListView(children: [
              Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    Text(_err(snapshot.error!),
                        textAlign: TextAlign.center),
                    const SizedBox(height: 12),
                    OutlinedButton(
                        onPressed: _reload,
                        child: const Text('Retry')),
                  ],
                ),
              ),
            ]);
          }
          final items = snapshot.data ?? const <AppNotification>[];
          if (items.isEmpty) {
            return ListView(children: const [
              Padding(
                padding: EdgeInsets.all(32),
                child: Text('No notifications yet.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Colors.black54)),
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

/// Student absence statistics per course with progress bars.
class AbsenceStatsPage extends StatefulWidget {
  final ApiService api;
  const AbsenceStatsPage({super.key, required this.api});

  @override
  State<AbsenceStatsPage> createState() => _AbsenceStatsPageState();
}

class _AbsenceStatsPageState extends State<AbsenceStatsPage> {
  Future<List<AbsenceStat>>? _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.absenceStats();
  }

  void _reload() => setState(() => _future = widget.api.absenceStats());

  Widget _statCard(AbsenceStat s) {
    final rate = s.absenceRate.clamp(0.0, 100.0);
    final color = s.isAtRisk ? AppColors.danger : AppColors.primary;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text('${s.courseCode} — ${s.courseName}',
                      style: const TextStyle(
                          fontWeight: FontWeight.w600, fontSize: 15)),
                ),
                Chip(
                  label: Text(
                      s.isAtRisk ? 'At risk' : 'OK',
                      style: const TextStyle(
                          color: Colors.white, fontSize: 11)),
                  backgroundColor: color,
                  side: BorderSide.none,
                ),
              ],
            ),
            const SizedBox(height: 10),
            ClipRRect(
              borderRadius: BorderRadius.circular(8),
              child: LinearProgressIndicator(
                value: rate / 100,
                minHeight: 10,
                backgroundColor: Colors.black12,
                valueColor: AlwaysStoppedAnimation<Color>(color),
              ),
            ),
            const SizedBox(height: 10),
            Text(
              'Absence: ${rate.toStringAsFixed(1)}% of ${s.totalLectures} lectures '
              '(${s.absentCount} absent / ${s.presentCount} present) — limit ${s.maxAbsenceRate.toStringAsFixed(0)}%',
              style: const TextStyle(color: Colors.black54, fontSize: 13),
            ),
            if (s.isAtRisk)
              const Padding(
                padding: EdgeInsets.only(top: 6),
                child: Text(
                  'Warning: absence reached the maximum allowed rate.',
                  style: TextStyle(
                      color: AppColors.danger,
                      fontWeight: FontWeight.w600,
                      fontSize: 13),
                ),
              ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: () async {
        _reload();
        await _future;
      },
      child: FutureBuilder<List<AbsenceStat>>(
        future: _future,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return ListView(children: [
              Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    Text(_err(snapshot.error!),
                        textAlign: TextAlign.center),
                    const SizedBox(height: 12),
                    OutlinedButton(
                        onPressed: _reload,
                        child: const Text('Retry')),
                  ],
                ),
              ),
            ]);
          }
          final items = snapshot.data ?? const <AbsenceStat>[];
          if (items.isEmpty) {
            return ListView(children: const [
              Padding(
                padding: EdgeInsets.all(32),
                child: Text('No courses enrolled yet.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Colors.black54)),
              ),
            ]);
          }
          return ListView(
            padding: const EdgeInsets.only(top: 8, bottom: 24),
            children: items.map(_statCard).toList(),
          );
        },
      ),
    );
  }
}


