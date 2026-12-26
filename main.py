from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import requests
import time
import json
import os
import re
import difflib
import random

try:  # optional: pip install python-dotenv
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from validators import (
    detect_domain,
    validate_output,
    auto_fix_prompt,
)
from agent import ArchitectAgent, CLASS_DIAGRAM_DETAIL, detect_sql_dialect

app = FastAPI()

# allow_credentials removed: browsers reject "*" origins combined with credentials,
# and this app doesn't use cookies.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── API Keys (read from environment / .env — never hardcode) ────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
COHERE_API_KEY = os.getenv("COHERE_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

# gemini-2.0-flash / flash-lite were shut down on 1 June 2026 -> use a current model
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-3.1-flash-lite")
# Groq retired llama-3.3-70b-versatile on 16 Aug 2026; gpt-oss-120b is Groq's recommended replacement
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b")
MISTRAL_MODEL = (os.getenv("MISTRAL_MODEL") or "mistral-small-latest")
# Free OpenRouter models rotate often. "openrouter/free" is a router that picks a
# currently-free model for you, so it doesn't break when a specific one is removed.
OPENROUTER_MODEL = (os.getenv("OPENROUTER_MODEL") or "openrouter/free")

# Which database the generated SQL (and tech stack) should target
SQL_DIALECTS = {"postgresql": "PostgreSQL", "mysql": "MySQL", "sqlite": "SQLite"}
DEFAULT_SQL_DIALECT = (os.getenv("SQL_DIALECT") or "postgresql").lower()


def sql_dialect_name(key: str) -> str:
    name = SQL_DIALECTS.get((key or DEFAULT_SQL_DIALECT).lower())
    if not name:
        raise HTTPException(status_code=400, detail=f"Unknown sql_dialect: {key}. Use one of {', '.join(SQL_DIALECTS)}")
    return name


GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"
COHERE_URL = "https://api.cohere.com/v2/chat"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

OUTPUT_KEYS = ["er_diagram", "class_diagram", "sequence_diagram", "usecase_diagram", "db_schema", "tech_stack"]
MAX_FIX_ATTEMPTS = 2  # extra LLM calls per output when score < 3

# ─── Dataset Backup ───────────────────────────────────────────────────────────
DATASET_PATH = os.path.join(os.path.dirname(__file__), "dataset", "dataset.json")
dataset_backup = []
if os.path.exists(DATASET_PATH):
    try:
        with open(DATASET_PATH, "r", encoding="utf-8") as f:
            dataset_backup = json.load(f)
    except json.JSONDecodeError:
        print("[ArchitectAI] dataset.json is not valid JSON — backup disabled")

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "system", "management", "application",
    "app", "platform", "online", "from", "into", "their", "will", "can", "should", "have",
}


def _words(s: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2 and w not in STOPWORDS}


def _stringify(value) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return json.dumps(value, indent=2)


FILLER = STOPWORDS | {
    "build", "make", "create", "design", "generate", "develop", "need", "want", "please",
    "software", "website", "web", "project", "portal", "service", "services", "tool",
    "using", "based", "simple", "new", "give", "show",
}


def _stem(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def _meaningful(text: str) -> list:
    """Content words only, crude plural stripping ('super','market' kept; 'build','system' dropped)."""
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in FILLER]


def get_backup(description: str):
    """Find the dataset record for a (possibly short / differently worded) description."""
    desc = description.lower().strip()
    for record in dataset_backup:
        if record.get("description", "").lower().strip() == desc:
            return record

    utoks = _meaningful(description)
    if not utoks:
        return None
    user_domain = detect_domain(description)

    best, best_score = None, 0.0
    for record in dataset_backup:
        rdesc = record.get("description", "")
        rset = set(_meaningful(rdesc))
        if not rset:
            continue

        matched = set()
        # single words (with a typo tolerance for longer words)
        for i, t in enumerate(utoks):
            if t in rset or (len(t) >= 5 and difflib.get_close_matches(t, rset, n=1, cutoff=0.85)):
                matched.add(i)
        # joined neighbours: "super" + "market" -> "supermarket"
        for i in range(len(utoks) - 1):
            joined = utoks[i] + utoks[i + 1]
            if joined in rset or (len(joined) >= 6 and difflib.get_close_matches(joined, rset, n=1, cutoff=0.9)):
                matched.update({i, i + 1})

        coverage = len(matched) / len(utoks)
        same_domain = user_domain != "generic" and detect_domain(rdesc) == user_domain
        if coverage < 0.5 and not same_domain:
            continue
        score = coverage + (1.0 if same_domain else 0.0)
        if score > best_score:
            best, best_score = record, score
    return best


