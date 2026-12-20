# CyberShield Database Design

ORM: **SQLAlchemy** (`Flask-SQLAlchemy` + `Flask-Migrate`).
Local database: **SQLite** (`backend/cybershield.db`).
Production database: **PostgreSQL** via `DATABASE_URL` (`postgresql+psycopg://...`).

## Entity-Relationship Diagram

```mermaid
erDiagram
    SCAN_STATISTICS {
        int id PK
        string input_type
        string scam_category
        int risk_score
        string risk_level
        datetime scan_date
        bool is_demo
    }
    QUIZ_RESULTS {
        int id PK
        string anonymous_session_code
        string assessment_type
        string difficulty
        int score
        int total_questions
        float percentage
        datetime completed_date
        bool is_demo
    }
    AWARENESS_ARTICLES {
        int id PK
        string slug UK
        string title
        string category
        text content
        string language
        string source_url
    }
    QUIZ_QUESTIONS {
        int id PK
        string question_key UK
        text question
        text options
        int correct_answer
        text explanation
        string difficulty
        string language
        string category
    }
    SCAM_SCENARIOS {
        int id PK
        string scenario_key UK
        string category
        text scenario
        text options
        int correct_answer
        text explanation
        string difficulty
        string language
    }
```

## Privacy Minimization

The database **never** stores:
- Submitted message bodies or emails
- Raw URLs
- OTPs, passwords, PINs, CVVs, or banking numbers
- Uploaded screenshots or QR images
- Audio recordings or transcripts
- Personal names, phone numbers, or email addresses
