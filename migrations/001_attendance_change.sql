-- Additive migration. Run once against the existing edusphere database.
CREATE TABLE IF NOT EXISTS `attendance_change` (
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
