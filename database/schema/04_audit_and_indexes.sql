USE skill_gap_db;

CREATE TABLE IF NOT EXISTS skill_audit_log (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    skill_id INT NOT NULL,
    old_level TINYINT UNSIGNED NOT NULL DEFAULT 0,
    new_level TINYINT UNSIGNED NOT NULL,
    changed_via ENUM('Self-Rated', 'Quiz') NOT NULL DEFAULT 'Self-Rated',
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_audit_student_time (student_id, changed_at),
    CONSTRAINT fk_audit_student
        FOREIGN KEY (student_id) REFERENCES students(student_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_audit_skill
        FOREIGN KEY (skill_id) REFERENCES skills(skill_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;
