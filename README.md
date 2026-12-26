# ArchitectAI

Turn a plain-English system description into software design artifacts:

- ER, class, sequence and use-case diagrams (PlantUML)
- SQL database schema
- Recommended tech stack (JSON)

Each output is validated against domain rules and automatically re-generated when it scores low. Names only count when they are really part of the output: entities and classes must be declared, tables must be created, and anything inside comments, notes or titles is ignored. Class diagrams must also include methods. If a provider is down or out of quota, requests fail over to another configured provider, and finally to a pre-generated dataset (`dataset/dataset.json`).

Supported LLM providers: Gemini, Groq, Mistral, Cohere, OpenRouter.

## Agent mode

Tick **Agent mode** in the UI (or call `POST /agent`) to let an LLM planner drive the work instead of a fixed pipeline. At each step the planner sees the current state and picks one tool:

| Tool | What it does |
| --- | --- |
| `analyze_requirements` | Builds the shared spec (entities, actors, relationships) |
| `generate` | Creates an artifact, or revises it with specific fix instructions |
| `validate` | Domain-rule score (0-4) and missing items |
| `render_check` | Renders a diagram on the PlantUML server and reports syntax errors |
| `sql_check` | Checks the schema against the selected database's syntax rules, creates it in SQLite and checks every foreign key target exists. SQLite schemas are really executed; for PostgreSQL/MySQL, SQLite is only an approximation: errors every database rejects (trailing commas, unbalanced parentheses) still fail, while tables SQLite can't parse make the check *incomplete*. An incomplete check is shown as an open issue but is never sent back as a fix request |
| `consistency_check` | Checks diagrams and schema use the spec's entities, tables and actors |
| `finish` | Stops once all 6 artifacts exist |

Guardrails: a step limit (`max_steps`, default 22), at most 2 revisions per artifact (a revision that scores lower is rejected unless the current version failed its render/SQL check), and a deterministic fallback policy when the planner's reply is not valid JSON. The response has the same keys as `/generate` plus `agent.trace` (every thought, tool call and observation), shown in the UI as the agent trace.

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

### Optional settings

| Variable | Where | Default | Purpose |
| --- | --- | --- | --- |
| `GEMINI_MODEL`, `GROQ_MODEL`, `MISTRAL_MODEL`, `OPENROUTER_MODEL` | `.env` | see `.env.example` | Override a provider's model |
| `SQL_DIALECT` | `.env` | `postgresql` | Default database for generated SQL (`postgresql`, `mysql`, `sqlite`); the UI's **SQL Database** selector overrides it per request |
| `PLANTUML_SERVER` | `.env` | `https://www.plantuml.com/plantuml` | Server used by Agent mode's diagram render check |
| `VITE_API_URL` | frontend env | `http://127.0.0.1:8000/generate` | Backend address. Set it when hosting the backend elsewhere, e.g. `VITE_API_URL=https://api.example.com/generate npm run build`. `VITE_API_URL=/generate` uses the Vite dev proxy to port 8000 |
| `VITE_PLANTUML_URL` | frontend env | `https://www.plantuml.com/plantuml` | Server that renders diagram previews in the browser |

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
`sql_dialect` (optional): `postgresql` | `mysql` | `sqlite`
`spec` (optional): the `spec` returned by an `all` run. Send it back when regenerating one output so names stay consistent with the other outputs.

`POST /agent`

```json
{ "description": "A library system with books, members and borrowing records", "llm": "groq", "max_steps": 22 }
```

## Reproducing the evaluation (dataset comparison)

These scripts produce the per-provider datasets in `dataset/` and the comparison table in `comparison_results.csv`:

1. Load your keys into the shell (the scripts read environment variables, not `.env`):
   ```bash
   set -a; source .env; set +a
   ```
2. Generate a dataset for each provider. Each script runs the 30 descriptions listed in `descriptions.txt`:
   ```bash
   python generate_dataset.py             # Gemini     -> dataset/dataset.json
   python generate_dataset_groq.py        # Groq       -> dataset/dataset_groq.json
   python generate_dataset_mistral.py     # Mistral    -> dataset/dataset_mistral.json
   python generate_dataset_cohere.py      # Cohere     -> dataset/dataset_cohere.json
   python generate_dataset_openrouter.py  # OpenRouter -> dataset/dataset_openrouter.json
   ```
   `fix_openrouter.py` re-runs OpenRouter entries that failed.
3. Compare them:
   ```bash
   python compare_datasets.py             # -> comparison_results.csv
   ```

## Limitations

- **Diagram previews use a public server.** By default, diagram text is sent to plantuml.com for rendering. Don't enter confidential details, or run your own server (`docker run -p 8080:8080 plantuml/plantuml-server`) and set `VITE_PLANTUML_URL` and `PLANTUML_SERVER` to `http://localhost:8080`.
- **Scores are automatic checks, not an expert review.** They confirm that expected names and structure are present and, in Agent mode, that diagrams render and the SQL runs. They do not prove a design is correct, so review the outputs before using them.
- **Backups follow the selected database.** If every provider fails, saved backup outputs are used, but a saved DB schema or tech stack written for a different database is replaced by an error.
- **Domain rules cover common systems only.** Descriptions that don't match a known domain get structural checks only.
- **Hosting online needs configuration.** Build the frontend with `VITE_API_URL` pointing to your hosted backend.