def normalized_backup(record: dict) -> dict:
    """Backup record -> {output_key: string}, tech_stack as pretty JSON text."""
    return {k: _stringify(record.get(k, "")) for k in OUTPUT_KEYS}


def backup_for_dialect(data: dict, dialect: str):
    """Saved backups were written for various databases. Don't hand out a schema or tech
    stack for a different database than the one selected; return an explicit error instead."""
    key = dialect.lower()
    out, skipped = dict(data), []
    schema_db = detect_sql_dialect(data.get("db_schema", ""))
    if schema_db and schema_db != key:
        skipped.append("db_schema")
    stack_dbs = {db for db, pattern in (("postgresql", r"postgres"), ("mysql", r"mysql|mariadb"), ("sqlite", r"sqlite"))
                 if re.search(pattern, data.get("tech_stack", ""), re.I)}
    if stack_dbs and key not in stack_dbs:
        skipped.append("tech_stack")
    for k in skipped:
        label = "DB schema" if k == "db_schema" else "tech stack"
        out[k] = (f"ERROR: the saved backup {label} is for a different database than {dialect}. "
                  "Try again when an AI provider is available.")
    return out, skipped

# ─── LLM Functions (timeout = 20s to avoid hanging) ──────────────────────────
# Quota / resilience settings. All can be tuned from .env because provider limits change.
REQUEST_TIMEOUT = (float(os.getenv("CONNECT_TIMEOUT", "10")), float(os.getenv("READ_TIMEOUT", "45")))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "2"))                  # extra attempts per call
BACKOFF_BASE = float(os.getenv("BACKOFF_BASE", "2"))              # 2s, 4s, 8s ... (+ jitter)
MAX_BACKOFF_WAIT = float(os.getenv("MAX_BACKOFF_WAIT", "20"))     # never sleep longer than this
MIN_GAP_SECONDS = float(os.getenv("MIN_GAP_SECONDS", "1.5"))      # min spacing between calls to one provider
MAX_CALLS_PER_REQUEST = int(os.getenv("MAX_CALLS_PER_REQUEST", "24"))  # caps auto-fix calls
RETRY_STATUS = {429, 500, 502, 503, 504}
_last_call = {}


def _throttle(url):
    """Keep a minimum gap between calls to the same provider (calls are sequential, never parallel)."""
    gap = time.time() - _last_call.get(url, 0)
    if gap < MIN_GAP_SECONDS:
        time.sleep(MIN_GAP_SECONDS - gap)
    _last_call[url] = time.time()


def _backoff(attempt):
    """Exponential backoff with jitter: ~2s, ~4s, ~8s ..."""
    return min(BACKOFF_BASE * (2 ** attempt), MAX_BACKOFF_WAIT) * random.uniform(0.75, 1.25)


def _retry_after(response):
    try:
        return float(response.headers.get("retry-after", ""))
    except (ValueError, TypeError):
        return 0.0


def _post(url, headers, body):
    """POST with timeouts, throttling and exponential backoff.
    Only temporary problems are retried (429, 5xx, timeouts, connection errors).
    Auth errors (401/403) and unknown-model errors (404) fail immediately.
    If a provider asks us to wait longer than MAX_BACKOFF_WAIT, we give up on it at once
    so the router can fail over to another provider instead of stalling the request."""
    for attempt in range(MAX_RETRIES + 1):
        _throttle(url)
        try:
            response = requests.post(url, json=body, headers=headers, timeout=REQUEST_TIMEOUT)
        except (requests.Timeout, requests.ConnectionError):
            if attempt == MAX_RETRIES:
                raise
            time.sleep(_backoff(attempt))
            continue
        if response.status_code in RETRY_STATUS and attempt < MAX_RETRIES:
            wait = _retry_after(response)
            if wait > MAX_BACKOFF_WAIT:
                response.raise_for_status()
            time.sleep(wait if wait > 0 else _backoff(attempt))
            continue
        response.raise_for_status()
        return response


