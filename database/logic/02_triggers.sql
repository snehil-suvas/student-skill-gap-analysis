USE skill_gap_db;

DROP TRIGGER IF EXISTS trg_update_skill_after_quiz;
DROP TRIGGER IF EXISTS trg_audit_skill_insert;
DROP TRIGGER IF EXISTS trg_audit_skill_update;

DELIMITER $$

CREATE TRIGGER trg_update_skill_after_quiz
AFTER INSERT ON quiz_attempts
FOR EACH ROW
BEGIN
    INSERT INTO student_skills (student_id, skill_id, current_level, source)
    VALUES (NEW.student_id, NEW.skill_id, NEW.awarded_level, 'Quiz')
    ON DUPLICATE KEY UPDATE
        current_level = NEW.awarded_level,
        source = 'Quiz';
END$$

CREATE TRIGGER trg_audit_skill_insert
AFTER INSERT ON student_skills
FOR EACH ROW
BEGIN
    INSERT INTO skill_audit_log (student_id, skill_id, old_level, new_level, changed_via)
    VALUES (NEW.student_id, NEW.skill_id, 0, NEW.current_level, NEW.source);
END$$

CREATE TRIGGER trg_audit_skill_update
AFTER UPDATE ON student_skills
FOR EACH ROW
BEGIN
    IF OLD.current_level <> NEW.current_level THEN
        INSERT INTO skill_audit_log (student_id, skill_id, old_level, new_level, changed_via)
        VALUES (NEW.student_id, NEW.skill_id, OLD.current_level, NEW.current_level, NEW.source);
    END IF;
END$$

DELIMITER ;
