# PrepGo — Voice-First AI Mock Interview Platform

> Built for **Craftathon 2026** (submission deadline: Dec 28, 2026).

PrepGo helps college students prepare for campus placements and internships (e.g., **Django Backend Intern**, **TCS Digital**, **SDE-1**, **Frontend Intern**, **Data Analyst**) through realistic, resume-aware, voice-first AI mock interviews.

Works **100% out-of-the-box with zero API keys** using `LLM_PROVIDER=mock`, automatic SQLite fallback, and browser `window.speechSynthesis` TTS. Upgrade seamlessly to **Gemini**, **OpenAI**, **ElevenLabs HD TTS**, and **PostgreSQL** via `.env`.

---

## Features

- **Resume PDF Upload & Parsing:** Strict validation (extension, size, MIME type, `%PDF-` magic header) + local text extraction via `pypdf`.
- **Voice-First Live Interview Room:** Zero full-page reloads using `fetch()`. Animated speaking/listening/evaluating orb, ElevenLabs TTS with graceful browser `SpeechSynthesis` fallback, and Web Speech API Speech-to-Text with text-box fallback.
- **Modular AI Interviewer:** Switch between `mock`, `gemini`, and `openai` via `LLM_PROVIDER` in `.env` with automatic graceful fallback.
- **Structured Feedback Reports:** Overall score badge, readiness band, key strengths, areas to improve, and per-question comparison of your answer vs. improved model answers.
- **Auth & Security:** Standard Django session auth, CSRF protection on all DRF session requests, user-scoped ownership checks, and secret isolation via `.env`.

---

## Architecture Overview

```text
prepgo/
├── prepgo/                  # Django project settings, URLs, WSGI/ASGI
├── accounts/                # Login, signup, and logout views/forms
├── interviews/
│   ├── models.py            # Resume, InterviewSession, QuestionAnswer
│   ├── serializers.py       # DRF serializers & input validation
│   ├── views.py             # Hybrid Django template page views
│   ├── api_views.py         # DRF JSON API endpoints
│   ├── tests.py             # Smoke, security, PDF & full lifecycle tests
│   └── services/
│       ├── resume_parser.py     # Strict PDF validation + pypdf extraction
│       ├── ai_interviewer.py    # mock | gemini | openai provider layer
│       └── elevenlabs_tts.py    # ElevenLabs API + browser TTS fallback
├── templates/               # Bootstrap 5 responsive UI templates
├── static/                  # Custom CSS design system & Vanilla JS
├── requirements.txt
├── .env.example
├── Procfile                 # Gunicorn entrypoint for Render / Railway
└── build.sh                 # Build script for Render
```

### Page Routes
| Route | Description |
| :--- | :--- |
| `/` | Landing page (hero, features, target roles, CTA) |
| `/auth/login/` | Login page |
| `/auth/signup/` | Signup page |
| `/dashboard/` | Upload PDF resume, start interview, view past sessions & scores |
| `/interview/<id>/` | Live voice-first Interview Room (`fetch()` transitions) |
| `/report/<id>/` | Detailed feedback report & Q&A comparisons |

### DRF JSON APIs
| Method & Endpoint | Description |
| :--- | :--- |
| `GET /api/health/` | Service health check (public) |
| `GET /api/resumes/` | List current user's resumes |
| `POST /api/resumes/upload/` | Validate PDF, save file, extract text with `pypdf` |
| `DELETE /api/resumes/<id>/` | Delete an uploaded resume |
| `POST /api/sessions/start/` | Create `InterviewSession`, generate Q1 + TTS audio |
| `GET /api/sessions/<id>/current/` | Fetch current unanswered question + audio |
| `POST /api/sessions/<id>/answer/` | Evaluate answer, return next question + audio (or complete) |
| `GET /api/sessions/<id>/report/` | Return structured feedback report JSON |

---

## Quick Start (Local Development)

```bash
# 1. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables (optional — defaults work out-of-the-box)
cp .env.example .env

# 4. Run migrations
python manage.py migrate

# 5. Run smoke tests
python manage.py test

# 6. Start the development server
python manage.py runserver
```

Open **http://127.0.0.1:8000/** in Chrome/Edge (recommended for best Web Speech API microphone support).

---

## Environment Variables (`.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DEBUG` | `True` | Set to `False` in production |
| `SECRET_KEY` | dev key | Strong random string in production |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hostnames |
| `CSRF_TRUSTED_ORIGINS` | `http://localhost:8000,...` | Required HTTPS origins in production |
| `DATABASE_URL` | *(empty → SQLite)* | PostgreSQL connection string (`postgresql://...`) |
| `LLM_PROVIDER` | `mock` | `mock`, `gemini`, or `openai` |
| `GEMINI_API_KEY` | *(empty)* | Required only when `LLM_PROVIDER=gemini` |
| `OPENAI_API_KEY` | *(empty)* | Required only when `LLM_PROVIDER=openai` |
| `ELEVENLABS_API_KEY` | *(empty)* | Optional; falls back to browser `SpeechSynthesis` |
| `ELEVENLABS_VOICE_ID` | `EXAVITQu4vr4xnSDxMaL` | ElevenLabs voice ID |

---

## Deployment (Render / Railway)

1. Push the repository to GitHub (ensure `.env` and `db.sqlite3` remain ignored via `.gitignore`).
2. Provision a **PostgreSQL** database and copy its `DATABASE_URL`.
3. Install the PostgreSQL driver by uncommenting `psycopg[binary]>=3.2.3` in `requirements.txt`.
4. Set environment variables:
   - `DEBUG=False`
   - `SECRET_KEY=<strong-random-value>`
   - `DATABASE_URL=<postgres-url>`
   - `ALLOWED_HOSTS=.onrender.com` (or `.up.railway.app`)
   - `CSRF_TRUSTED_ORIGINS=https://your-app.onrender.com`
   - Optional: `LLM_PROVIDER`, `GEMINI_API_KEY`/`OPENAI_API_KEY`, `ELEVENLABS_API_KEY`
5. **Render Build Command:** `./build.sh` (or `pip install -r requirements.txt && python manage.py collectstatic --no-input && python manage.py migrate`)
6. **Start Command (uses `Procfile`):** `gunicorn prepgo.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
7. **Health Check Path:** `/api/health/`