def _mask(text: str) -> str:
    for k in (GEMINI_API_KEY, GROQ_API_KEY, MISTRAL_API_KEY, COHERE_API_KEY, OPENROUTER_API_KEY):
        if k:
            text = text.replace(k, "***")
    return text


def _http_reason(resp) -> str:
    """Short provider message, e.g. 'model not found' vs 'quota exhausted' vs 'API key not valid'."""
    try:
        data = resp.json()
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict):
            msg = err.get("message") or err.get("status") or ""
        elif isinstance(err, str):
            msg = err
        elif isinstance(data, dict):
            msg = data.get("message", "")
        else:
            msg = ""
    except ValueError:
        msg = resp.text
    return _mask(" ".join(str(msg).split()))[:160]


def _fail(name: str, e: Exception) -> str:
    # Never put the raw exception text in the result: for HTTP errors it
    # contains the request URL, which can include an API key.
    if isinstance(e, requests.HTTPError) and e.response is not None:
        reason = _http_reason(e.response)
        return f"ERROR: {name} returned HTTP {e.response.status_code}" + (f" - {reason}" if reason else "")
    return f"ERROR: {name} request failed ({type(e).__name__})"


def _openai_style(name, url, key, model, prompt, extra_headers=None):
    if not key:
        return f"ERROR: {name} API key is not set"
    try:
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        if extra_headers:
            headers.update(extra_headers)
        body = {"model": model, "messages": [{"role": "user", "content": prompt}]}
        response = _post(url, headers, body)
        return response.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return _fail(name, e)


