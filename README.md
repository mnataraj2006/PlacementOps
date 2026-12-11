# PlacementOps — Autonomous Campus Recruitment Workflow Agent

**Hackathon:** Vlinder Beyond the Chat Box AI Agent Hackathon (Track 1: Autopilot)

PlacementOps is an autonomous, stateful campus recruitment workflow agent that ingests company recruitment emails or documents, extracts structured eligibility criteria, plans and executes multi-step placement operations, enforces human-in-the-loop placement officer approval before outbound communication, and produces auditable execution reports.

## Architecture Overview

- **Frontend:** React + Vite + Tailwind CSS
- **Backend:** Python + FastAPI
- **Database:** MySQL 8.0 with SQLAlchemy 2.x & Alembic migrations
- **AI Layer:** Gemini API behind a replaceable `LLMProvider` interface
- **Agent Engine:** Custom deterministic-guarded Python state machine & task planner
- **Background Jobs:** APScheduler + persistent database job state
- **Auth & Security:** JWT authentication + Role-Based Access Control (RBAC)
- **Deployment:** Docker Compose

## Quick Start (Local Development)

### 1. Environment Setup
```bash
cp .env.example .env
# Edit .env with your MySQL, JWT, and API configuration
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Health check: `GET http://localhost:8000/api/v1/health`

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Frontend dev server: `http://localhost:5173`

### 4. Running Tests
```bash
cd backend
pytest
```

## Project Documentation
- [PROJECT_PLAN.md](PROJECT_PLAN.md) — Phased implementation roadmap and architecture decisions.
- [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) — Chronological engineering log and verification records.
