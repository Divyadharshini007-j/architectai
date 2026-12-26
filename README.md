# ArchitectAI

Turn a plain-English system description into software design artifacts:

- ER, class, sequence and use-case diagrams (PlantUML)
- SQL database schema
- Recommended tech stack (JSON)

Each output is validated against domain rules and automatically re-generated when it scores low. If a provider is down or out of quota, requests fail over to another configured provider, and finally to a pre-generated dataset (`dataset/dataset.json`).

Supported LLM providers: Gemini, Groq, Mistral, Cohere, OpenRouter.

## Agent mode

Tick **Agent mode** in the UI (or call `POST /agent`) to let an LLM planner drive the work instead of a fixed pipeline. At each step the planner sees the current state and picks one tool:

| Tool | What it does |
| --- | --- |
| `analyze_requirements` | Builds the shared spec (entities, actors, relationships) |
| `generate` | Creates an artifact, or revises it with specific fix instructions |
| `validate` | Domain-rule score (0-4) and missing items |
| `render_check` | Renders a diagram on the PlantUML server and reports syntax errors |
| `sql_check` | Runs the schema in SQLite and checks every foreign key target exists |
| `consistency_check` | Checks diagrams and schema use the spec's entities, tables and actors |
| `finish` | Stops once all 6 artifacts exist |

Guardrails: a step limit (`max_steps`, default 22), at most 2 revisions per artifact, and a deterministic fallback policy when the planner's reply is not valid JSON. The response has the same keys as `/generate` plus `agent.trace` (every thought, tool call and observation), shown in the UI as the agent trace.

## Project layout

| Path | Purpose |
| --- | --- |
| `main.py` | FastAPI backend (`/generate`, `/agent`, `/health`) |
| `agent.py` | Agent mode: planner loop and tools |
| `validators.py` | Domain detection, output validation and auto-fix prompts |
| `frontend/` | React + TypeScript + Tailwind UI (Vite) |
| `dataset/` | Pre-generated outputs used as backup |
| `generate_dataset*.py`, `compare_datasets.py` | Scripts to build and compare datasets per provider |
| `test_apis.py` | Quick check that each provider's API key works |

## Setup

### 1. Backend

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then add your API keys
uvicorn main:app --reload --port 8000
```

You only need keys for the providers you want to use.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

The frontend calls `http://127.0.0.1:8000/generate` by default. To change it, set `VITE_API_URL` (for example `VITE_API_URL=/generate`, which uses the Vite dev proxy to port 8000).

## API

`POST /generate`

```json
{
  "description": "A library system with books, members and borrowing records",
  "llm": "groq",
  "output_type": "all"
}
```

`llm`: `gemini` | `groq` | `mistral` | `cohere` | `openrouter`
`output_type`: `all` | `er_diagram` | `class_diagram` | `sequence_diagram` | `usecase_diagram` | `db_schema` | `tech_stack`

`POST /agent`

```json
{ "description": "A library system with books, members and borrowing records", "llm": "groq", "max_steps": 22 }
```
