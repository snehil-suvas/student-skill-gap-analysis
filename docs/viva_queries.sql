USE skill_gap_db;

-- 1. List all missing or weak skills for a specific student using the view
SELECT skill_name, priority, required_level, current_level, gap_score, skill_status
FROM v_student_skill_gap
WHERE student_id = 1 AND gap_score > 0
ORDER BY gap_score DESC;

-- 2. Call the stored procedure to compare readiness across all career roles for Student 1
CALL sp_get_all_role_readiness(1);

-- 3. Find High-priority skills with the largest average gap across CSE students
SELECT g.skill_name,
       COUNT(*) AS cse_students,
       ROUND(AVG(g.gap_score), 2) AS avg_gap
FROM v_student_skill_gap g
JOIN students s ON g.student_id = s.student_id
WHERE s.branch = 'CSE' AND g.priority = 'High'
GROUP BY g.skill_id, g.skill_name
HAVING AVG(g.gap_score) > 0
ORDER BY avg_gap DESC;

-- 4. Find students who have not completed any quiz attempts yet (LEFT JOIN anti-join pattern)
SELECT s.student_id, s.full_name, s.branch
FROM students s
LEFT JOIN quiz_attempts qa ON s.student_id = qa.student_id
WHERE qa.attempt_id IS NULL;

-- 5. View skill improvement history captured automatically by the audit triggers
SELECT s.full_name, sk.skill_name, a.old_level, a.new_level, a.changed_via, a.changed_at
FROM skill_audit_log a
JOIN students s ON a.student_id = s.student_id
JOIN skills sk ON a.skill_id = sk.skill_id
ORDER BY a.changed_at DESC, a.log_id DESC;

-- 6. Find learning resources matched to Student 1's current gap levels
SELECT g.skill_name, g.recommended_difficulty, lr.title, lr.resource_type, lr.url
FROM v_student_skill_gap g
JOIN learning_resources lr
  ON lr.skill_id = g.skill_id
 AND lr.difficulty_level = g.recommended_difficulty
WHERE g.student_id = 1 AND g.gap_score > 0;
