# Student Skill Gap Analysis System

[![CI](https://github.com/snehil-suvas/student-skill-gap-analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/snehil-suvas/student-skill-gap-analysis/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white)
![Database](https://img.shields.io/badge/Database-MySQL%20%7C%20SQLite-4479A1?style=flat-square&logo=mysql&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green?style=flat-square)

A full-stack, DBMS-backed web application that evaluates student skill proficiency against target career role requirements, computes weighted readiness scores, verifies skills through timed assessments, and recommends level-appropriate learning resources.

---

## Screenshots

### Skill Gap Dashboard & Career Readiness
![Gap Dashboard](docs/screenshots/dashboard.png)

### Timed Skill Assessment Quiz
![Timed Skill Quiz](docs/screenshots/quiz.png)

---

## Key Features

* **Weighted Career Readiness Engine:** Calculates percentage readiness across **8 career roles** using priority weights (`High = 3`, `Medium = 2`, `Low = 1`) and compares best-fit roles side by side.
* **Dual-Engine Database Support (MySQL & Zero-Config SQLite):** Uses MySQL views, triggers, and stored procedures when configured—or automatically initializes a pre-seeded SQLite database (`database/skill_gap.db`) for zero-setup local runs.
* **Timed Skill Verification Quizzes:** 144 MCQs across 12 skills (`45s` per question) with automatic grading, per-question review, and database triggers that update `student_skills` and log changes to `skill_audit_log`.
* **Adaptive Learning Recommendations:** Matches missing or weak skills to `Beginner`, `Intermediate`, or `Advanced` resources (`36` curated entries) with progress tracking (`Not Started`, `In Progress`, `Completed`).
* **Batch & Branch Analytics + Printable Reports:** Aggregates average skill gaps across branches (`CSE`, `IT`, `AI & DS`, `ECE`) and includes a print-ready student scorecard view.

---

## Architecture & Database Design

The relational schema (`skill_gap_db`) is normalized up to **Third Normal Form (3NF)** across **10 tables**, backed by SQL views, triggers, and stored procedures:

* [`docs/er_diagram.md`](docs/er_diagram.md) — Mermaid Entity-Relationship diagram & cardinality summary
* [`docs/normalization.md`](docs/normalization.md) — 1NF to 3NF design walkthrough
* [`docs/viva_queries.sql`](docs/viva_queries.sql) — Sample analytical queries using views, joins, aggregations, and audit trails

### Project Structure

```text
student-skill-gap-analysis/
├── app/
│   ├── __init__.py          # Flask application factory & DB error handlers
│   ├── config.py            # Environment & database configuration (.env)
│   ├── db.py                # Dual-engine MySQL / SQLite connection & query layer
│   └── routes/              # Modular Flask blueprints (main, roles, students, quiz)
├── database/
│   ├── schema/              # 10 normalized MySQL tables & indexes
│   ├── logic/               # Views, triggers, and stored procedures
│   ├── seeds/seed_data.sql  # 8 roles, 12 skills, 36 resources, 144 MCQs, 12 sample students
│   ├── setup_db.py          # MySQL schema & seed runner
│   └── sqlite_setup.py      # Zero-config SQLite initializer
├── docs/                    # ER diagram, normalization notes, SQL queries & screenshots
├── static/                  # Vanilla JS dashboard logic & CSS styling
├── templates/index.html     # Single-page UI template
├── tests/test_app.py        # 20 automated pytest unit & integration tests
├── run.py                   # Entry point with free-port discovery
├── start.bat / start.sh     # One-click local launchers
└── requirements.txt         # Python dependencies
```

---

## Quick Start

### 1. Clone & Install Dependencies

```bash
git clone https://github.com/snehil-suvas/student-skill-gap-analysis.git
cd student-skill-gap-analysis

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Run Locally (Zero-Config SQLite Mode)

```bash
python run.py
```

*(On Windows you can also double-click `start.bat`, or run `./start.sh` on macOS/Linux. By default the server launches in SQLite mode with all sample data ready at `http://127.0.0.1:5000`.)*

### 3. Optional: Connect Local MySQL Server

1. Copy `.env.example` to `.env` and set `DB_ENGINE=mysql` with your `DB_USER` and `DB_PASSWORD`.
2. Initialize the MySQL schema, triggers, stored procedures, and seed data:
   ```bash
   python database/setup_db.py
   ```
3. Start the app:
   ```bash
   python run.py
   ```

---

## Running Tests

```bash
pytest -v
```

The automated test suite (`tests/test_app.py`) verifies SQL script parsing, trigger/procedure structure, seed catalog completeness, API validation/error handling, and full end-to-end SQLite workflows (`20` tests).

---

## API Overview

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check & active DB engine (`sqlite` / `mysql`) |
| `GET` | `/api/roles` | List target career roles |
| `GET` | `/api/skills` | List master skill catalog |
| `GET` | `/api/analytics?branch=` | Branch-wise and overall batch skill gaps |
| `GET` / `POST` | `/api/students` | List or register students |
| `DELETE` | `/api/students/<id>` | Delete student profile (cascades dependent rows) |
| `PUT` | `/api/students/<id>/role` | Update student's target career role |
| `GET` | `/api/students/<id>/gap` | Readiness %, all-role comparison, skill gaps, resources & audit log |
| `POST` | `/api/students/<id>/skills` | Update self-rated proficiency (`0–5`) |
| `POST` | `/api/students/<id>/plan` | Update learning resource checklist status |
| `GET` | `/api/quiz/<skill_id>` | Fetch timed skill assessment questions |
| `POST` | `/api/quiz/<skill_id>/submit` | Grade quiz & trigger automatic proficiency update |

---

## License

This project is licensed under the [MIT License](LICENSE).
