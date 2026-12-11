import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import 'config.dart';
import 'models.dart';

/// Thrown for API-level errors (server returned {ok:false, error:...}).
class ApiException implements Exception {
  final String message;
  final int statusCode;
  const ApiException(this.message, this.statusCode);
  @override
  String toString() => message;
}

/// Thin client for the Smart Attendance REST API (/api/v1).
///
/// - Stores access/refresh tokens in SharedPreferences.
/// - Automatically refreshes the access token once on a 401 and retries.
class ApiService {
  static const _kAccessToken = 'access_token';
  static const _kRefreshToken = 'refresh_token';
  static const _kUserJson = 'user_json';

  String? _accessToken;
  String? _refreshToken;
  AppUser? _user;

  AppUser? get currentUser => _user;
  bool get isLoggedIn => _accessToken != null && _user != null;

  /// Restore a previous session (called at app start).
  Future<void> loadSession() async {
    final prefs = await SharedPreferences.getInstance();
    _accessToken = prefs.getString(_kAccessToken);
    _refreshToken = prefs.getString(_kRefreshToken);
    final userJson = prefs.getString(_kUserJson);
    if (userJson != null) {
      try {
        _user =
            AppUser.fromJson(jsonDecode(userJson) as Map<String, dynamic>);
      } catch (_) {
        _user = null;
      }
    }
    if (_accessToken == null || _user == null) {
      _accessToken = null;
      _refreshToken = null;
      _user = null;
    }
  }

  Future<void> _persist() async {
    final prefs = await SharedPreferences.getInstance();
    if (_accessToken != null) {
      await prefs.setString(_kAccessToken, _accessToken!);
    } else {
      await prefs.remove(_kAccessToken);
    }
    if (_refreshToken != null) {
      await prefs.setString(_kRefreshToken, _refreshToken!);
    } else {
      await prefs.remove(_kRefreshToken);
    }
    if (_user != null) {
      await prefs.setString(
        _kUserJson,
        jsonEncode({
          'user_id': _user!.userId,
          'university_id': _user!.universityId,
          'full_name': _user!.fullName,
          'email': _user!.email,
          'role': _user!.role,
        }),
      );
    } else {
      await prefs.remove(_kUserJson);
    }
  }

  Future<void> logout() async {
    _accessToken = null;
    _refreshToken = null;
    _user = null;
    await _persist();
  }

  Uri _uri(String path) => Uri.parse('${AppConfig.baseUrl}$path');

  Map<String, String> _headers({bool auth = true}) => {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        if (auth && _accessToken != null)
          'Authorization': 'Bearer $_accessToken',
      };

  /// Core request helper: unwraps {ok, data} / {ok:false, error}.
  /// On 401 (when auth is used) it tries one token refresh and retries once.
  Future<dynamic> _request(
    String method,
    String path, {
    Map<String, dynamic>? body,
    bool auth = true,
    bool isRetry = false,
  }) async {
    final http.Response res;
    try {
      final future = method == 'GET'
          ? http.get(_uri(path), headers: _headers(auth: auth))
          : http.post(_uri(path),
              headers: _headers(auth: auth),
              body: body == null ? null : jsonEncode(body));
      res = await future.timeout(const Duration(seconds: 20));
    } on TimeoutException {
      throw const ApiException(
          'Request timed out. Check the server address in settings.', 0);
    } catch (_) {
      throw const ApiException(
          'Cannot reach the server. Check your connection and API address.',
          0);
    }

    if (res.statusCode == 401 && auth && !isRetry && _refreshToken != null) {
      final refreshed = await _tryRefresh();
      if (refreshed) {
        return _request(method, path, body: body, auth: auth, isRetry: true);
      }
    }

    Map<String, dynamic> decoded = {};
    try {
      decoded = jsonDecode(res.body) as Map<String, dynamic>;
    } catch (_) {
      // Non-JSON response (e.g. HTML error page from a proxy).
    }
    if (decoded['ok'] == true) return decoded['data'];
    final message = decoded['error']?.toString() ??
        'Server error (${res.statusCode}). Please try again.';
    throw ApiException(message, res.statusCode);
  }

