// Data models mirroring the /api/v1 JSON responses.

class AppUser {
  final int userId;
  final String? universityId;
  final String fullName;
  final String email;
  final String role; // admin | doctor | student

  const AppUser({
    required this.userId,
    this.universityId,
    required this.fullName,
    required this.email,
    required this.role,
  });

  factory AppUser.fromJson(Map<String, dynamic> j) => AppUser(
        userId: (j['user_id'] as num?)?.toInt() ?? 0,
        universityId: j['university_id']?.toString(),
        fullName: j['full_name']?.toString() ?? '',
        email: j['email']?.toString() ?? '',
        role: j['role']?.toString() ?? 'student',
      );
}

class Course {
  final int courseId;
  final String courseCode;
  final String courseName;
  final double maxAbsenceRate;

  const Course({
    required this.courseId,
    required this.courseCode,
    required this.courseName,
    this.maxAbsenceRate = 25,
  });

  factory Course.fromJson(Map<String, dynamic> j) => Course(
        courseId: (j['course_id'] as num?)?.toInt() ?? 0,
        courseCode: j['course_code']?.toString() ?? '',
        courseName: j['course_name']?.toString() ?? '',
        maxAbsenceRate: (j['max_absence_rate'] as num?)?.toDouble() ?? 25,
      );
}

class Lecture {
  final int lectureId;
  final String courseCode;
  final String code;
  final String? lectureDate;
  final String? expiresAt;
  final String status;

  const Lecture({
    required this.lectureId,
    required this.courseCode,
    required this.code,
    this.lectureDate,
    this.expiresAt,
    required this.status,
  });

  factory Lecture.fromJson(Map<String, dynamic> j) => Lecture(
        lectureId: (j['lecture_id'] as num?)?.toInt() ?? 0,
        courseCode: j['course_code']?.toString() ?? '',
        code: j['code']?.toString() ?? '',
        lectureDate: j['lecture_date']?.toString(),
        expiresAt: j['expires_at']?.toString(),
        status: j['status']?.toString() ?? '',
      );
}

class AppNotification {
  final int notificationId;
  final String message;
  final bool isRead;
  final String? createdAt;

  const AppNotification({
    required this.notificationId,
    required this.message,
    required this.isRead,
    this.createdAt,
  });

  factory AppNotification.fromJson(Map<String, dynamic> j) => AppNotification(
        notificationId: (j['notification_id'] as num?)?.toInt() ?? 0,
        message: j['message']?.toString() ?? '',
        isRead: j['is_read'] == true,
        createdAt: j['created_at']?.toString(),
      );
}

class AbsenceStat {
  final String courseCode;
  final String courseName;
  final int totalLectures;
  final int presentCount;
  final int absentCount;
  final double absenceRate;
  final double maxAbsenceRate;

  const AbsenceStat({
    required this.courseCode,
    required this.courseName,
    required this.totalLectures,
    required this.presentCount,
    required this.absentCount,
    required this.absenceRate,
    required this.maxAbsenceRate,
  });

  factory AbsenceStat.fromJson(Map<String, dynamic> j) {
    final total = (j['total_lectures'] as num?)?.toInt() ?? 0;
    final absent = (j['absent_count'] as num?)?.toInt() ?? 0;
    // Server does not send present_count; derive it.
    final present = (j['present_count'] as num?)?.toInt() ??
        (total - absent).clamp(0, total);
    return AbsenceStat(
      courseCode: j['course_code']?.toString() ?? '',
      courseName: j['course_name']?.toString() ?? '',
      totalLectures: total,
      presentCount: present,
      absentCount: absent,
      absenceRate: (j['absence_rate'] as num?)?.toDouble() ?? 0,
      maxAbsenceRate: (j['max_absence_rate'] as num?)?.toDouble() ?? 25,
    );
  }

  bool get isAtRisk => absenceRate >= maxAbsenceRate;
}

class RecentAttendance {
  final int lectureId;
  final String courseCode;
  final String courseName;
  final String status;
  final String? recordedAt;

  const RecentAttendance({
    required this.lectureId,
    required this.courseCode,
    required this.courseName,
    required this.status,
    this.recordedAt,
  });

