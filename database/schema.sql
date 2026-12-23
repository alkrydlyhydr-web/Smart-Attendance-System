-- ============================================================
-- Smart Attendance System - Database Schema
-- Database: smart_attendance_db
-- Charset: utf8mb4
-- ============================================================

CREATE DATABASE IF NOT EXISTS smart_attendance_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE smart_attendance_db;

-- ------------------------------------------------------------
-- Drop tables in reverse dependency order (safe re-run)
-- ------------------------------------------------------------
DROP TABLE IF EXISTS weekly_schedule;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS excuses;
DROP TABLE IF EXISTS offline_checkins;
DROP TABLE IF EXISTS device_locks;
DROP TABLE IF EXISTS audit_log;
DROP TABLE IF EXISTS attendance;
DROP TABLE IF EXISTS lectures;
DROP TABLE IF EXISTS enrollments;
DROP TABLE IF EXISTS courses;
DROP TABLE IF EXISTS users;

-- ------------------------------------------------------------
-- Table: users
-- ------------------------------------------------------------
CREATE TABLE users (
    user_id        INT AUTO_INCREMENT PRIMARY KEY,
    university_id  INT NOT NULL UNIQUE,
    full_name      VARCHAR(120) NOT NULL,
    email          VARCHAR(150) NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,
    role           ENUM('admin', 'doctor', 'student') NOT NULL DEFAULT 'student',
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: courses
-- ------------------------------------------------------------
CREATE TABLE courses (
    course_id          INT AUTO_INCREMENT PRIMARY KEY,
    course_code        VARCHAR(30) NOT NULL UNIQUE,
    course_name        VARCHAR(150) NOT NULL,
    doctor_id          INT NOT NULL,
    max_absence_rate   DECIMAL(5, 2) NOT NULL DEFAULT 25.00,
    created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_courses_doctor
        FOREIGN KEY (doctor_id) REFERENCES users(user_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: weekly_schedule (weekly schedule Sun..Thu per course)
-- day_of_week: 0=Sunday, 1=Monday, 2=Tuesday, 3=Wednesday, 4=Thursday
-- AFTER courses, because it has FK to courses(course_id)
-- ------------------------------------------------------------
CREATE TABLE weekly_schedule (
    id INT AUTO_INCREMENT PRIMARY KEY,
    course_id INT NOT NULL,
    day_of_week TINYINT NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    room VARCHAR(50),
    batch VARCHAR(50) DEFAULT 'A',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ws_course FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE CASCADE,
    UNIQUE KEY uk_ws_course_day_start (course_id, day_of_week, start_time, end_time, room, batch)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: enrollments
-- ------------------------------------------------------------
CREATE TABLE enrollments (
    enrollment_id  INT AUTO_INCREMENT PRIMARY KEY,
    student_id     INT NOT NULL,
    course_id      INT NOT NULL,
    semester       VARCHAR(30) NOT NULL,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_enrollment UNIQUE (student_id, course_id),
    CONSTRAINT fk_enrollments_student
        FOREIGN KEY (student_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_enrollments_course
        FOREIGN KEY (course_id) REFERENCES courses(course_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: lectures
-- ------------------------------------------------------------
CREATE TABLE lectures (
    lecture_id     INT AUTO_INCREMENT PRIMARY KEY,
    course_id      INT NOT NULL,
    lecture_date   DATE NOT NULL,
    temp_code      VARCHAR(6) NOT NULL,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status         ENUM('active', 'closed') NOT NULL DEFAULT 'active',
    CONSTRAINT fk_lectures_course
        FOREIGN KEY (course_id) REFERENCES courses(course_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX idx_lectures_status (status),
    INDEX idx_lectures_code (temp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: attendance
-- UNIQUE constraint prevents duplicate check-in for same lecture
-- ------------------------------------------------------------
CREATE TABLE attendance (
    attendance_id  INT AUTO_INCREMENT PRIMARY KEY,
    lecture_id     INT NOT NULL,
    student_id     INT NOT NULL,
    status         ENUM('present', 'absent', 'late', 'excused') NOT NULL DEFAULT 'present',
    session_id     INT NOT NULL DEFAULT 0,
    device_id      VARCHAR(120) NULL,
    latitude       DECIMAL(10, 7) NULL,
    longitude      DECIMAL(10, 7) NULL,
    source         ENUM('web', 'api', 'offline_sync') NOT NULL DEFAULT 'web',
    recorded_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_attendance_student_lecture UNIQUE (student_id, lecture_id),
    CONSTRAINT fk_attendance_lecture
        FOREIGN KEY (lecture_id) REFERENCES lectures(lecture_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_attendance_student
        FOREIGN KEY (student_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX idx_attendance_device (lecture_id, device_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: notifications
-- ------------------------------------------------------------
CREATE TABLE notifications (
    notification_id  INT AUTO_INCREMENT PRIMARY KEY,
    student_id       INT NOT NULL,
    course_id        INT NOT NULL,
    message          TEXT NOT NULL,
    is_read          BOOLEAN NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_notifications_student
        FOREIGN KEY (student_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_notifications_course
        FOREIGN KEY (course_id) REFERENCES courses(course_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: device_locks (anti-tamper: 1 device -> 1 student per lecture)
-- ------------------------------------------------------------
CREATE TABLE device_locks (
    lock_id     INT AUTO_INCREMENT PRIMARY KEY,
    lecture_id  INT NOT NULL,
    student_id  INT NOT NULL,
    device_id   VARCHAR(120) NOT NULL,
    first_seen  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_device_lecture (lecture_id, device_id),
    CONSTRAINT fk_dl_lecture
        FOREIGN KEY (lecture_id) REFERENCES lectures(lecture_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_dl_student
        FOREIGN KEY (student_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: offline_checkins (offline sync queue from the mobile app)
-- ------------------------------------------------------------
CREATE TABLE offline_checkins (
    offline_id   INT AUTO_INCREMENT PRIMARY KEY,
    lecture_id   INT NOT NULL,
    student_id   INT NOT NULL,
    device_id    VARCHAR(120) NOT NULL,
    signed_at    DATETIME NOT NULL,
    signature    VARCHAR(255) NOT NULL,
    status       ENUM('pending', 'processed', 'rejected') NOT NULL DEFAULT 'pending',
    message      TEXT NULL,
    processed_at  TIMESTAMP NULL,
    processed_by  INT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_offline (lecture_id, student_id, device_id, signed_at),
    CONSTRAINT fk_off_lecture
        FOREIGN KEY (lecture_id) REFERENCES lectures(lecture_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_off_student
        FOREIGN KEY (student_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: audit_log (سجل التدقيق)
-- ------------------------------------------------------------
CREATE TABLE audit_log (
    log_id      INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NULL,
    action      VARCHAR(100) NOT NULL,
    table_name  VARCHAR(60) NOT NULL,
    record_id   INT NULL,
    details     TEXT NULL,
    ip          VARCHAR(45) NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_audit_created (created_at),
    INDEX idx_audit_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- Table: excuses (الأعذار الطبية والرسمية)
-- ------------------------------------------------------------
CREATE TABLE excuses (
    excuse_id   INT AUTO_INCREMENT PRIMARY KEY,
    student_id  INT NOT NULL,
    course_id   INT NOT NULL,
    lecture_id  INT NULL,
    reason      TEXT NOT NULL,
    file_path   VARCHAR(255) NULL,
    status      ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    reviewed_by INT NULL,
    reviewed_at TIMESTAMP NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_excuses_student
        FOREIGN KEY (student_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_excuses_course
        FOREIGN KEY (course_id) REFERENCES courses(course_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_excuses_lecture
        FOREIGN KEY (lecture_id) REFERENCES lectures(lecture_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- ============================================================
-- Seed Data (Test Data)
-- ============================================================

-- Users (passwords: admin123, doctor123, student123)
INSERT INTO users (university_id, full_name, email, password_hash, role) VALUES
    (10000001, 'System Administrator', 'admin@university.edu',
     'scrypt:32768:8:1$KPcCmtyMeXFMmm2F$5274409e539bfb81cb13cc78a5fbdff2c7ab43e8ee7483281c03013c4b59c879833ad00369686ed1a387317de93a0271feb02f0296be009becd75d1766ce241d', 'admin'),
    (10000002, 'Dr. Ahmed Khan', 'doctor@university.edu',
     'scrypt:32768:8:1$5GLxeO8aabgdtOwz$750a490ba3298dc5d77bffdaf25c93dd5323c4de92e7c097620ae0055a9c1d62a109b2bf4b2bbafb9bfe502a7f68ab7189e32dca7388ce11c72910a6124d9423', 'doctor'),
    (10000003, 'Sara Ali', 'student@university.edu',
     'scrypt:32768:8:1$6Awj157yZMIF1ax8$806e6daeb0e8187e5edd7e03162d281caed08a6dd26de2bbdf4b3db9024a87aac723587be32648f67a1663564e7098acb900c2e6f88c73a585587793dcf28ce2', 'student');

-- Course assigned to the doctor (user_id = 2)
INSERT INTO courses (course_code, course_name, doctor_id, max_absence_rate) VALUES
    ('CS101', 'Introduction to Programming', 2, 25.00);

-- Weekly schedule for CS101 (example: Sun 10-12, Tue 10-12)
INSERT INTO weekly_schedule (course_id, day_of_week, start_time, end_time, room, batch) VALUES
    (1, 0, '10:00:00', '12:00:00', 'Hall A1', 'A'),
    (1, 2, '10:00:00', '12:00:00', 'Hall A1', 'A');


-- Enroll the student (user_id = 3) in the course
INSERT INTO enrollments (student_id, course_id, semester) VALUES
    (3, 1, '2025-Fall');

-- A lecture with a temp code (valid for 10 minutes from creation)
INSERT INTO lectures (course_id, lecture_date, temp_code, created_at, expires_at, status) VALUES
    (1, CURDATE(), '123456', NOW(), DATE_ADD(NOW(), INTERVAL 10 MINUTE), 'active');

-- Sample attendance: student 3 already checked in for that lecture
INSERT INTO attendance (lecture_id, student_id, status, recorded_at) VALUES
    (1, 3, 'present', NOW());

-- Sample notification for the student
INSERT INTO notifications (student_id, course_id, message, is_read, created_at) VALUES
    (3, 1, 'Welcome to the Smart Attendance System.', 0, NOW());