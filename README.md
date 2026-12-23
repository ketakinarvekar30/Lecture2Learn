# Lecture2Learn

Lecture2Learn turns lecture material into study resources and tracks learning progress in a local SQLite database.

## Current features

- Text-based PDF uploads with Gemini summaries and detailed notes
- Timestamp-preserving YouTube transcript processing when captions are available
- Persisted lecture-linked flashcards
- Multiple-choice quizzes with server-side scoring and answer keys hidden until submission
- Topic analytics calculated from saved quiz answers
- Persistent, categorized learning memory with quiz evidence and student preferences
- Explanations, flashcards, and quizzes personalized with relevant saved learning context
- Revision tasks informed by recent quiz answers and historical learning memory

The app currently uses a single local learner profile and has no authentication. Scanned PDFs are reported as unreadable; OCR is not included. YouTube video content is not processed directly: only captions/transcripts are used.

## Learning memory workflow

The **My learning memory** page shows saved learning preferences and quiz-derived facts, including why each fact was recorded, its source, confidence, and creation/update times. Students can update their explanation style, preferred language, and learning goal, or delete individual memories.

Submitted quiz answers update a per-topic proficiency memory. Accuracy below 70% is categorized as a weak concept; accuracy of 80% or higher is categorized as a strong concept. Repeated selection of the same incorrect answer within a topic is recorded as a misconception only when it appears on multiple questions or attempts; the memory includes the related correct answers and quiz explanations. The latest quiz is also stored as a progress update. Existing topic and misconception memories are updated rather than duplicated as new evidence arrives.

Before generating study summaries, flashcards, or quizzes, the backend retrieves relevant memories using lecture text and topic overlap, while always including learning preferences and goals. The AI is instructed to use memory to adapt style and emphasis, not as evidence for lecture facts. The revision planner combines the latest ten answers per topic with historical weak/strong concepts, misconceptions, goals, and explanation-style preferences.

Workflow demonstration: save a learning goal in **My learning memory**, process a lecture containing that topic, generate study resources, then submit a quiz. The memory page will show the goal and quiz-derived progress; after the same wrong answer recurs across questions or attempts, it will show a misconception with its evidence. Generating the revision plan then produces a focused review task. Memory is local to the app's single learner profile; it is not account-based or shared across users.

## Backend setup (PowerShell)

```powershell
cd C:\Projects\Lecture2Learn\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-youtube.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

If `backend\.env` already exists, this command keeps it unchanged.
Set `GEMINI_API_KEY` in `backend\.env`. Keep the key in the backend only. `GEMINI_MODEL` defaults to `gemini-3.6-flash`; if it returns a 503 or 504, generation retries once using `GEMINI_FALLBACK_MODEL` (`gemini-3.1-flash-lite` by default). Summaries, flashcards, and quizzes each use one model request per lecture operation. Provider requests time out after 60 seconds without SDK retries, and the browser stops waiting for a PDF upload after 3 minutes with a message. `DATABASE_URL` defaults to `backend\lecture2learn.db`.

Start the API from the backend folder:

```powershell
python -m uvicorn main:app --reload
```

The interactive API documentation is at `http://127.0.0.1:8000/docs`.

## Frontend setup

In a second PowerShell terminal:

```powershell
cd C:\Projects\Lecture2Learn\frontend
npm install
npm run dev
```

Vite serves the app at `http://localhost:5173` and calls the API at `http://127.0.0.1:8000`.

## Tests

```powershell
cd C:\Projects\Lecture2Learn\backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
cd ..\frontend
npm run lint
npm run build
```

Backend tests use generated PDFs and mock Gemini responses, so they do not send lecture content or API credentials to an external service.

## Main API routes

- `POST /api/lectures/upload`, `GET /api/lectures/`, `GET /api/lectures/{id}`
- `POST /api/lectures/{id}/flashcards/generate`, `GET /api/lectures/{id}/flashcards`
- `POST /api/lectures/{id}/quizzes/generate`, `GET /api/quizzes/{id}`
- `POST /api/quizzes/{id}/attempts`, `POST /api/quiz-attempts/{id}/submit`
- `GET /api/analytics`
- `GET /api/memory`, `PUT /api/memory/preferences`, `DELETE /api/memory/{id}`
- `GET /api/revision-plan`, `POST /api/revision-plan/generate`, `PATCH /api/revision-plan/{id}`
- `POST /api/youtube/process`

Database setup is additive: new tables are created and the two optional lecture source columns are added to existing SQLite databases without dropping saved lecture data.

## Team

Panda._.girls

- Ketaki Narvekar
- Tanu Yadav

## Hackathon

LearningPanda National AI Agent Hackathon 2026
