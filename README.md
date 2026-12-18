# LogLens

## 1. Project Overview

LogLens analyzes application logs from multiple services, identifies recurring error patterns, investigates potential root causes, and generates evidence-backed diagnostic reports with short-term and long-term remediation recommendations.

## 2. Key Features

- **Multi-Format Log Ingestion:** Uploads and parses plain text, JSONL, Python, and Java/Spring logs with support for multiline tracebacks and stack traces.
- **Log Grouping & Evidence Selection:** Groups recurring error patterns, summarizes service and severity statistics, and selects relevant log entries for investigation.
- **Multi-Agent Investigation:** Uses separate Analysis, Investigation, Validation, and Resolution stages to identify potential root causes and recommend fixes.
- **Evidence-Based Reports:** Generates diagnostic reports with root-cause findings, confidence levels, and references to specific log lines.
- **Execution Audit Trail:** Records investigation stages, execution details, and uploaded file information for traceability.
- **Authentication & Investigation History:** Provides user authentication and a searchable, sortable, and paginated investigation history with live status updates.
- **Interactive Reports:** Displays investigation summaries, confirmed, probable, and inconclusive findings, supporting evidence, and short-term and long-term recommendations.

## 3. Tech Stack

- **Backend:** Python, FastAPI, PostgreSQL, SQLAlchemy, Pydantic
- **AI & Orchestration:** LangGraph, LangChain, Groq API, OpenAI-compatible LLMs
- **Frontend:** React, TypeScript, Tailwind CSS
- **Authentication:** JWT, Argon2
- **Infrastructure:** Docker, Docker Compose

## 4. Project Structure

```text
loglens/
├── backend/
│   ├── app/
│   │   ├── agents/          # Analysis, investigation, and resolution agents
│   │   ├── api/             # API routes, authentication, and middleware
│   │   ├── core/            # Configuration, logging, and security
│   │   ├── database/        # SQLAlchemy models and database sessions
│   │   ├── integrations/    # LLM provider integration
│   │   ├── log_processing/  # Parsing, normalization, grouping, and retrieval
│   │   ├── schemas/         # Request, response, and agent schemas
│   │   ├── services/        # File handling, audit, and investigation services
│   │   ├── storage/         # Uploaded log file storage
│   │   └── workflows/       # LangGraph state, nodes, and routing
│   ├── tests/               # Unit and integration tests
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # Reusable UI and report components
│   │   ├── context/         # Authentication context
│   │   ├── pages/           # Application pages
│   │   ├── services/        # API client and services
│   │   └── types/           # TypeScript types
│   ├── .env.example
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.ts
└── docker-compose.yml
```

## 5. Prerequisites

- Docker and Docker Compose (recommended).
- An OpenAI-compatible LLM API key (Groq is used by default).
- For local development without Docker:
  - Python 3.12+
  - Node.js 22+ and npm
  - PostgreSQL 16+

## 6. Installation & Setup

1. **Clone the repository:**

   ```bash
   git clone <your-repo-url>
   cd loglens
   ```

2. **Create environment files:**

   ```bash
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   ```

3. **Configure backend environment variables:**

   Add your LLM API key and generate a secure JWT secret:

   ```bash
   openssl rand -hex 32
   ```

   Add the generated secret to `JWT_SECRET` and your provider key to `LLM_API_KEY` in `backend/.env`.

## 7. Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Default / Example |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+psycopg://loglens:loglens@localhost:5432/loglens` |
| `JWT_SECRET` | Secret used to sign JWT tokens | Generated secret |
| `JWT_EXPIRE_MINUTES` | JWT token lifetime in minutes | `1440` |
| `STORAGE_DIR` | Directory for uploaded log files | `storage` |
| `MAX_FILE_SIZE_MB` | Maximum size allowed per uploaded file | `10` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173` |
| `LLM_API_KEY` | LLM provider API key | Your Groq API key |
| `LLM_BASE_URL` | OpenAI-compatible API endpoint | `https://api.groq.com/openai/v1` |
| `LLM_ANALYSIS_MODEL` | Model used for initial analysis | `openai/gpt-oss-20b` |
| `LLM_INVESTIGATION_MODEL` | Model used for root-cause investigation | `openai/gpt-oss-120b` |
| `LLM_RESOLUTION_MODEL` | Model used for recommendations | `qwen/qwen3.8-27b` |
| `ANALYSIS_EVIDENCE_BUDGET` | Maximum evidence lines for analysis | `30` |
| `INVESTIGATION_EVIDENCE_BUDGET` | Maximum evidence lines for investigation | `30` |
| `INVESTIGATION_GROUP_BUDGET` | Maximum event groups for investigation | `12` |
| `MAX_RECORD_RAW_CHARS` | Maximum raw characters per log record in LLM input | `250` |
| `MAX_LLM_PAYLOAD_CHARS` | Character limit for the serialized LLM payload | `14000` |

### Frontend (`frontend/.env`)

| Variable | Description | Default |
|---|---|---|
| `VITE_API_BASE_URL` | Backend API base URL | `http://localhost:8000` |

## 8. Running the Project

### Using Docker Compose (Recommended)

Build and start the application:

```bash
docker compose up -d --build
```

Access the services:

- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **PostgreSQL:** `localhost:5432`

### Running Locally Without Docker

**Start the backend:**

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment and install dependencies:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Start the frontend in a separate terminal:**

```bash
cd frontend
npm install
npm run dev
```

**Run backend tests:**

```bash
cd backend
python -m pytest
```