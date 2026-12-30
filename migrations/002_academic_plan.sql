-- Additive migration matching live edusphere academic_plan_* tables (MySQL 8.0.13+).
-- Idempotent when tables do not exist; does not alter or drop existing tables.
-- Operators MUST verify existing table definitions match before relying on existing tables.

CREATE TABLE IF NOT EXISTS `academic_plan_subject` (
  `subject_id` INT NOT NULL,
  `proposal_ref` VARCHAR(20) NOT NULL,
  `subject_type` ENUM('Theory','Lab') NOT NULL,
  `teaching_unit` VARCHAR(20) NOT NULL,
  PRIMARY KEY (`subject_id`),
  UNIQUE KEY `proposal_ref` (`proposal_ref`),
  FOREIGN KEY (`subject_id`) REFERENCES `subject` (`subject_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `academic_plan_session` (
  `timetable_id` INT NOT NULL,
  `group_ref` VARCHAR(20) NOT NULL,
  `session_ref` VARCHAR(20) NOT NULL,
  PRIMARY KEY (`timetable_id`),
  KEY `session_ref` (`session_ref`),
  FOREIGN KEY (`timetable_id`) REFERENCES `timetable` (`timetable_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