  Future<bool> _tryRefresh() async {
    try {
      final res = await http.post(
        _uri('/auth/refresh'),
        headers: _headers(auth: false),
        body: jsonEncode({'refresh_token': _refreshToken}),
      );
      if (res.statusCode != 200) return false;
      final decoded = jsonDecode(res.body) as Map<String, dynamic>;
      if (decoded['ok'] != true) return false;
      final data = decoded['data'] as Map<String, dynamic>;
      _accessToken = data['access_token']?.toString();
      await _persist();
      return _accessToken != null;
    } catch (_) {
      return false;
    }
  }
  // ---------------------------------------------------------------------------
  // Endpoints
  // ---------------------------------------------------------------------------

  Future<AppUser> login(String email, String password) async {
    final data = await _request('POST', '/auth/login',
        body: {'email': email.trim(), 'password': password}, auth: false);
    final map = data as Map<String, dynamic>;
    _accessToken = map['access_token']?.toString();
    _refreshToken = map['refresh_token']?.toString();
    _user = AppUser.fromJson(map['user'] as Map<String, dynamic>);
    await _persist();
    return _user!;
  }

  Future<AppUser> me() async {
    final data = await _request('GET', '/me');
    _user = AppUser.fromJson(data as Map<String, dynamic>);
    await _persist();
    return _user!;
  }

  Future<List<Course>> courses() async {
    final data = await _request('GET', '/courses') as List;
    return data
        .map((e) => Course.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Map<String, dynamic>> startLecture(
      int courseId, int duration) async {
    final data = await _request('POST', '/lectures',
        body: {'course_id': courseId, 'duration': duration});
    return data as Map<String, dynamic>;
  }

  Future<List<Lecture>> lectures() async {
    final data = await _request('GET', '/lectures') as List;
    return data
        .map((e) => Lecture.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Map<String, dynamic>> checkIn(String code) async {
    final data = await _request(
        'POST', '/attendance/check-in', body: {'code': code.trim()});
    return data as Map<String, dynamic>;
  }

  Future<List<RecentAttendance>> recentAttendance() async {
    final data = await _request('GET', '/attendance/recent') as List;
    return data
        .map((e) => RecentAttendance.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<AppNotification>> notifications() async {
    final data = await _request('GET', '/notifications') as List;
    return data
        .map((e) => AppNotification.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<void> markNotificationRead(int notificationId) async {
    await _request('POST', '/notifications/$notificationId/read', body: {});
  }

  Future<List<AbsenceStat>> absenceStats() async {
    final data = await _request('GET', '/stats/absence') as List;
    return data
        .map((e) => AbsenceStat.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Weekly schedule (student: enrolled courses, doctor: own, admin: all).
  Future<List<WeeklySchedule>> weeklySchedule() async {
    final data = await _request('GET', '/weekly-schedule') as List;
    return data
        .map((e) => WeeklySchedule.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Live attendance sessions the student can check into right now.
  Future<List<ActiveSession>> activeSessions() async {
    final data = await _request('GET', '/sessions/active') as List;
    return data
        .map((e) => ActiveSession.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Absence alerts (20% warning / 25% deprivation) derived from stats.
  Future<List<AbsenceAlert>> absenceAlerts() async {
    final stats = await absenceStats();
    return stats
        .map(AbsenceAlert.fromStat)
        .whereType<AbsenceAlert>()
        .toList();
  }

  /// Liveness probe used by the settings screen to verify connectivity.
  Future<bool> healthCheck() async {
    try {
      final res = await http
          .get(_uri('/health'), headers: _headers(auth: false))
          .timeout(const Duration(seconds: 10));
      return res.statusCode == 200;
    } catch (_) {
      return false;
    }
  }
}
