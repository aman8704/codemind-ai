<div align="center">

# CodeMind AI

**Intelligent GitHub Repository Analyzer: paste a repository link, then talk to the code.**

Developed by **Aman Kumar Pandit**

![CodeMind AI home page](docs/images/home-light.png)

</div>

> **New here?** Read [explain.txt](explain.txt): the whole project explained step by step in simple
> words (how it works, the backend, the frontend and how it was built), written by
> **Aman Kumar Pandit**.

## Contents

- [What is it?](#what-is-it)
- [How does it work?](#how-does-it-work)
- [Website tour](#website-tour)
- [Features](#features)
- [Technology](#technology)
- [Clone the project](#clone-the-project)
- [Set up on your computer](#set-up-on-your-computer): [Windows](#windows-10-or-11) · [macOS](#macos)
- [Configuration](#configuration) · [Troubleshooting](#troubleshooting)
- [Test](#test) · [Architecture](#architecture) · [Security](#security) · [Limitations](#known-limitations)

## What is it?

CodeMind AI is a developer tool that reads a public GitHub repository and lets you ask questions
about it in plain language. Answers point to the files and lines they came from. It can also review
code, map the architecture, write documentation and draft unit tests. AI output can be wrong, so
check the sources it shows.

## How does it work?

1. **Paste a link** to a public GitHub repository.
2. **It reads the code.** Files are downloaded and split into functions and classes. Secrets,
   binaries and build folders are skipped, and the code is never run on your computer.
3. **It builds an index.** Each piece becomes an embedding stored in a vector database.
4. **You ask and explore.** The most relevant code goes to an AI model, which answers with
   references you can open.

![How it works](docs/images/how-it-works.png)

## Website tour

### Home, in light and night themes
The first page explains the product with an animated headline. The theme switch offers **Light**,
**Night** and **System**.

![Home page in the night theme](docs/images/home-dark.png)

### Dashboard
Paste a link and the project appears as a card with its status, languages and shortcuts.

![Dashboard with repository cards](docs/images/dashboard.png)

### Repository overview
File explorer, languages, entry points, dependency diagram and most imported files.

![Repository overview](docs/images/repository.png)

### Choose a project
AI Chat, Code Review, Documentation and Unit Tests each start by selecting a repository.

![Project picker](docs/images/select-project.png)

### AI Chat
Ask questions, keep the conversation history, and click a source to open the file at that line.

![AI chat with source references](docs/images/chat.png)

### Code Review
Findings reported by tools are kept apart from unverified AI suggestions.

![Code review](docs/images/code-review.png)

### Documentation
Generate a README, API, architecture, onboarding or function and class documents, then download.

![Generated documentation](docs/images/documentation.png)

### Unit Tests
Generate pytest tests for a Python function or class, review them, then run them in a sandbox.

![Generated unit tests](docs/images/unit-tests.png)

### Settings
See the model and server configuration, and remove repositories. API keys are never shown.

![Settings page](docs/images/settings.png)

## Features

- **Ingestion:** strict URL validation, GitHub API, filtering of dependencies, binaries, generated
  and sensitive files, secret redaction.
- **Indexing:** Tree-sitter chunks (Python, JavaScript, TypeScript, Java, Kotlin, Go, Rust; line
  windows otherwise), Sentence Transformers, ChromaDB. Unchanged files are not re-indexed.
- **Chat:** retrieval, re-ranking, cited answers with clickable line references.
- **Code review:** Ruff and Bandit (Python), Semgrep (bundled Python and JS/TS rules), plus AI
  suggestions kept separate.
- **Architecture:** modules, imports, endpoints, models, entry points, Mermaid diagram.
- **Documentation:** README, API, code, architecture and onboarding documents.
- **Unit tests:** generate for a Python function or class, review, run in a Docker sandbox.

## Technology

| Part | Tools |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic |
| AI | Any OpenAI-compatible model (Ollama, Groq, OpenAI), Sentence Transformers, custom RAG |
| Data | SQLite (PostgreSQL migrations supported), ChromaDB |
| Code analysis | Tree-sitter, Ruff, Bandit, Semgrep |
| Frontend | React, TypeScript, Tailwind CSS, Vite |

## Clone the project

Cloning means downloading a copy of the project to your computer. Install
[Git](https://git-scm.com/downloads), open a terminal (PowerShell on Windows) and run:

```bash
git clone https://github.com/aman8704/codemind-ai.git
cd codemind-ai
```

No GitHub account is needed. To get later updates, run `git pull` inside the `codemind-ai` folder.
Without Git, click **Code → Download ZIP** on the GitHub page and unzip it.

Then open [explain.txt](explain.txt) to understand the project, and follow the setup below to run it.

## Set up on your computer

You need **Git**, **[uv](https://docs.astral.sh/uv/)** (it installs Python 3.12 for you),
**Node.js 24** and an AI model. The steps below use [Ollama](https://ollama.com), which is free and
runs on your computer. Docker is optional and only needed to run generated tests.

Allow a few gigabytes of disk space. The first install and the first analysis download large files.

### Windows 10 or 11

Requires 64-bit (x64) Windows. These steps have not yet been tried on a Windows machine.

**1. Install the tools** (PowerShell), then close and reopen PowerShell:

```powershell
winget install --id Git.Git -e
winget install --id astral-sh.uv -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id Ollama.Ollama -e
winget install --id Microsoft.VCRedist.2015+.x64 -e
```

**2. Download the model**, and the project if you have not [cloned it](#clone-the-project) yet

```powershell
ollama pull llama3.2:3b
git clone https://github.com/aman8704/codemind-ai.git
cd codemind-ai
```

**3. Start the backend**

```powershell
cd backend
copy .env.example .env
notepad .env        # see Configuration below
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --port 8010
```

**4. Start the frontend** in a second PowerShell window, from the `codemind-ai` folder:

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.

### macOS

Requires an Apple Silicon Mac (M1 or newer) with macOS 14 or newer. Intel Macs are not supported,
because the machine learning library has no package for them.

**1. Install the tools** with [Homebrew](https://brew.sh):

```bash
brew install git uv node ollama
brew services start ollama
```

**2. Download the model**, and the project if you have not [cloned it](#clone-the-project) yet

```bash
ollama pull llama3.2:3b
git clone https://github.com/aman8704/codemind-ai.git
cd codemind-ai
```

**3. Start the backend**

```bash
cd backend
cp .env.example .env
open -e .env        # see Configuration below
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --port 8010
```

**4. Start the frontend** in a second terminal, from the `codemind-ai` folder:

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. Next time, only the last command of steps 3 and 4 is needed.

## Configuration

Edit `backend/.env` and restart the backend after changes.

**Local model (Ollama, no key):** remove the `#` in front of the four Ollama lines, and add `#` in
front of the Groq `CODEMIND_LLM_BASE_URL` and `CODEMIND_LLM_MODEL` lines.

```ini
CODEMIND_LLM_BASE_URL=http://localhost:11434/v1
CODEMIND_LLM_MODEL=llama3.2:3b
CODEMIND_MAX_CONTEXT_CHARS=9000
CODEMIND_LLM_TIMEOUT_SECONDS=240
```

**Hosted model:** set `CODEMIND_LLM_BASE_URL`, `CODEMIND_LLM_API_KEY` and `CODEMIND_LLM_MODEL` for
your provider. Code excerpts are then sent to that provider.

**Optional:**
- `CODEMIND_GITHUB_TOKEN` raises GitHub's limit from 60 to 5000 requests an hour.
- To run generated tests, install Docker Desktop, run `docker build -t codemind-sandbox sandbox`
  in the `backend` folder, and set `CODEMIND_ENABLE_TEST_EXECUTION=true`.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Cannot reach the backend (502)" | Start the backend and leave its window open. |
| "Address already in use" | The backend is already running, or another program uses port 8010. |
| Windows blocks `npm` as a script | Type `npm.cmd` instead of `npm`. |
| Chat says the model is not configured | Check `backend/.env`, then restart the backend. |
| Answers are slow or weak | Small local models are limited. Try a larger or hosted model. |

Without an AI model, indexing, architecture, static review and factual API, architecture and code
documents still work. API docs are at http://127.0.0.1:8010/api/docs. To use another API port, set
`API_PROXY_TARGET=http://127.0.0.1:<port>` for the frontend. Hosting:
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Test

```bash
cd backend && uv run pytest && uv run ruff check .
cd frontend && npm test && npm run build
```

## Architecture

```mermaid
flowchart LR
  UI[React UI] -->|/api| API[FastAPI routes]
  API --> JOB[Indexing job]
  JOB --> GH[GitHub API]
  JOB --> P[Tree-sitter chunker] --> E[Embeddings] --> V[(ChromaDB)]
  JOB --> DB[(SQLite / PostgreSQL)]
  API --> RAG[RAG pipeline] --> V
  RAG --> LLM[LLM API]
  API --> SA[Ruff / Bandit / Semgrep]
  API --> SB[Docker sandbox]
```

```
backend/app/
  api/          routes and dependencies (HTTP only)
  services/     indexing job and component wiring
  ingestion/    URL validation, GitHub client, file filters, archive reader
  parsing/      Tree-sitter symbols and chunking
  embeddings/   vectorstore/   rag/   llm/
  analysis/     static tools, AI review, architecture
  generation/   documentation and tests
  sandbox/      Docker test runner
  core/  db/  schemas/
frontend/src/   api/  components/  pages/
```

### API

All under `/api/repositories`: `POST /analyze`, `GET /`, `GET|DELETE /{id}`, `GET /{id}/status`,
`/files`, `/files/content`, `/symbols`, `/architecture`, `POST /{id}/chat`, `GET
/{id}/chat/sessions`, `POST /{id}/review`, `/documentation`, `/tests`, `/tests/{test_id}/run`.

After changing a model: `uv run alembic revision --autogenerate -m "..."`, review the file, then
`uv run alembic upgrade head`.

## Security

- Repository code is parsed, never executed on the host. Generated tests run only on request, after
  review, in a container with no network, no host mounts, a read-only root and resource limits.
- Only `api.github.com` and `codeload.github.com` are contacted for repositories.
- Repository text is fenced as untrusted data in prompts. This reduces prompt injection but cannot
  eliminate it: treat AI output as suggestions.
- Secret redaction is pattern based and will miss some secrets. Code chunks are sent to the LLM
  provider you configure.
- A single optional bearer token and per-process rate limiting; there are no user accounts.
- A locally run API without a token trusts anyone who can reach it: keep it on 127.0.0.1.

## Known limitations

- Public repositories only. The first 1,500 files / 20 MB of text are indexed (configurable).
- Answer quality depends on the model; small local models make mistakes and may omit citations.
- Citation checks confirm that a source exists, not that the claim follows from it.
- The sandbox has pytest only: tests needing third-party packages will fail to import.

---

<div align="center">Developed by <b>Aman Kumar Pandit</b></div>
