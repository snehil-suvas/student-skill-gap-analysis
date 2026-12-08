# Entity-Relationship Diagram

## ER Diagram

```mermaid
erDiagram
    ROLES ||--o{ STUDENTS : "targets"
    ROLES ||--|{ ROLE_REQUIREMENTS : "requires"
    SKILLS ||--|{ ROLE_REQUIREMENTS : "required_in"
    STUDENTS ||--o{ STUDENT_SKILLS : "has"
    SKILLS ||--o{ STUDENT_SKILLS : "rated_by"
    SKILLS ||--o{ LEARNING_RESOURCES : "covered_by"
    SKILLS ||--o{ QUIZ_QUESTIONS : "tested_by"
    STUDENTS ||--o{ QUIZ_ATTEMPTS : "takes"
    SKILLS ||--o{ QUIZ_ATTEMPTS : "assessed_for"
    STUDENTS ||--o{ STUDENT_LEARNING_PLAN : "tracks"
    LEARNING_RESOURCES ||--o{ STUDENT_LEARNING_PLAN : "assigned_in"
    STUDENTS ||--o{ SKILL_AUDIT_LOG : "logs"
    SKILLS ||--o{ SKILL_AUDIT_LOG : "history_of"

    ROLES {
        int role_id PK
        varchar role_name UK
        text description
    }

    SKILLS {
        int skill_id PK
        varchar skill_name UK
        enum category
    }

    STUDENTS {
        int student_id PK
        varchar full_name
        varchar email UK
        varchar branch
        tinyint semester
        int target_role_id FK
        timestamp created_at
    }

    ROLE_REQUIREMENTS {
        int role_id PK,FK
        int skill_id PK,FK
        tinyint required_level
        enum priority
    }

    STUDENT_SKILLS {
        int student_id PK,FK
        int skill_id PK,FK
        tinyint current_level
        enum source
        timestamp updated_at
    }

    LEARNING_RESOURCES {
        int resource_id PK
        int skill_id FK
        varchar title
        enum resource_type
        enum difficulty_level
        varchar url
    }

    QUIZ_QUESTIONS {
        int question_id PK
        int skill_id FK
        text question_text
        varchar option_a
        varchar option_b
        varchar option_c
        varchar option_d
        enum correct_option
        enum difficulty_level
    }

    QUIZ_ATTEMPTS {
        int attempt_id PK
        int student_id FK
        int skill_id FK
        tinyint score_percent
        tinyint awarded_level
        timestamp attempted_at
    }

    STUDENT_LEARNING_PLAN {
        int plan_id PK
        int student_id FK
        int resource_id FK
        enum status
        timestamp updated_at
    }

    SKILL_AUDIT_LOG {
        int log_id PK
        int student_id FK
        int skill_id FK
        tinyint old_level
        tinyint new_level
        enum changed_via
        timestamp changed_at
    }
```

## Cardinality Summary

| Relationship | Type | Bridge / Foreign Key |
| :--- | :--- | :--- |
| `roles` to `students` | `1 : N` | `students.target_role_id -> roles.role_id` (`ON DELETE SET NULL`) |
| `roles` to `skills` | `M : N` | `role_requirements (role_id, skill_id)` |
| `students` to `skills` | `M : N` | `student_skills (student_id, skill_id)` |
| `students` to `learning_resources` | `M : N` | `student_learning_plan (student_id, resource_id)` |
| `skills` to `learning_resources` | `1 : N` | `learning_resources.skill_id -> skills.skill_id` |
| `skills` to `quiz_questions` | `1 : N` | `quiz_questions.skill_id -> skills.skill_id` |
| `students` & `skills` to `quiz_attempts` | `1 : N` | Stores each assessment attempt; triggers update `student_skills` |
| `students` & `skills` to `skill_audit_log` | `1 : N` | Populated automatically by triggers on `student_skills` |