  factory RecentAttendance.fromJson(Map<String, dynamic> j) =>
      RecentAttendance(
        lectureId: (j['lecture_id'] as num?)?.toInt() ?? 0,
        courseCode: j['course_code']?.toString() ?? '',
        courseName: j['course_name']?.toString() ?? '',
        status: j['status']?.toString() ?? '',
        recordedAt: j['recorded_at']?.toString(),
      );
}


/// One weekly-schedule slot (Sun=0 .. Thu=4) from GET /weekly-schedule.
class WeeklySchedule {
  final int courseId;
  final String courseCode;
  final String courseName;
  final String? doctorName;
  final int dayOfWeek; // 0=Sunday .. 4=Thursday
  final String? startTime;
  final String? endTime;
  final String? room;
  final String? batch;

  const WeeklySchedule({
    required this.courseId,
    required this.courseCode,
    required this.courseName,
    this.doctorName,
    required this.dayOfWeek,
    this.startTime,
    this.endTime,
    this.room,
    this.batch,
  });

  factory WeeklySchedule.fromJson(Map<String, dynamic> j) => WeeklySchedule(
        courseId: (j['course_id'] as num?)?.toInt() ?? 0,
        courseCode: j['course_code']?.toString() ?? '',
        courseName: j['course_name']?.toString() ?? '',
        doctorName: j['doctor_name']?.toString(),
        dayOfWeek: (j['day_of_week'] as num?)?.toInt() ?? 0,
        startTime: j['start_time']?.toString(),
        endTime: j['end_time']?.toString(),
        room: j['room']?.toString(),
        batch: j['batch']?.toString(),
      );

  static const dayNames = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس'];

  String get dayName =>
      (dayOfWeek >= 0 && dayOfWeek < dayNames.length) ? dayNames[dayOfWeek] : '-';

  String get timeRange => '${startTime ?? '-'} – ${endTime ?? '-'}';
}

/// Live attendance session from GET /sessions/active (student check-in).
class ActiveSession {
  final int lectureId;
  final int courseId;
  final String courseCode;
  final String courseName;
  final String? doctorName;
  final String code;
  final String? expiresAt;
  final String? room;
  final String? batch;
  final bool alreadyCheckedIn;

  const ActiveSession({
    required this.lectureId,
    required this.courseId,
    required this.courseCode,
    required this.courseName,
    this.doctorName,
    required this.code,
    this.expiresAt,
    this.room,
    this.batch,
    this.alreadyCheckedIn = false,
  });

  factory ActiveSession.fromJson(Map<String, dynamic> j) => ActiveSession(
        lectureId: (j['lecture_id'] as num?)?.toInt() ?? 0,
        courseId: (j['course_id'] as num?)?.toInt() ?? 0,
        courseCode: j['course_code']?.toString() ?? '',
        courseName: j['course_name']?.toString() ?? '',
        doctorName: j['doctor_name']?.toString(),
        code: j['code']?.toString() ?? '',
        expiresAt: j['expires_at']?.toString(),
        room: j['room']?.toString(),
        batch: j['batch']?.toString(),
        alreadyCheckedIn: j['already_checked_in'] == true,
      );
}

/// Computed absence alert derived from [AbsenceStat] (20% early / 25% limit).
class AbsenceAlert {
  final String courseCode;
  final String courseName;
  final double absenceRate;
  final bool isDeprivation; // >= max rate (25%)
  final bool isWarning; // >= 20%

  const AbsenceAlert({
    required this.courseCode,
    required this.courseName,
    required this.absenceRate,
    required this.isDeprivation,
    required this.isWarning,
  });

  static AbsenceAlert? fromStat(AbsenceStat s) {
    if (s.absenceRate >= s.maxAbsenceRate) {
      return AbsenceAlert(
        courseCode: s.courseCode,
        courseName: s.courseName,
        absenceRate: s.absenceRate,
        isDeprivation: true,
        isWarning: false,
      );
    }
    if (s.absenceRate >= 20) {
      return AbsenceAlert(
        courseCode: s.courseCode,
        courseName: s.courseName,
        absenceRate: s.absenceRate,
        isDeprivation: false,
        isWarning: true,
      );
    }
    return null;
  }

  String get label => isDeprivation ? 'تجاوز حد الحرمان' : 'إنذار مبكر';
}