def ask_gemini(prompt):
    if not GEMINI_API_KEY:
        return "ERROR: Gemini API key is not set"
    try:
        headers = {"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}
        body = {"contents": [{"parts": [{"text": prompt}]}]}
        response = _post(GEMINI_URL, headers, body)
        return response.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        return _fail("Gemini", e)


def ask_groq(prompt):
    return _openai_style("Groq", GROQ_URL, GROQ_API_KEY, GROQ_MODEL, prompt)


def ask_mistral(prompt):
    return _openai_style("Mistral", MISTRAL_URL, MISTRAL_API_KEY, MISTRAL_MODEL, prompt)


def ask_openrouter(prompt):
    return _openai_style("OpenRouter", OPENROUTER_URL, OPENROUTER_API_KEY, OPENROUTER_MODEL, prompt)


def ask_cohere(prompt):
    if not COHERE_API_KEY:
        return "ERROR: Cohere API key is not set"
    try:
        headers = {"Authorization": f"Bearer {COHERE_API_KEY}", "Content-Type": "application/json"}
        body = {"model": "command-r-08-2024", "messages": [{"role": "user", "content": prompt}]}
        response = _post(COHERE_URL, headers, body)
        return response.json()["message"]["content"][0]["text"]
    except Exception as e:
        return _fail("Cohere", e)


def get_llm_func(llm: str):
    return {
        "gemini": ask_gemini,
        "groq": ask_groq,
        "mistral": ask_mistral,
        "cohere": ask_cohere,
        "openrouter": ask_openrouter,
    }.get(llm, ask_gemini)


# ─── Error classification + provider failover ────────────────────────────────
FAILOVER_ORDER = ["gemini", "groq", "mistral", "cohere", "openrouter"]
TRANSIENT_KINDS = {"rate_limit", "server", "timeout"}  # worth retrying later


def _error_kind(text: str) -> str:
    """Classify an 'ERROR: ...' string so auth / quota / outage problems are handled separately."""
    if "API key is not set" in text:
        return "no_key"
    if re.search(r"HTTP (401|403)", text):
        return "auth"
    if "HTTP 404" in text:
        return "not_found"
    if "HTTP 429" in text:
        return "rate_limit"
    if re.search(r"HTTP 5\d\d", text):
        return "server"
    if re.search(r"request failed \(\w*(Timeout|ConnectionError)\)", text):
        return "timeout"
    return "other"


def _provider_ready(name: str) -> bool:
    keys = {
        "gemini": GEMINI_API_KEY, "groq": GROQ_API_KEY, "mistral": MISTRAL_API_KEY,
        "cohere": COHERE_API_KEY, "openrouter": OPENROUTER_API_KEY,
    }
    return bool(keys.get(name))


class LLMRouter:
    """Callable like ask_func(prompt). Tries the selected provider first; if it is out of quota,
    down, or misconfigured, it moves on to the next provider that has an API key. A provider that
    failed for a permanent/quota reason is skipped for the rest of the request, so we don't keep
    hitting an exhausted quota. Tracks which provider actually answered."""

    def __init__(self, primary: str, allow_failover: bool = True):
        self.primary = primary if primary in FAILOVER_ORDER else "gemini"
        self.chain = [self.primary]
        if allow_failover:
            self.chain += [p for p in FAILOVER_ORDER if p != self.primary and _provider_ready(p)]
        self.dead = set()
        self.errors = []        # reasons, e.g. "Gemini returned HTTP 429 - ..."
        self.used = []          # providers that produced at least one answer, in order
        self.last_used = None
        self.calls = 0
        self.first_error = None

    def has_budget(self) -> bool:
        return self.calls < MAX_CALLS_PER_REQUEST

    def __call__(self, prompt):
        for name in self.chain:
            if name in self.dead:
                continue
            self.calls += 1
            out = get_llm_func(name)(prompt)
            if isinstance(out, str) and out.startswith("ERROR"):
                reason = out[len("ERROR: "):]
                if reason not in self.errors:
                    self.errors.append(reason)
                self.first_error = self.first_error or out
                if _error_kind(out) != "other":  # "other" = odd reply for this prompt, not a dead provider
                    self.dead.add(name)
                continue
            self.last_used = name
            if name not in self.used:
                self.used.append(name)
            return out
        return self.first_error or "ERROR: no LLM provider available"

# ─── Output cleaning (strip ``` fences / chatter so rendering + validation work)
def clean_output(kind: str, text: str) -> str:
    if not isinstance(text, str):
        return _stringify(text)
    t = text.strip()
    if t.startswith("ERROR"):
        return t
    fence = re.search(r"```[\w+-]*[ \t]*\n(.*?)```", t, re.DOTALL)
    if fence:
        t = fence.group(1).strip()
    if kind.endswith("_diagram"):
        m = re.search(r"@startuml.*?@enduml", t, re.DOTALL | re.IGNORECASE)
        return m.group(0).strip() if m else t
    if kind == "tech_stack":
        m = re.search(r"\{.*\}", t, re.DOTALL)
        if m:
            try:
                return json.dumps(json.loads(m.group(0)), indent=2)
            except json.JSONDecodeError:
                return m.group(0)
    return t

# ─── Shared architecture spec (Requirements Analysis step) ───────────────────
# Runs once before the six generators so they all describe the SAME system
# (same entity names, tables, actors, relationships).
# Uses .replace() instead of .format() because the prompt contains JSON braces.
SPEC_PROMPT = """You are a senior software architect. Analyze this business description: {description}

Produce the shared architecture specification that will be the single source of truth for an ER diagram, class diagram, sequence diagram, use case diagram, SQL schema and tech stack.

Return only a JSON object with these keys:
- "system_name": string
- "actors": [{"name": string, "description": string}]
- "entities": [{"name": PascalCase singular, "table_name": snake_case plural, "attributes": [{"name": snake_case, "type": string, "pk": boolean, "fk": "Entity.attribute" or null, "required": boolean}]}]
- "relationships": [{"from": entity name, "to": entity name, "cardinality": "1:1" | "1:N" | "N:M", "description": string}]
- "use_cases": [{"actor": actor name, "name": string, "description": string}]
- "key_flow": {"name": string, "steps": [{"from": participant, "to": participant, "message": string}]}
- "constraints": [string]

Rules:
- 4 to 10 entities. Model every N:M relationship with an explicit junction entity that is also listed in "entities".
- Every foreign key must reference an entity and attribute that exist in this spec.
- Participants in key_flow must be actors or entity names from this spec.
No explanation, no extra text."""


def validate_spec(spec) -> bool:
    """Sanity-check the spec so the generators never build on a broken foundation."""
    if not isinstance(spec, dict):
        return False
    entities = spec.get("entities")
    if not isinstance(entities, list) or not entities:
        return False
    names = set()
    for e in entities:
        if not isinstance(e, dict) or not e.get("name"):
            return False
        names.add(e["name"])
    rels = spec.get("relationships", [])
    if not isinstance(rels, list):
        return False
    for r in rels:
        if not isinstance(r, dict) or r.get("from") not in names or r.get("to") not in names:
            return False
    return True


def generate_spec(ask_func, description):
    """Returns (spec_dict or None, error_text or None).
    An LLM error is returned as text; an unusable spec returns (None, None)
    so generation simply continues without one."""
    prompt = SPEC_PROMPT.replace("{description}", description)
    for _ in range(2):
        raw = ask_func(prompt)
        if raw.startswith("ERROR"):
            return None, raw
        m = re.search(r"\{.*\}", clean_output("spec", raw), re.DOTALL)
        if m:
            try:
                spec = json.loads(m.group(0))
                if validate_spec(spec):
                    return spec, None
            except json.JSONDecodeError:
                pass
        time.sleep(1)
    print("[ArchitectAI] could not get a valid shared spec — generating without it")
    return None, None


def spec_block(spec) -> str:
    """Text appended to prompts so every agent uses the same names."""
    if not spec:
        return ""
    return (
        "\n\nShared architecture specification (single source of truth). Use these exact entity "
        "names, table names, attributes, relationships and actors. Do not rename, add or drop "
        "any of them:\n" + json.dumps(spec, indent=2)
    )

# ─── Generate with Auto-Fix (up to MAX_FIX_ATTEMPTS retries) ─────────────────
def smart_generate(ask_func, prompt, label, key, description, domain, user_instructions=""):
    output = clean_output(key, ask_func(prompt))
    if output.startswith("ERROR"):
        return output, {"score": 0, "missing": [], "feedback": "LLM call failed"}

    best_out = output
    best_val = validate_output(key, output, domain)

    attempt = 0
    while (best_val["score"] < 3 and attempt < MAX_FIX_ATTEMPTS
           and getattr(ask_func, "has_budget", lambda: True)()):
        attempt += 1
        fix = auto_fix_prompt(description, label, best_out, best_val, domain, attempt, user_instructions)
        if not fix:
            break
        time.sleep(1)
        fixed = clean_output(key, ask_func(fix))
        if fixed.startswith("ERROR"):
            break
        new_val = validate_output(key, fixed, domain)
        if new_val["score"] >= best_val["score"]:
            best_out, best_val = fixed, new_val

    return best_out, best_val

# ─── Request Model ────────────────────────────────────────────────────────────
class DescriptionInput(BaseModel):
    description: str
    llm: str = "gemini"
    output_type: str = "all"
    instructions: str = ""      # optional: what the user wants changed (single-output requests only)
    current_output: str = ""    # the text currently shown/edited in that tab
    use_backup: bool = True     # regenerate sends False so it never swaps in dataset output
    spec: Optional[dict] = None  # shared spec returned by the last "all" run; send it back on
                                 # single-tab regenerate/refine so that tab stays consistent
    allow_failover: bool = True  # if the chosen provider is out of quota/down, try other configured ones
    sql_dialect: str = DEFAULT_SQL_DIALECT  # postgresql | mysql | sqlite

# ─── Routes ───────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generate")
def generate(input: DescriptionInput):
    description = input.description
    llm = input.llm
    ask_func = LLMRouter(llm, input.allow_failover)
    domain = detect_domain(description)

    # Step 1 (full runs only): one requirements-analysis pass -> shared spec.
    # Single-tab requests reuse the spec the frontend sends back (if any).
    spec = input.spec
    spec_error = None
    if input.output_type == "all":
        spec, spec_error = generate_spec(ask_func, description)
        time.sleep(1)
    # Same spec text is also given to the auto-fix prompts
    dialect = sql_dialect_name(input.sql_dialect)
    fix_description = description + spec_block(spec) + f"\nTarget database: {dialect}"

    base = f"""You are a software architect. Based on this business description: {description}{spec_block(spec)}
Generate only the requested output. No explanation, no extra text."""

    prompts = {
        "er_diagram":       base + "\n\nGenerate only the PlantUML ER diagram. Start with @startuml and end with @enduml.",
        "class_diagram":    base + "\n\nGenerate only the PlantUML class diagram. " + CLASS_DIAGRAM_DETAIL + " Start with @startuml and end with @enduml.",
        "sequence_diagram": base + "\n\nGenerate only the PlantUML sequence diagram. Start with @startuml and end with @enduml.",
        "usecase_diagram":  base + "\n\nGenerate only the PlantUML use case diagram with all actors. Start with @startuml and end with @enduml.",
        "db_schema":        base + f"\n\nGenerate only {dialect} SQL CREATE TABLE statements with primary keys and foreign keys. "
                                   f"Use {dialect} data types and syntax so the script runs on {dialect} as-is.",
        "tech_stack":       base + '\n\nGenerate only a JSON object with keys: "frontend", "backend", "database", "authentication", "hosting", "other".'
                                 + f" Use {dialect} as the database.",
    }

    labels = {
        "er_diagram": "ER Diagram",
        "class_diagram": "Class Diagram",
        "sequence_diagram": "Sequence Diagram",
        "usecase_diagram": "Use Case Diagram",
        "db_schema": "DB Schema",
        "tech_stack": "Tech Stack",
    }

    if input.output_type != "all":
        if input.output_type not in prompts:
            raise HTTPException(status_code=400, detail=f"Unknown output_type: {input.output_type}")
        prompts = {input.output_type: prompts[input.output_type]}

    # Refine mode: revise the current output according to the user's instructions
    instructions = input.instructions.strip()[:1000]
    if instructions and input.output_type != "all":
        key0 = input.output_type
        current = input.current_output.strip()[:20000]
        refine = f"\n\nThe user wants these changes: {instructions}\n"
        if current:
            refine = f"\n\nHere is the current {labels[key0]}:\n{current}" + refine
        refine += "Apply the changes and return the complete updated output only. No explanation."
        prompts[key0] = prompts[key0] + refine
    else:
        instructions = ""

    results = {}
    validations = {}
    providers_by_tab = {}
    api_errors = []
    any_success = False
    fatal = None

    if spec_error:  # the spec call itself failed
        print(f"[ArchitectAI] {llm} / spec: {spec_error}")
        api_errors.append(spec_error[len("ERROR: "):])
        if re.search(r"HTTP (401|403|404|429)|not set", spec_error):
            fatal = spec_error  # same early-stop rule as below

    for key, prompt in prompts.items():
        if fatal:  # bad key / retired model / quota: don't hammer the API for every tab
            results[key] = fatal
            validations[key] = {"score": 0, "missing": [], "feedback": "LLM call failed"}
            continue
        output, validation = smart_generate(ask_func, prompt, labels[key], key, fix_description, domain, instructions)
        results[key] = output
        validations[key] = validation
        providers_by_tab[key] = None if output.startswith("ERROR") else ask_func.last_used
        if output.startswith("ERROR"):
            print(f"[ArchitectAI] {llm} / {key}: {output}")
            reason = output[len("ERROR: "):]
            if reason not in api_errors:
                api_errors.append(reason)
            if not any_success and re.search(r"HTTP (401|403|404|429)|not set", output):
                fatal = output
        else:
            any_success = True
        time.sleep(1)

    # Include every provider's failure reason (even when failover recovered), and say if a retry could help
    for reason in ask_func.errors:
        if reason not in api_errors:
            api_errors.append(reason)
    retryable = any(_error_kind(e) in TRANSIENT_KINDS for e in api_errors)
    actual_used = ", ".join(ask_func.used) if ask_func.used else llm

    # If everything failed → use the backup dataset wholesale
    all_failed = all(
        str(v).startswith("ERROR") or str(v).strip() == ""
        for v in results.values()
    )

    if all_failed and not input.use_backup:
        reason = next((str(v) for v in results.values() if str(v).startswith("ERROR")), "empty response")
        return {"error": f"Regeneration failed ({reason.replace('ERROR: ', '')}). Your current output was kept."}

    if all_failed:
        backup = get_backup(description)
        if backup:
            data, skipped = backup_for_dialect(normalized_backup(backup), dialect)
            bdomain = domain if domain != "generic" else detect_domain(backup.get("description", ""))
            return {
                **data,
                "source": "dataset_backup",
                "fallback_tabs": [k for k in data if k not in skipped],
                "api_errors": api_errors,
                "llm_used": llm,
                "llm_requested": llm,
                "failover": False,
                "retryable": retryable,
                "providers_by_tab": {k: None if k in skipped else "dataset" for k in data},
                "domain_detected": bdomain,
                "spec": backup.get("spec"),
                "validation": {k: {"score": 0, "missing": [], "feedback": "No backup for this database"} if k in skipped
                               else validate_output(k, data[k], bdomain) for k in OUTPUT_KEYS},
            }
        first = api_errors[0] if api_errors else "unknown error"
        return {"error": f"Generation failed ({first}) and no matching dataset record was found."}

    # Replace individual failures with backup values where available
    fallback_tabs = []
    if input.use_backup and any(str(v).startswith("ERROR") for v in results.values()):
        backup = get_backup(description)
        if backup:
            data, skipped = backup_for_dialect(normalized_backup(backup), dialect)
            for key in list(results):
                if str(results[key]).startswith("ERROR") and data.get(key) and key not in skipped:
                    results[key] = data[key]
                    validations[key] = validate_output(key, data[key], domain)
                    fallback_tabs.append(key)
                    providers_by_tab[key] = "dataset"

    return {
        **results,
        "source": "partial_backup" if fallback_tabs else "live_api",
        "fallback_tabs": fallback_tabs,
        "api_errors": api_errors,
        "llm_used": actual_used,          # provider(s) that really produced the output
        "llm_requested": llm,             # what the user selected
        "failover": bool(ask_func.used) and ask_func.used != [llm],
        "retryable": retryable,           # True -> failure was temporary (429/5xx/timeout): show a Retry button
        "providers_by_tab": {k: providers_by_tab.get(k) for k in prompts},
        "domain_detected": domain,
        "spec": spec,
        "validation": validations,
    }


# ─── Agentic mode ─────────────────────────────────────────────────────────────
class AgentInput(BaseModel):
    description: str
    llm: str = "gemini"
    max_steps: int = 22
    allow_failover: bool = True
    sql_dialect: str = DEFAULT_SQL_DIALECT


@app.post("/agent")
def run_agent(input: AgentInput):
    """LLM planner + tools loop (see agent.py). Returns the same keys as /generate plus an `agent` trace."""
    ask_func = LLMRouter(input.llm, input.allow_failover)
    agent = ArchitectAgent(
        input.description, ask_func,
        generate_spec=generate_spec, spec_block=spec_block, clean_output=clean_output,
        max_steps=max(4, min(input.max_steps, 30)),
        sql_dialect=sql_dialect_name(input.sql_dialect),
    )
    out = agent.run()
    if not any(out[k] for k in OUTPUT_KEYS):
        first = ask_func.errors[0] if ask_func.errors else "the agent produced no output"
        return {"error": f"Agent failed ({first})."}
    return {
        **out,
        "source": "agent",
        "fallback_tabs": [],
        "api_errors": ask_func.errors,
        "llm_used": ", ".join(ask_func.used) if ask_func.used else input.llm,
        "llm_requested": input.llm,
        "failover": bool(ask_func.used) and ask_func.used != [input.llm],
        "retryable": any(_error_kind(e) in TRANSIENT_KINDS for e in ask_func.errors),
    }
