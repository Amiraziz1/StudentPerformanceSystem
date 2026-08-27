# Student Performance Analysis & Prediction System

A Django web application for Devcastle Software House's final project. It lets
admins and teachers manage students, upload and clean performance datasets,
view an analytics dashboard, train a machine learning model, predict student
outcomes, and generate printable reports.

## Tech Stack
- Python 3 / Django 5
- Pandas & NumPy — data processing
- Scikit-learn (RandomForest) — machine learning
- Chart.js (client-side) — visualization dashboard
- SQLite — database
- Bootstrap 5 — responsive UI

## Features
- **Authentication** — role-based login for Admin, Teacher, and Student, each landing on their own dashboard.
- **Student Management** — add / edit / delete / view / search students.
- **Data Science** — upload a CSV, which is automatically cleaned (missing values dropped/filled, numeric coercion, out-of-range rows removed) and imported into the database.
- **Visualization Dashboard** — grade distribution, subject-wise performance, attendance vs marks scatter plot, pass/fail ratio, average marks by class.
- **Machine Learning** — trains a classifier (Pass/Fail) and a regressor (expected marks %) from historical attendance and marks, shows accuracy/R², and lets staff generate a prediction for any student.
- **Reports** — printable individual student report, class performance report, and prediction report (use the browser's Print → Save as PDF).

## Setup

```bash
# 1. Create and activate a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Apply the checked-in database migration
python manage.py migrate

# 4. Seed fictional development accounts and sample data
python manage.py seed_data

# 5. Train versioned local models
python manage.py train_models

# 6. Run the development server
python manage.py runserver
```

Then open **http://127.0.0.1:8000/** in your browser.

### AI assistant configuration
Students and teachers can use the **AI Assistant** link after signing in. Without
an API key, the app uses a small local guidance fallback for development. To
connect an OpenAI-compatible chat provider, set these environment variables before
starting Django:

```text
AI_API_KEY=your-api-key
AI_API_URL=https://api.openai.com/v1/chat/completions
AI_MODEL=gpt-4o-mini
```

### Demo logins (created by `seed_data`)
| Role    | Username  | Password      |
|---------|-----------|---------------|
| Admin   | admin     | admin12345    |
| Teacher | teacher1  | teacher12345  |
| Student | student1  | student12345  |

> Change these passwords before deploying anywhere public.

## Trying the CSV upload & ML features
1. Log in as `admin` or `teacher1`.
2. Go to **Upload CSV** and upload the included `sample_dataset.csv` (or your own file with columns: `roll_no, full_name, class_name, subject, exam_name, marks_obtained, max_marks, attendance_percentage`).
3. Visit **Dashboard** to see the charts update.
4. Go to **Train Model** and click "Train Model Now" (needs at least 8 students with valid marks and attendance).
5. Go to **Predict** to generate a Pass/Fail + expected marks prediction for any student.
6. Use the **Reports** menu for printable student/class/prediction reports.

## Project Structure
```
StudentPerformanceSystem/
├── devcastle/            # Django project settings, URLs
├── core/                 # Main app: models, views, forms, ML utils, templates
│   ├── models.py         # CustomUser, Student, Subject, Mark, Dataset, MLModelRun, PredictionResult
│   ├── views.py          # Auth, dashboards, CRUD, CSV pipeline, ML, reports
│   ├── ml_utils.py        # Model training / prediction (scikit-learn)
│   ├── forms.py
│   ├── admin.py
│   ├── templates/core/
│   └── management/commands/seed_demo_data.py
├── sample_dataset.csv    # Example dataset to test the upload feature
├── requirements.txt
└── manage.py
```

## Configuration and security
- Copy `.env.example` to `.env`; thresholds and security settings are environment-driven.
- Keep `DEBUG=False`, set specific hosts, rotate the secret, and use controlled media storage in production.
- CSV uploads are limited to 10 MB and processed transactionally. Students can only access their own profile and report routes.

## Testing and troubleshooting
- Run `python manage.py check` and `python manage.py test`.
- If training reports insufficient data, seed the database or import at least eight distinct students with valid marks and attendance.
- If prediction reports no model, run `python manage.py train_models` or train from the staff dashboard.
- Model files are versioned under `media/models/` and should be retained with their metadata.
