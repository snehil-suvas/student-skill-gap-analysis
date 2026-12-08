USE skill_gap_db;

-- Cast unsigned levels to signed before subtraction so higher current levels do not underflow in MySQL 5.5.
CREATE OR REPLACE VIEW v_student_skill_gap AS
SELECT
    s.student_id,
    s.full_name,
    r.role_id,
    r.role_name,
    sk.skill_id,
    sk.skill_name,
    sk.category,
    rr.required_level,
    rr.priority,
    CAST(IFNULL(ss.current_level, 0) AS UNSIGNED) AS current_level,
    GREATEST(CAST(rr.required_level AS SIGNED) - CAST(IFNULL(ss.current_level, 0) AS SIGNED), 0) AS gap_score,
    CASE
        WHEN IFNULL(ss.current_level, 0) = 0 THEN 'Missing'
        WHEN IFNULL(ss.current_level, 0) < rr.required_level THEN 'Needs Improvement'
        ELSE 'Ready'
    END AS skill_status,
    CASE
        WHEN IFNULL(ss.current_level, 0) <= 1 THEN 'Beginner'
        WHEN IFNULL(ss.current_level, 0) <= 3 THEN 'Intermediate'
        ELSE 'Advanced'
    END AS recommended_difficulty
FROM students s
JOIN roles r ON s.target_role_id = r.role_id
JOIN role_requirements rr ON r.role_id = rr.role_id
JOIN skills sk ON rr.skill_id = sk.skill_id
LEFT JOIN student_skills ss
    ON s.student_id = ss.student_id AND sk.skill_id = ss.skill_id;
