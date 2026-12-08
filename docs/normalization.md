# Database Normalization (1NF to 3NF)

The `skill_gap_db` schema is normalized up to **Third Normal Form (3NF)** to avoid redundant data and prevent insert, update, and delete anomalies.

## 1. First Normal Form (1NF)
- **Rule:** Every column holds atomic (single) values, and there are no repeating groups such as `skill_1, skill_2, skill_3`.
- **How our schema satisfies 1NF:**
  - Skills required by a role are stored as individual rows in `role_requirements` instead of comma-separated strings or numbered columns inside `roles`.
  - A student's proficiencies are stored row-by-row in `student_skills`.
  - Each quiz option (`option_a` through `option_d`) holds one atomic choice, and each row has a unique primary key.

## 2. Second Normal Form (2NF)
- **Rule:** Must be in 1NF, and every non-key attribute must depend on the **entire** primary key (no partial dependency on part of a composite key).
- **How our schema satisfies 2NF:**
  - In `role_requirements`, the primary key is `(role_id, skill_id)`. Both `required_level` and `priority` depend on the combination of the role and the skill—not on `role_id` alone or `skill_id` alone.
  - Attributes that belong only to a role (`role_name`, `description`) stay in `roles`; attributes that belong only to a skill (`skill_name`, `category`) stay in `skills`.
  - Similarly, in `student_skills` (`PRIMARY KEY (student_id, skill_id)`), `current_level` and `source` depend on both the student and the skill.

## 3. Third Normal Form (3NF)
- **Rule:** Must be in 2NF, and no non-key attribute may depend transitively on another non-key attribute.
- **How our schema satisfies 3NF:**
  - `students` stores `target_role_id` (a foreign key) rather than copying `role_name` or `description` into every student row. Changing a role's description in `roles` automatically reflects for all students without update anomalies.
  - Derived values like `gap_score`, `skill_status`, and `readiness_percent` are **not stored** as redundant columns in tables; instead, they are computed dynamically by `v_student_skill_gap` and `sp_get_role_readiness`.
  - `learning_resources` and `quiz_questions` reference `skill_id` rather than duplicating `skill_name` or `category`.
