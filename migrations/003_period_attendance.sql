-- Additive migration for period-wise subject attendance (MySQL 8.0.16+).
-- Leaves existing `attendance` and `attendance_change` tables and records untouched.
-- Idempotent for fresh application; does not alter or drop existing tables.

CREATE TABLE IF NOT EXISTS `attendance_session` (
  `session_id` INT NOT NULL AUTO_INCREMENT,
  `session_date` DATE NOT NULL,
  `timetable_id` INT NOT NULL,
  `department_id` INT NOT NULL,
  `academic_year` INT NOT NULL,
  `semester` INT NOT NULL,
  `section` VARCHAR(10) NOT NULL,
  `batch` VARCHAR(20) NOT NULL,
  `subject_id` INT NOT NULL,
  `staff_id` INT NOT NULL,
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
  `created_by` INT NOT NULL,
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

CREATE TABLE IF NOT EXISTS `period_attendance` (
  `period_attendance_id` INT NOT NULL AUTO_INCREMENT,
  `session_id` INT NOT NULL,
  `student_id` INT NOT NULL,
  `status` ENUM('Present','Absent','OD') NOT NULL,
  `row_version` INT NOT NULL DEFAULT 1,
  `marked_by` INT NOT NULL,
  `marked_at` DATETIME NOT NULL,
  `updated_by` INT NULL,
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

CREATE TABLE IF NOT EXISTS `period_attendance_change` (
  `change_id` INT NOT NULL AUTO_INCREMENT,
  `period_attendance_id` INT NOT NULL,
  `session_id` INT NOT NULL,
  `change_type` ENUM('Create','Update') NOT NULL,
  `previous_status` ENUM('Present','Absent','OD') NULL,
  `new_status` ENUM('Present','Absent','OD') NOT NULL,
  `reason` VARCHAR(255) NULL,
  `save_batch_id` CHAR(36) NULL,
  `changed_by` INT NULL,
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
