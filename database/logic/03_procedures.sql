USE skill_gap_db;

DROP PROCEDURE IF EXISTS sp_get_role_readiness;
DROP PROCEDURE IF EXISTS sp_get_all_role_readiness;

DELIMITER $$

CREATE PROCEDURE sp_get_role_readiness(IN p_student_id INT, IN p_role_id INT)
BEGIN
    SELECT
        r.role_id,
        r.role_name,
        COUNT(rr.skill_id) AS total_required_skills,
        SUM(CASE WHEN IFNULL(ss.current_level, 0) >= rr.required_level THEN 1 ELSE 0 END) AS skills_met,
        ROUND(
            IFNULL(
                SUM(
                    LEAST(IFNULL(ss.current_level, 0), rr.required_level) *
                    CASE rr.priority WHEN 'High' THEN 3 WHEN 'Medium' THEN 2 ELSE 1 END
                ) / NULLIF(
                    SUM(
                        rr.required_level *
                        CASE rr.priority WHEN 'High' THEN 3 WHEN 'Medium' THEN 2 ELSE 1 END
                    ), 0
                ) * 100,
                0
            ),
            1
        ) AS readiness_percent
    FROM roles r
    JOIN role_requirements rr ON r.role_id = rr.role_id
    LEFT JOIN student_skills ss
        ON ss.skill_id = rr.skill_id AND ss.student_id = p_student_id
    WHERE r.role_id = p_role_id
    GROUP BY r.role_id, r.role_name;
END$$

CREATE PROCEDURE sp_get_all_role_readiness(IN p_student_id INT)
BEGIN
    SELECT
        r.role_id,
        r.role_name,
        COUNT(rr.skill_id) AS total_required_skills,
        SUM(CASE WHEN IFNULL(ss.current_level, 0) >= rr.required_level THEN 1 ELSE 0 END) AS skills_met,
        ROUND(
            IFNULL(
                SUM(
                    LEAST(IFNULL(ss.current_level, 0), rr.required_level) *
                    CASE rr.priority WHEN 'High' THEN 3 WHEN 'Medium' THEN 2 ELSE 1 END
                ) / NULLIF(
                    SUM(
                        rr.required_level *
                        CASE rr.priority WHEN 'High' THEN 3 WHEN 'Medium' THEN 2 ELSE 1 END
                    ), 0
                ) * 100,
                0
            ),
            1
        ) AS readiness_percent
    FROM roles r
    JOIN role_requirements rr ON r.role_id = rr.role_id
    LEFT JOIN student_skills ss
        ON ss.skill_id = rr.skill_id AND ss.student_id = p_student_id
    GROUP BY r.role_id, r.role_name
    ORDER BY readiness_percent DESC, r.role_id ASC;
END$$

DELIMITER ;
