import 'package:flutter/material.dart';

import 'api_service.dart';
import 'models.dart';
import 'theme.dart';

String _err(Object e) =>
    e is ApiException ? e.message : 'Unexpected error. Please try again.';

/// Doctor home: start an attendance session (course + duration) and see
/// the generated 6-digit code plus recent lectures.
class DoctorHomePage extends StatefulWidget {
  final ApiService api;
  const DoctorHomePage({super.key, required this.api});

  @override
  State<DoctorHomePage> createState() => _DoctorHomePageState();
}

class _DoctorHomePageState extends State<DoctorHomePage> {
  Course? _selectedCourse;
  int _duration = 10;
  bool _starting = false;
  String? _activeCode;
  String? _activeCourseLabel;
  Future<List<Course>>? _coursesFuture;
  Future<List<Lecture>>? _lecturesFuture;

  @override
  void initState() {
    super.initState();
    _coursesFuture = widget.api.courses();
    _lecturesFuture = widget.api.lectures();
  }

  void _reloadLectures() =>
      setState(() => _lecturesFuture = widget.api.lectures());

  Future<void> _startSession() async {
    final course = _selectedCourse;
    if (course == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
          content: Text('Please select a course first'),
          backgroundColor: AppColors.warning));
      return;
    }
    setState(() => _starting = true);
    try {
      final result = await widget.api.startLecture(course.courseId, _duration);
      final code = result['code']?.toString() ?? '';
      setState(() {
        _activeCode = code;
        _activeCourseLabel = '${course.courseCode} — ${course.courseName}';
      });
      _reloadLectures();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text('Session started. Code: $code'),
          backgroundColor: AppColors.success));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text(_err(e)), backgroundColor: AppColors.danger));
    } finally {
      if (mounted) setState(() => _starting = false);
    }
  }
  Widget _startCard() => Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Row(children: [
                Icon(Icons.play_circle_rounded, color: AppColors.primary),
                SizedBox(width: 8),
                Text('Start attendance session',
                    style: TextStyle(
                        fontSize: 18, fontWeight: FontWeight.w600)),
              ]),
              const SizedBox(height: 16),
              FutureBuilder<List<Course>>(
                future: _coursesFuture,
                builder: (context, snapshot) {
                  if (snapshot.connectionState == ConnectionState.waiting) {
                    return const Center(child: CircularProgressIndicator());
                  }
                  if (snapshot.hasError) {
                    return Text(_err(snapshot.error!),
                        style: const TextStyle(color: AppColors.danger));
                  }
                  final courses = snapshot.data ?? const <Course>[];
                  if (courses.isEmpty) {
                    return const Text(
                        'No courses assigned to you yet. Ask the admin to create one.',
                        style: TextStyle(color: Colors.black54));
                  }
                  _selectedCourse ??= courses.first;
                  return DropdownButtonFormField<Course>(
                    initialValue: _selectedCourse,
                    decoration: const InputDecoration(
                      labelText: 'Course',
                      prefixIcon: Icon(Icons.book_rounded),
                    ),
                    items: courses
                        .map((c) => DropdownMenuItem<Course>(
                              value: c,
                              child: Text('${c.courseCode} — ${c.courseName}'),
                            ))
                        .toList(),
                    onChanged: (c) => setState(() => _selectedCourse = c),
                  );
                },
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  const Expanded(
                    child: Text('Session duration',
                        style: TextStyle(fontWeight: FontWeight.w600)),
                  ),
                  ...[5, 10, 15, 30].map((d) => Padding(
                        padding: const EdgeInsets.only(left: 6),
                        child: ChoiceChip(
                          label: Text('$d min'),
                          selected: _duration == d,
                          onSelected: (_) => setState(() => _duration = d),
                        ),
                      )),
                ],
              ),
              const SizedBox(height: 16),
              ElevatedButton.icon(
                onPressed: _starting ? null : _startSession,
                icon: _starting
                    ? const SizedBox(
                        height: 18,
                        width: 18,
                        child: CircularProgressIndicator(
                            color: Colors.white, strokeWidth: 2.5))
                    : const Icon(Icons.qr_code_rounded),
                label: const Text('Generate session code'),
              ),
            ],
          ),
        ),
      );

  Widget _activeCodeCard() {
    if (_activeCode == null) return const SizedBox.shrink();
    return Card(
      color: AppColors.primaryDark,
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          children: [
            Text(_activeCourseLabel ?? '',
                style: const TextStyle(color: Colors.white70)),
            const SizedBox(height: 8),
            const Text('Share this code with your students',
                style: TextStyle(color: Colors.white)),
            const SizedBox(height: 10),
            Text(
              _activeCode!,
              style: const TextStyle(
                  color: Colors.white,
                  fontSize: 44,
                  fontWeight: FontWeight.bold,
                  letterSpacing: 10),
            ),
            Text('Valid for $_duration minutes',
                style: const TextStyle(color: Colors.white70)),
          ],
        ),
      ),
    );
  }
  Widget _lectureTile(Lecture l) {
    final active = l.status.toLowerCase() == 'active';
    return Card(
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor: active ? AppColors.success : Colors.black26,
          child: Icon(active ? Icons.play_arrow : Icons.check,
              color: Colors.white, size: 18),
        ),
        title: Text(l.courseCode,
            style: const TextStyle(fontWeight: FontWeight.w600)),
        subtitle: Text(
            '${l.lectureDate ?? ''} • Code ${l.code}${l.expiresAt != null ? ' • expires ${l.expiresAt}' : ''}'),
        trailing: Chip(
          label: Text(l.status,
              style: const TextStyle(color: Colors.white, fontSize: 11)),
          backgroundColor: active ? AppColors.success : Colors.black45,
          side: BorderSide.none,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: () async {
        _reloadLectures();
        await _lecturesFuture;
      },
      child: ListView(
        padding: const EdgeInsets.only(top: 8, bottom: 24),
        children: [
          _startCard(),
          _activeCodeCard(),
          const Padding(
            padding: EdgeInsets.fromLTRB(20, 16, 20, 4),
            child: Text('Recent sessions',
                style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
          ),
          FutureBuilder<List<Lecture>>(
            future: _lecturesFuture,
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
                          onPressed: _reloadLectures,
                          child: const Text('Retry')),
                    ],
                  ),
                );
              }
              final items = snapshot.data ?? const <Lecture>[];
              if (items.isEmpty) {
                return const Padding(
                  padding: EdgeInsets.all(24),
                  child: Text('No sessions yet.',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: Colors.black54)),
                );
              }
              return Column(children: items.map(_lectureTile).toList());
            },
          ),
        ],
      ),
    );
  }
}
