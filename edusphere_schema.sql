-- EduSphere schema for a fresh MySQL 8.0.13+ database.
-- Only server defaults appear in this DDL. SQLAlchemy supplies Python defaults.
-- Supporting foreign-key indexes are explicit unless a unique key covers them.

CREATE TABLE `admin` (
  `admin_id` INTEGER NOT NULL AUTO_INCREMENT,
  `admin_name` VARCHAR(100) NOT NULL,
  `email` VARCHAR(100),
  `password_hash` VARCHAR(255) NOT NULL,
  `phone` VARCHAR(15),
  `role` VARCHAR(30),
  `created_at` DATETIME,
  `last_login` DATETIME,
  PRIMARY KEY (`admin_id`),
  UNIQUE (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `department` (
  `department_id` INTEGER NOT NULL AUTO_INCREMENT,
  `department_name` VARCHAR(100) NOT NULL,
  `department_code` VARCHAR(20) NOT NULL,
  `hod_staff_id` INTEGER,
  `created_at` DATETIME,
  PRIMARY KEY (`department_id`),
  UNIQUE (`department_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `staff` (
  `staff_id` INTEGER NOT NULL AUTO_INCREMENT,
  `staff_name` VARCHAR(100) NOT NULL,
  `email` VARCHAR(100),
  `phone` VARCHAR(15),
  `designation` VARCHAR(50),
  `department_id` INTEGER,
  `password_hash` VARCHAR(255) NOT NULL,
  `profile_photo` VARCHAR(255),
  `created_at` DATETIME,
  KEY `department_id` (`department_id`),
  PRIMARY KEY (`staff_id`),
  UNIQUE (`email`),
  FOREIGN KEY (`department_id`) REFERENCES `department` (`department_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `student` (
  `student_id` INTEGER NOT NULL AUTO_INCREMENT,
  `register_no` VARCHAR(20) NOT NULL,
  `first_name` VARCHAR(50) NOT NULL,
  `last_name` VARCHAR(50),
  `gender` ENUM('Male','Female','Other'),
  `dob` DATE,
  `email` VARCHAR(100),
  `phone` VARCHAR(15),
  `address` TEXT,
  `year` INTEGER,
  `semester` INTEGER,
  `batch` VARCHAR(20),
  `section` VARCHAR(10),
  `department_id` INTEGER,
  `password_hash` VARCHAR(255) NOT NULL,
  `profile_photo` VARCHAR(255),
  `created_at` DATETIME,
  KEY `department_id` (`department_id`),
  PRIMARY KEY (`student_id`),
  UNIQUE (`register_no`),
  UNIQUE (`email`),
  FOREIGN KEY (`department_id`) REFERENCES `department` (`department_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `class_advisor` (
  `advisor_id` INTEGER NOT NULL AUTO_INCREMENT,
  `staff_id` INTEGER NOT NULL,
  `department_id` INTEGER NOT NULL,
  `academic_year` INTEGER NOT NULL,
  `section` VARCHAR(10) NOT NULL,
  `batch` VARCHAR(20),
  KEY `staff_id` (`staff_id`),
  KEY `department_id` (`department_id`),
  PRIMARY KEY (`advisor_id`),
  FOREIGN KEY (`department_id`) REFERENCES `department` (`department_id`),
  FOREIGN KEY (`staff_id`) REFERENCES `staff` (`staff_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `complaint` (
  `complaint_id` INTEGER NOT NULL AUTO_INCREMENT,
  `student_id` INTEGER,
  `category` VARCHAR(100),
  `title` VARCHAR(200),
  `description` TEXT,
  `status` ENUM('Pending','In Progress','Resolved'),
  `assigned_to` INTEGER,
  `created_at` DATETIME,
  `resolved_at` DATETIME,
  KEY `student_id` (`student_id`),
  KEY `assigned_to` (`assigned_to`),
  PRIMARY KEY (`complaint_id`),
  FOREIGN KEY (`assigned_to`) REFERENCES `staff` (`staff_id`),
  FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `documents` (
  `document_id` INTEGER NOT NULL AUTO_INCREMENT,
  `student_id` INTEGER NOT NULL,
  `document_name` VARCHAR(150) NOT NULL,
  `document_type` VARCHAR(50) NOT NULL,
  `original_filename` VARCHAR(255) NOT NULL,
  `stored_filename` VARCHAR(255) NOT NULL,
  `status` VARCHAR(20) NOT NULL,
  `uploaded_at` DATETIME NOT NULL,
  KEY `student_id` (`student_id`),
  PRIMARY KEY (`document_id`),
  UNIQUE (`stored_filename`),
  FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `leave_approval_visit` (
  `visit_id` INTEGER NOT NULL AUTO_INCREMENT,
  `staff_id` INTEGER NOT NULL,
  `last_visited_at` DATETIME NOT NULL,
  PRIMARY KEY (`visit_id`),
  UNIQUE (`staff_id`),
  FOREIGN KEY (`staff_id`) REFERENCES `staff` (`staff_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `leaveapplication` (
  `leave_id` INTEGER NOT NULL AUTO_INCREMENT,
  `application_type` ENUM('Leave','OD','Other') NOT NULL,
  `student_id` INTEGER,
  `from_date` DATE,
  `to_date` DATE,
  `reason` TEXT,
  `document` VARCHAR(255),
  `status` ENUM('Pending','Approved','Rejected'),
  `approved_by` INTEGER,
  `applied_at` DATETIME,
  KEY `student_id` (`student_id`),
  KEY `approved_by` (`approved_by`),
  PRIMARY KEY (`leave_id`),
  FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`),
  FOREIGN KEY (`approved_by`) REFERENCES `staff` (`staff_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `notice` (
  `notice_id` INTEGER NOT NULL AUTO_INCREMENT,
  `title` VARCHAR(200),
  `description` TEXT,
  `posted_by` INTEGER,
  `target_audience` ENUM('Students','Staff','All'),
  `department_id` INTEGER,
  `academic_year` INTEGER,
  `semester` INTEGER,
  `section` VARCHAR(10),
  `attachment` VARCHAR(255),
  `created_at` DATETIME,
  `expiry_date` DATE,
  KEY `posted_by` (`posted_by`),
  KEY `department_id` (`department_id`),
  PRIMARY KEY (`notice_id`),
  FOREIGN KEY (`posted_by`) REFERENCES `staff` (`staff_id`),
  FOREIGN KEY (`department_id`) REFERENCES `department` (`department_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `student_voice` (
  `voice_id` INTEGER NOT NULL AUTO_INCREMENT,
  `student_id` INTEGER NOT NULL,
  `voice_type` ENUM('Feedback','Complaint') NOT NULL,
  `category` VARCHAR(100) NOT NULL,
  `title` VARCHAR(200) NOT NULL,
  `description` TEXT NOT NULL,
  `target_audience` ENUM('Faculty','Class Advisor','Administration') NOT NULL,
  `is_anonymous` BOOL NOT NULL,
  `status` ENUM('Pending','In Progress','Resolved') NOT NULL,
  `created_at` DATETIME NOT NULL,
  `resolved_at` DATETIME,
  KEY `student_id` (`student_id`),
  PRIMARY KEY (`voice_id`),
  FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `subject` (
  `subject_id` INTEGER NOT NULL AUTO_INCREMENT,
  `subject_code` VARCHAR(20),
  `subject_name` VARCHAR(100) NOT NULL,
  `semester` INTEGER,
  `credits` INTEGER,
  `department_id` INTEGER,
  `staff_id` INTEGER,
  KEY `department_id` (`department_id`),
  KEY `staff_id` (`staff_id`),
  PRIMARY KEY (`subject_id`),
  UNIQUE (`subject_code`),
  FOREIGN KEY (`staff_id`) REFERENCES `staff` (`staff_id`),
  FOREIGN KEY (`department_id`) REFERENCES `department` (`department_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `assignment` (
  `assignment_id` INTEGER NOT NULL AUTO_INCREMENT,
  `academic_year` INTEGER,
  `semester` INTEGER,
  `section` VARCHAR(10),
  `batch` VARCHAR(20),
  `subject_id` INTEGER,
  `staff_id` INTEGER,
  `title` VARCHAR(200),
  `description` TEXT,
  `file_url` VARCHAR(255),
  `due_date` DATE,
  `created_at` DATETIME,
  KEY `subject_id` (`subject_id`),
  KEY `staff_id` (`staff_id`),
  PRIMARY KEY (`assignment_id`),
  FOREIGN KEY (`staff_id`) REFERENCES `staff` (`staff_id`),
  FOREIGN KEY (`subject_id`) REFERENCES `subject` (`subject_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- A NULL subject_id denotes overall class attendance.
CREATE TABLE `attendance` (
  `attendance_id` INTEGER NOT NULL AUTO_INCREMENT,
  `student_id` INTEGER,
  `subject_id` INTEGER,
  `attendance_date` DATE,
  `status` ENUM('Present','Absent','Leave','OD'),
  `marked_by` INTEGER,
  KEY `student_id` (`student_id`),
  KEY `subject_id` (`subject_id`),
  KEY `marked_by` (`marked_by`),
  PRIMARY KEY (`attendance_id`),
  FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`),
  FOREIGN KEY (`subject_id`) REFERENCES `subject` (`subject_id`),
  FOREIGN KEY (`marked_by`) REFERENCES `staff` (`staff_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `marks` (
  `mark_id` INTEGER NOT NULL AUTO_INCREMENT,
  `student_id` INTEGER,
  `subject_id` INTEGER,
  `exam_type` VARCHAR(50),
  `marks_obtained` NUMERIC(5, 2),
  `is_published` BOOL NOT NULL,
  `maximum_marks` NUMERIC(5, 2),
  `staff_id` INTEGER,
  `academic_year` INTEGER,
  `semester` INTEGER,
  `created_at` DATETIME,
  KEY `student_id` (`student_id`),
  KEY `subject_id` (`subject_id`),
  KEY `staff_id` (`staff_id`),
  PRIMARY KEY (`mark_id`),
  FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`),
  FOREIGN KEY (`staff_id`) REFERENCES `staff` (`staff_id`),
  FOREIGN KEY (`subject_id`) REFERENCES `subject` (`subject_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `notes` (
  `note_id` INTEGER NOT NULL AUTO_INCREMENT,
  `subject_id` INTEGER,
  `staff_id` INTEGER,
  `title` VARCHAR(200),
  `description` TEXT,
  `file_url` VARCHAR(255),
  `uploaded_at` DATETIME,
  KEY `subject_id` (`subject_id`),
  KEY `staff_id` (`staff_id`),
  PRIMARY KEY (`note_id`),
  FOREIGN KEY (`staff_id`) REFERENCES `staff` (`staff_id`),
  FOREIGN KEY (`subject_id`) REFERENCES `subject` (`subject_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `timetable` (
  `timetable_id` INTEGER NOT NULL AUTO_INCREMENT,
  `department_id` INTEGER NOT NULL,
  `academic_year` INTEGER NOT NULL,
  `semester` INTEGER NOT NULL,
  `section` VARCHAR(10) NOT NULL,
  `day_of_week` ENUM('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday') NOT NULL,
  `period_number` SMALLINT NOT NULL,
  `start_time` TIME NOT NULL,
  `end_time` TIME NOT NULL,
  `subject_id` INTEGER NOT NULL,
  `staff_id` INTEGER,
  `room_number` VARCHAR(30),
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY `department_id` (`department_id`),
  KEY `subject_id` (`subject_id`),
  KEY `staff_id` (`staff_id`),
  PRIMARY KEY (`timetable_id`),
  FOREIGN KEY (`department_id`) REFERENCES `department` (`department_id`),
  FOREIGN KEY (`staff_id`) REFERENCES `staff` (`staff_id`),
  FOREIGN KEY (`subject_id`) REFERENCES `subject` (`subject_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `submission` (
  `submission_id` INTEGER NOT NULL AUTO_INCREMENT,
  `assignment_id` INTEGER NOT NULL,
  `student_id` INTEGER NOT NULL,
  `original_filename` VARCHAR(255) NOT NULL,
  `stored_filename` VARCHAR(255) NOT NULL,
  `submitted_at` DATETIME NOT NULL,
  `status` VARCHAR(20) NOT NULL,
  KEY `assignment_id` (`assignment_id`),
  KEY `student_id` (`student_id`),
  PRIMARY KEY (`submission_id`),
  UNIQUE (`stored_filename`),
  FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`),
  FOREIGN KEY (`assignment_id`) REFERENCES `assignment` (`assignment_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Attendance correction audit.
CREATE TABLE `attendance_change` (
  `change_id` INTEGER NOT NULL AUTO_INCREMENT,
  `attendance_id` INTEGER NOT NULL,
  `previous_status` ENUM('Present','Absent','Leave','OD'),
  `new_status` ENUM('Present','Absent','Leave','OD') NOT NULL,
  `changed_by` INTEGER,
  `changed_at` DATETIME NOT NULL,
  PRIMARY KEY (`change_id`),
  KEY `ix_attendance_change_attendance_id` (`attendance_id`),
  KEY `ix_attendance_change_changed_by` (`changed_by`),
  FOREIGN KEY (`attendance_id`) REFERENCES `attendance` (`attendance_id`) ON DELETE CASCADE,
  FOREIGN KEY (`changed_by`) REFERENCES `staff` (`staff_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Academic plan subject classifications and shared session references.
CREATE TABLE `academic_plan_subject` (
  `subject_id` INTEGER NOT NULL,
  `proposal_ref` VARCHAR(20) NOT NULL,
  `subject_type` ENUM('Theory','Lab') NOT NULL,
  `teaching_unit` VARCHAR(20) NOT NULL,
  PRIMARY KEY (`subject_id`),
  UNIQUE KEY `proposal_ref` (`proposal_ref`),
  FOREIGN KEY (`subject_id`) REFERENCES `subject` (`subject_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `academic_plan_session` (
  `timetable_id` INTEGER NOT NULL,
  `group_ref` VARCHAR(20) NOT NULL,
  `session_ref` VARCHAR(20) NOT NULL,
  PRIMARY KEY (`timetable_id`),
  KEY `session_ref` (`session_ref`),
  FOREIGN KEY (`timetable_id`) REFERENCES `timetable` (`timetable_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Period-wise subject attendance (additive; legacy `attendance` untouched).
CREATE TABLE `attendance_session` (
  `session_id` INTEGER NOT NULL AUTO_INCREMENT,
  `session_date` DATE NOT NULL,
  `timetable_id` INTEGER NOT NULL,
  `department_id` INTEGER NOT NULL,
  `academic_year` INTEGER NOT NULL,
  `semester` INTEGER NOT NULL,
  `section` VARCHAR(10) NOT NULL,
  `batch` VARCHAR(20) NOT NULL,
  `subject_id` INTEGER NOT NULL,
  `staff_id` INTEGER NOT NULL,
  `period_number` SMALLINT NOT NULL,
  `start_time` TIME NOT NULL,
  `end_time` TIME NOT NULL,
  `duration_minutes` SMALLINT NOT NULL,
  `subject_type` ENUM('Theory','Lab') NULL,
  `group_ref` VARCHAR(20) NULL,
  `session_ref` VARCHAR(20) NULL,
  `room_number` VARCHAR(30) NULL,
  `is_combined` TINYINT(1) NOT NULL DEFAULT 0,
  `save_batch_id` CHAR(36) NULL,
  `created_by` INTEGER NOT NULL,
  `created_at` DATETIME NOT NULL,
  `updated_at` DATETIME NOT NULL,
  PRIMARY KEY (`session_id`),
  UNIQUE KEY `uq_att_session_occurrence` (`session_date`, `timetable_id`, `batch`),
  UNIQUE KEY `uq_att_session_class_slot` (`department_id`, `academic_year`, `semester`, `section`, `batch`, `session_date`, `period_number`),
  KEY `ix_att_session_timetable_id` (`timetable_id`),
  KEY `ix_att_session_created_by` (`created_by`),
  KEY `ix_att_session_class_date` (`department_id`, `academic_year`, `semester`, `section`, `batch`, `session_date`),
  KEY `ix_att_session_subject_date` (`subject_id`, `session_date`),
  KEY `ix_att_session_staff_date` (`staff_id`, `session_date`),
  KEY `ix_att_session_ref_date` (`session_ref`, `session_date`),
  KEY `ix_att_session_group_date` (`group_ref`, `session_date`),
  KEY `ix_att_session_save_batch` (`save_batch_id`),
  CONSTRAINT `ck_att_session_period_pos` CHECK (`period_number` > 0),
  CONSTRAINT `ck_att_session_time_order` CHECK (`end_time` > `start_time`),
  CONSTRAINT `ck_att_session_duration_range` CHECK (`duration_minutes` > 0 AND `duration_minutes` <= 360),
  CONSTRAINT `ck_att_session_year_range` CHECK (`academic_year` BETWEEN 1 AND 4),
  CONSTRAINT `ck_att_session_sem_matches_year` CHECK (`semester` IN (`academic_year` * 2 - 1, `academic_year` * 2)),
  FOREIGN KEY (`timetable_id`) REFERENCES `timetable` (`timetable_id`) ON DELETE RESTRICT,
  FOREIGN KEY (`department_id`) REFERENCES `department` (`department_id`) ON DELETE RESTRICT,
  FOREIGN KEY (`subject_id`) REFERENCES `subject` (`subject_id`) ON DELETE RESTRICT,
  FOREIGN KEY (`staff_id`) REFERENCES `staff` (`staff_id`) ON DELETE RESTRICT,
  FOREIGN KEY (`created_by`) REFERENCES `staff` (`staff_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `period_attendance` (
  `period_attendance_id` INTEGER NOT NULL AUTO_INCREMENT,
  `session_id` INTEGER NOT NULL,
  `student_id` INTEGER NOT NULL,
  `status` ENUM('Present','Absent','OD') NOT NULL,
  `row_version` INTEGER NOT NULL DEFAULT 1,
  `marked_by` INTEGER NOT NULL,
  `marked_at` DATETIME NOT NULL,
  `updated_by` INTEGER NULL,
  `updated_at` DATETIME NULL,
  PRIMARY KEY (`period_attendance_id`),
  UNIQUE KEY `uq_period_att_session_student` (`session_id`, `student_id`),
  UNIQUE KEY `uq_period_att_id_session` (`period_attendance_id`, `session_id`),
  KEY `ix_period_att_student_session` (`student_id`, `session_id`),
  KEY `ix_period_att_session_status` (`session_id`, `status`),
  KEY `ix_period_att_marked_by` (`marked_by`),
  KEY `ix_period_att_updated_by` (`updated_by`),
  CONSTRAINT `ck_period_att_row_version_pos` CHECK (`row_version` >= 1),
  FOREIGN KEY (`session_id`) REFERENCES `attendance_session` (`session_id`) ON DELETE RESTRICT,
  FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT,
  FOREIGN KEY (`marked_by`) REFERENCES `staff` (`staff_id`) ON DELETE RESTRICT,
  FOREIGN KEY (`updated_by`) REFERENCES `staff` (`staff_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `period_attendance_change` (
  `change_id` INTEGER NOT NULL AUTO_INCREMENT,
  `period_attendance_id` INTEGER NOT NULL,
  `session_id` INTEGER NOT NULL,
  `change_type` ENUM('Create','Update') NOT NULL,
  `previous_status` ENUM('Present','Absent','OD') NULL,
  `new_status` ENUM('Present','Absent','OD') NOT NULL,
  `reason` VARCHAR(255) NULL,
  `save_batch_id` CHAR(36) NULL,
  `changed_by` INTEGER NULL,
  `changed_at` DATETIME NOT NULL,
  PRIMARY KEY (`change_id`),
  KEY `ix_pac_record_seq` (`period_attendance_id`, `change_id`),
  KEY `ix_pac_session_time` (`session_id`, `changed_at`),
  KEY `ix_pac_changed_by` (`changed_by`),
  KEY `ix_pac_save_batch` (`save_batch_id`),
  CONSTRAINT `fk_pac_record_session` FOREIGN KEY (`period_attendance_id`, `session_id`)
    REFERENCES `period_attendance` (`period_attendance_id`, `session_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_pac_session` FOREIGN KEY (`session_id`)
    REFERENCES `attendance_session` (`session_id`) ON DELETE RESTRICT,
  CONSTRAINT `ck_pac_change_type_prev` CHECK (
    (`change_type` = 'Create' AND `previous_status` IS NULL) OR
    (`change_type` = 'Update' AND `previous_status` IS NOT NULL)
  ),
  FOREIGN KEY (`changed_by`) REFERENCES `staff` (`staff_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
