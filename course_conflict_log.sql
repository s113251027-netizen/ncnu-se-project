USE ncnu_se;
CREATE TABLE IF NOT EXISTS course_conflict_log (
 log_id BIGINT AUTO_INCREMENT PRIMARY KEY,
 logged_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 action_name VARCHAR(10) NOT NULL,
 requested_name TEXT NOT NULL,
 teacher_name TEXT NOT NULL,
 room_name TEXT NOT NULL,
 requested_day DATE NOT NULL,
 starts_at TIME NOT NULL,
 ends_at TIME NOT NULL,
 conflict_detail TEXT NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
SELECT COUNT(*) AS log_count FROM course_conflict_log;
