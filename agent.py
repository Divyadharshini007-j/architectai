"""Agentic mode for ArchitectAI.

An LLM planner drives a tool loop: at every step it looks at the current state
(which artifacts exist, their validation scores and check results) and picks the
next tool to call. Tools generate artifacts and verify them with real checkers
(PlantUML renderer, SQLite, cross-artifact consistency), so the agent can find
and fix its own mistakes before it finishes.
"""
import json
import os
import re
import sqlite3
import zlib

import requests

from validators import detect_domain, validate_output

ARTIFACTS = ["er_diagram", "class_diagram", "sequence_diagram", "usecase_diagram", "db_schema", "tech_stack"]
DIAGRAMS = ARTIFACTS[:4]
LABELS = {
    "er_diagram": "ER Diagram",
    "class_diagram": "Class Diagram",
    "sequence_diagram": "Sequence Diagram",
    "usecase_diagram": "Use Case Diagram",
    "db_schema": "DB Schema",
    "tech_stack": "Tech Stack",
}
CLASS_DIAGRAM_DETAIL = ("Give every class its attributes with types and its methods with parameters and return types, "
                        "e.g. +bookAppointment(date: Date): Appointment.")
FORMATS = {
    "er_diagram": "Generate only the PlantUML ER diagram. Start with @startuml and end with @enduml.",
    "class_diagram": f"Generate only the PlantUML class diagram. {CLASS_DIAGRAM_DETAIL} Start with @startuml and end with @enduml.",
    "sequence_diagram": "Generate only the PlantUML sequence diagram. Start with @startuml and end with @enduml.",
    "usecase_diagram": "Generate only the PlantUML use case diagram with all actors. Start with @startuml and end with @enduml.",
    "db_schema": ("Generate only {dialect} SQL CREATE TABLE statements with primary keys and foreign keys. "
                  "Use {dialect} data types and syntax so the script runs on {dialect} as-is."),
    "tech_stack": ('Generate only a JSON object with keys: "frontend", "backend", "database", "authentication", "hosting", "other".'
                   " Use {dialect} as the database."),
}
# Diagrams are sent here for render checks; set PLANTUML_SERVER to a self-hosted server for private projects
PLANTUML_SERVER = (os.getenv("PLANTUML_SERVER") or "https://www.plantuml.com/plantuml").rstrip("/")
PUML_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"
MAX_REVISE_CHARS = 12000
MAX_REVISIONS = 2  # per artifact, so the agent moves on instead of looping on one output

TOOL_DOCS = """Tools (call exactly one per step):
- analyze_requirements {}  -> builds the shared spec (entities, actors, relationships). Do this first.
- generate {"artifact": <name>, "instructions": <optional text>}  -> creates the artifact, or revises it
  when it already exists and instructions are given (put the problems to fix in instructions).
- validate {"artifact": <name>}  -> domain-rule score 0-4 and missing items.
- render_check {"artifact": <diagram name>}  -> renders a PlantUML diagram and reports syntax errors.
- sql_check {}  -> checks db_schema against the selected database's syntax rules, creates it in SQLite (an approximation for PostgreSQL/MySQL) and checks every foreign key points to a real table/column.
- consistency_check {}  -> checks ER, class, use case and schema use the spec's entities, tables and actors.
- finish {"summary": <one paragraph for the user>}  -> stop. Only allowed when all 6 artifacts exist.
Artifact names: er_diagram, class_diagram, sequence_diagram, usecase_diagram, db_schema, tech_stack."""

DECIDE_PROMPT = """You are ArchitectAI, an autonomous software-architecture agent.
Goal: for the system below, produce all 6 artifacts, verify them with the tools, and fix every
problem the tools report. An artifact is done when it exists, its validation score is >= 3, and its
checks pass (render_check for diagrams, sql_check for db_schema, consistency_check overall).
Work order: build the spec, generate every missing artifact, run the checks, then fix what failed.
Each artifact can be revised at most {max_revisions} times; when its revisions are used up, move on.
Finish as soon as everything is done, or when you are out of steps.

System description: {description}

{tools}

Current state:
{state}

Recent steps:
{history}

Steps left: {steps_left}

Reply with only a JSON object, no other text:
{{"thought": "<short reasoning>", "action": "<tool name>", "args": {{...}}}}"""


def _plantuml_encode(text: str) -> str:
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    data = c.compress(text.encode("utf-8")) + c.flush()
    out = []
    for i in range(0, len(data), 3):
        chunk = data[i:i + 3] + b"\0\0"
        b1, b2, b3 = chunk[0], chunk[1], chunk[2]
        out.append(PUML_ALPHABET[b1 >> 2])
        out.append(PUML_ALPHABET[((b1 & 0x3) << 4) | (b2 >> 4)])
        out.append(PUML_ALPHABET[((b2 & 0xF) << 2) | (b3 >> 6)])
        out.append(PUML_ALPHABET[b3 & 0x3F])
    return "".join(out)


def _sqlite_dialect(sql: str, dialect: str = "postgresql") -> str:
    """Strip MySQL/Postgres-only syntax that SQLite cannot parse but that is not a real error."""
    s = _strip_sql_comments(sql)
    s = re.sub(r"\bAUTO_?INCREMENT\b(\s*=\s*\d+)?", "", s, flags=re.I)
    s = re.sub(r"\bENUM\s*\([^)]*\)", "TEXT", s, flags=re.I)
    s = re.sub(r"\bUNSIGNED\b", "", s, flags=re.I)
    s = re.sub(r"\bON\s+UPDATE\s+CURRENT_TIMESTAMP\b", "", s, flags=re.I)
    s = re.sub(r"\bCOMMENT\s+'[^']*'", "", s, flags=re.I)
    s = re.sub(r"\)\s*(ENGINE|DEFAULT\s+CHARSET|CHARSET)[^;]*;", ");", s, flags=re.I)
    s = re.sub(r",\s*(UNIQUE\s+)?(INDEX|KEY)\s+\w*\s*\([^)]*\)", "", s, flags=re.I)
    # PostgreSQL-only syntax
    s = re.sub(r"\bGENERATED\s+(ALWAYS|BY\s+DEFAULT)\s+AS\s+IDENTITY(\s*\([^)]*\))?", "", s, flags=re.I)
    s = re.sub(r"\b(SMALL|BIG)?SERIAL\b", "INTEGER", s, flags=re.I)
    s = re.sub(r"::\w+", "", s)
    if dialect == "postgresql":
        s = re.sub(r"\$(\w*)\$.*?\$\1\$", "''", s, flags=re.S)  # dollar-quoted string
    if dialect == "mysql":
        s = s.replace("\\'", "''")                            # MySQL \' escape
    s = re.sub(r"\bDEFAULT\s+(\w+\(\))", r"DEFAULT (\1)", s, flags=re.I)
    return s


# Syntax that the selected database does not accept. SQLite can only approximate
# PostgreSQL/MySQL, so for those dialects these static rules are the dialect check.
def _col_type(type_pattern: str) -> str:
    """Matches type_pattern only where a column type is written: `name TYPE` after `(`, `,` or a line start."""
    return r"(?im)(?:^|[(,])\s*[`\"]?\w+[`\"]?\s+(?:" + type_pattern + r")(?![\w])"


# Errors every database rejects (SQLite parse errors alone can't tell these apart for PostgreSQL/MySQL).
GENERIC_SQL_RULES = [
    (r",\s*\)", "trailing comma before )"),
    (r",\s*,", "double comma"),
]

DIALECT_RULES = {
    "postgresql": [
        (_col_type(r"DATETIME"), "DATETIME is not a PostgreSQL type (use TIMESTAMP)"),
        (r"\bAUTO_?INCREMENT\b", "AUTO_INCREMENT/AUTOINCREMENT is not PostgreSQL (use GENERATED ... AS IDENTITY or SERIAL)"),
        (r"`", "backtick identifiers are MySQL syntax"),
        (r"\bENGINE\s*=", "ENGINE= is MySQL syntax"),
        (r"\bUNSIGNED\b", "UNSIGNED is not PostgreSQL"),
        (_col_type(r"(TINY|MEDIUM)INT"), "TINYINT/MEDIUMINT are not PostgreSQL types"),
        (_col_type(r"(SMALL|BIG)?INT(EGER)?\s*\(\d+\)"), "INT(n) display widths are not PostgreSQL"),
        (_col_type(r"ENUM\s*\("), "inline ENUM(...) column types are MySQL (use CREATE TYPE ... AS ENUM or a CHECK)"),
    ],
    "mysql": [
        (r"\bGENERATED\s+(ALWAYS|BY\s+DEFAULT)\s+AS\s+IDENTITY", "GENERATED ... AS IDENTITY is not MySQL (use AUTO_INCREMENT)"),
        (r"::\w+", ":: casts are PostgreSQL syntax"),
        (_col_type(r"(BYTEA|JSONB|TIMESTAMPTZ|BIGSERIAL|SMALLSERIAL)"), "BYTEA/JSONB/TIMESTAMPTZ/BIGSERIAL are PostgreSQL types"),
        (_col_type(r"UUID"), "MySQL has no UUID column type (use CHAR(36) or BINARY(16))"),
        (r"\bgen_random_uuid\s*\(", "gen_random_uuid() is PostgreSQL"),
        (r"\bAUTOINCREMENT\b", "AUTOINCREMENT is SQLite (use AUTO_INCREMENT)"),
        (r"\bCREATE\s+TYPE\b", "CREATE TYPE is PostgreSQL (use an inline ENUM(...) column)"),
        (r"(?<![\w$])\$\w*\$", "$$-quoted strings are PostgreSQL syntax"),
    ],
    "sqlite": [
        (r"\bAUTO_INCREMENT\b", "AUTO_INCREMENT is MySQL (SQLite uses INTEGER PRIMARY KEY AUTOINCREMENT)"),
        (r"\bGENERATED\s+(ALWAYS|BY\s+DEFAULT)\s+AS\s+IDENTITY", "GENERATED ... AS IDENTITY is not SQLite"),
        (_col_type(r"(SMALL|BIG)?SERIAL"), "SERIAL is PostgreSQL (SQLite uses INTEGER PRIMARY KEY)"),
        (_col_type(r"ENUM\s*\("), "ENUM(...) is not SQLite (use TEXT with a CHECK)"),
        (r"::\w+", ":: casts are PostgreSQL syntax"),
        (r"\bCREATE\s+TYPE\b", "CREATE TYPE is PostgreSQL"),
        (r"(?<![\w$])\$\w*\$", "$$-quoted strings are PostgreSQL syntax"),
    ],
}


def _strip_sql_comments(sql: str) -> str:
    """Also drops markdown code fences, whose backticks would look like MySQL identifiers."""
    sql = re.sub(r"```\w*", "", sql)
    return re.sub(r"--[^\n]*", "", re.sub(r"(?s)/\*.*?\*/", "", sql))


# Single-quoted strings: '' escapes everywhere; backslash escapes only in MySQL and PostgreSQL E'...'.
_SINGLE_QUOTED = {
    "mysql": r"'(?:[^'\\]|''|\\.)*'",
    "postgresql": r"[Ee]'(?:[^'\\]|''|\\.)*'|'(?:[^']|'')*'",
    "sqlite": r"'(?:[^']|'')*'",
}


def _sql_token_re(dialect: str):
    parts = [
        r"--[^\n]*",                         # line comment
        r"/\*.*?(?:\*/|$)",                   # block comment
        _SINGLE_QUOTED.get(dialect, _SINGLE_QUOTED["sqlite"]),
    ]
    if dialect == "postgresql":
        parts.append(r"\$(\w*)\$.*?\$\1\$")  # dollar-quoted string
    parts += [r"\"(?:[^\"]|\"\")*\"",         # "quoted identifier" (a string in MySQL's default mode)
              r"`(?:[^`]|``)*`"]              # `MySQL identifier`
    return re.compile("|".join(parts), re.S)


_SQL_TOKEN = {d: _sql_token_re(d) for d in ("postgresql", "mysql", "sqlite")}


def _mask_sql_token(m) -> str:
    tok = m.group(0)
    if tok.startswith(("--", "/*")):
        return " "
    if tok[0] in "\"`":
        return tok[0] + "q" + tok[0]  # keep it a one-word identifier so column-type rules still apply
    return "''"


def _sql_code(sql: str, dialect: str = "postgresql") -> str:
    """SQL punctuation and keywords only: comments removed, string contents and quoted names masked,
    so text like 'DATETIME' or "Welcome :)" can't trigger the syntax rules."""
    token = _SQL_TOKEN.get(dialect, _SQL_TOKEN["postgresql"])
    return token.sub(_mask_sql_token, re.sub(r"```\w*", "", sql))


def sql_dialect_problems(sql: str, dialect: str) -> list:
    dialect = dialect.lower()
    body = _sql_code(sql, dialect)
    problems = [msg for pattern, msg in GENERIC_SQL_RULES + DIALECT_RULES.get(dialect.lower(), [])
                if re.search(pattern, body, re.I)]
    if body.count("(") != body.count(")"):
        problems.append("unbalanced parentheses")
    return problems


def detect_sql_dialect(sql: str):
    """Best guess of which database a schema was written for; None if it looks portable."""
    body = _sql_code(sql)
    if re.search(r"\bAUTO_INCREMENT\b|`|\bENGINE\s*=|\bUNSIGNED\b", body, re.I) or re.search(_col_type("TINYINT"), body):
        return "mysql"
    if (re.search(r"AS\s+IDENTITY|::\w+|gen_random_uuid|\bCREATE\s+TYPE\b", body, re.I)
            or re.search(_col_type(r"(BIG|SMALL)?SERIAL|BYTEA|JSONB|TIMESTAMPTZ"), body)):
        return "postgresql"
    if re.search(r"\bAUTOINCREMENT\b", body, re.I):
        return "sqlite"
    return None


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


class ArchitectAgent:
    def __init__(self, description, ask, *, generate_spec, spec_block, clean_output, max_steps=22,
                 sql_dialect="PostgreSQL"):
        self.description = description
        self.ask = ask
        self._generate_spec = generate_spec
        self._spec_block = spec_block
        self._clean = clean_output
        self.max_steps = max_steps
        self.sql_dialect = sql_dialect
        self.domain = detect_domain(description)
        self.spec = None
        self.outputs = {}
        self.validation = {}
        self.checks = {}        # artifact -> {"ok": bool|None, "detail": str}
        self.consistency = None  # {artifact: [missing names]}
        self.trace = []
        self.summary = ""
        self.finished = False
        self.llm_errors = 0
        self.revisions = {}

    # ─── Tools ────────────────────────────────────────────────────────────────
    def tool_analyze_requirements(self, args):
        spec, err = self._generate_spec(self.ask, self.description)
        if err:
            return f"LLM error: {err}"
        if not spec:
            return "Could not build a valid spec; continue without it."
        self.spec = spec
        ents = ", ".join(e["name"] for e in spec.get("entities", []))
        actors = ", ".join(a.get("name", "") for a in spec.get("actors", []) if isinstance(a, dict))
        return f"Spec ready. Entities: {ents}. Actors: {actors or 'none'}."

    def tool_generate(self, args):
        art = args.get("artifact")
        if art not in ARTIFACTS:
            return f"Unknown artifact {art!r}."
        instructions = str(args.get("instructions") or "").strip()[:1500]
        current = self.outputs.get(art)
        if current and self.revisions.get(art, 0) >= MAX_REVISIONS:
            return f"Revision limit reached for {art}; keep the current version and move on."
        prompt = (f"You are a software architect. Based on this business description: {self.description}"
                  f"{self._spec_block(self.spec)}\nGenerate only the requested output. No explanation, no extra text."
                  f"\n\n{FORMATS[art].replace('{dialect}', self.sql_dialect)}")
        if current and instructions:
            prompt += (f"\n\nHere is the current {LABELS[art]}:\n{current[:MAX_REVISE_CHARS]}"
                       f"\n\nFix these problems: {instructions}\n"
                       "Return the complete corrected output only. No explanation.")
        elif instructions:
            prompt += f"\n\nAlso make sure of the following: {instructions}"
        raw = self.ask(prompt)
        out = self._clean(art, raw)
        if out.startswith("ERROR"):
            self.llm_errors += 1
            return f"LLM error: {out[len('ERROR: '):]}"
        val = validate_output(art, out, self.domain)
        if current:
            self.revisions[art] = self.revisions.get(art, 0) + 1
            old = validate_output(art, current, self.domain)
            current_failed_check = self.checks.get(art, {}).get("ok") is False
            if val["score"] < old["score"] and not current_failed_check:
                return (f"Revision scored {val['score']}/4 ({val['feedback']}), worse than the current "
                        f"{old['score']}/4, so the current {LABELS[art]} was kept.")
        self.outputs[art] = out
        self.checks.pop(art, None)
        self.consistency = None
        self.validation[art] = val
        return f"{LABELS[art]} {'revised' if current else 'created'}. Validation {val['score']}/4: {val['feedback']}"

    def tool_validate(self, args):
        art = args.get("artifact")
        if art not in self.outputs:
            return f"{art} does not exist yet."
        val = validate_output(art, self.outputs[art], self.domain)
        self.validation[art] = val
        return f"Score {val['score']}/4: {val['feedback']}"

    def tool_render_check(self, args):
        art = args.get("artifact")
        if art not in DIAGRAMS:
            return f"render_check only works on diagrams, not {art!r}."
        if art not in self.outputs:
            return f"{art} does not exist yet."
        try:
            r = requests.get(f"{PLANTUML_SERVER}/txt/{_plantuml_encode(self.outputs[art])}", timeout=20)
        except requests.RequestException as e:
            self.checks[art] = {"ok": None, "detail": "renderer unreachable"}
            return f"Renderer unreachable ({type(e).__name__}); skipping this check."
        err = r.headers.get("X-PlantUML-Diagram-Error")
        if r.status_code == 200 and not err:
            self.checks[art] = {"ok": True, "detail": "renders"}
            return "Diagram renders without errors."
        line = r.headers.get("X-PlantUML-Diagram-Error-Line", "?")
        detail = f"PlantUML error on line {line}: {err or 'HTTP ' + str(r.status_code)}"
        lines = self.outputs[art].splitlines()
        if line.isdigit() and 0 < int(line) <= len(lines):
            detail += f" -> {lines[int(line) - 1].strip()[:120]}"
        self.checks[art] = {"ok": False, "detail": detail}
        return detail

    def tool_sql_check(self, args):
        if "db_schema" not in self.outputs:
            return "db_schema does not exist yet."
        dialect = self.sql_dialect.lower()
        native = dialect == "sqlite"  # only SQLite can really be executed here
        raw = self.outputs["db_schema"]
        sql = _strip_sql_comments(raw) if native else _sqlite_dialect(raw, dialect)
        con = sqlite3.connect(":memory:")
        problems = sql_dialect_problems(raw, dialect)
        unparsed = {}  # non-SQLite dialects: SQLite parse failures are only notes, not errors
        try:
            for stmt in (s.strip() for s in sql.split(";")):
                if not re.match(r"create\s+table", stmt, re.I):
                    continue
                try:
                    con.execute(stmt)
                except sqlite3.Error as e:
                    name = re.search(r"create\s+table\s+(?:if\s+not\s+exists\s+)?[`\"]?(\w+)", stmt, re.I)
                    tname = name.group(1) if name else "table"
                    if native:
                        problems.append(f"{tname}: {e}")
                    else:
                        unparsed[tname.lower()] = str(e)
            tables = {r[0].lower() for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND lower(name) NOT GLOB 'sqlite_*'")}
            if not tables and not unparsed:
                problems.append("no CREATE TABLE statement could be parsed")
            for t in tables:
                for fk in con.execute(f'PRAGMA foreign_key_list("{t}")'):
                    ref_table, from_col, to_col = fk[2], fk[3], fk[4]
                    if ref_table.lower() in unparsed:
                        continue
                    if ref_table.lower() not in tables:
                        problems.append(f"{t}.{from_col} references missing table {ref_table}")
                        continue
                    cols = {r[1].lower() for r in con.execute(f'PRAGMA table_info("{ref_table}")')}
                    if to_col and to_col.lower() not in cols:
                        problems.append(f"{t}.{from_col} references missing column {ref_table}.{to_col}")
        finally:
            con.close()
        note = ""
        if unparsed:
            note = (f" SQLite could not parse {', '.join(sorted(unparsed))}; on its own that is not a confirmed "
                    f"{self.sql_dialect} error, so don't revise for it.")
        if problems:
            detail = "; ".join(problems[:8])
            self.checks["db_schema"] = {"ok": False, "detail": detail}
            return f"SQL problems for {self.sql_dialect}: {detail}.{note}"
        how = "executed in SQLite" if native else f"{self.sql_dialect} syntax rules + SQLite approximation"
        if unparsed:
            # Incomplete is neither a pass nor a failure: reported as an open issue, never as a fix request.
            detail = (f"{len(tables)} of {len(tables) + len(unparsed)} tables verified ({how}); "
                      f"not verified: {', '.join(sorted(unparsed))}")
            self.checks["db_schema"] = {"ok": None, "incomplete": True, "detail": detail}
            return f"Schema check INCOMPLETE (not a pass): {detail}.{note}"
        detail = f"{len(tables)} tables, all foreign keys valid ({how})"
        self.checks["db_schema"] = {"ok": True, "detail": detail}
        return f"Schema OK: {detail}."

    def tool_consistency_check(self, args):
        if not self.spec:
            return "No spec available; run analyze_requirements first."
        entities = [e.get("name", "") for e in self.spec.get("entities", []) if isinstance(e, dict)]
        tables = [e.get("table_name") or e.get("name", "") for e in self.spec.get("entities", []) if isinstance(e, dict)]
        actors = [a.get("name", "") for a in self.spec.get("actors", []) if isinstance(a, dict)]
        expect = {"er_diagram": entities, "class_diagram": entities, "db_schema": tables, "usecase_diagram": actors}
        result = {}
        for art, names in expect.items():
            if art not in self.outputs:
                continue
            text = _norm(self.outputs[art])
            result[art] = [n for n in names if n and _norm(n) not in text]
        self.consistency = result
        bad = {k: v for k, v in result.items() if v}
        if not result:
            return "Nothing to compare yet."
        if not bad:
            return "Consistent: all spec entities, tables and actors appear where expected."
        return "Inconsistent: " + "; ".join(f"{k} is missing {', '.join(v)}" for k, v in bad.items())

    def tool_finish(self, args):
        missing = [a for a in ARTIFACTS if a not in self.outputs]
        if missing:
            return f"Cannot finish: missing {', '.join(missing)}."
        self.finished = True
        self.summary = str(args.get("summary") or "").strip()[:1500]
        return "Finished."

    TOOLS = {
        "analyze_requirements": tool_analyze_requirements,
        "generate": tool_generate,
        "validate": tool_validate,
        "render_check": tool_render_check,
        "sql_check": tool_sql_check,
        "consistency_check": tool_consistency_check,
        "finish": tool_finish,
    }

    # ─── Planning ─────────────────────────────────────────────────────────────
    def _problems(self):
        """Open issues per artifact, as the planner and the fallback policy see them."""
        issues = {}
        for art in ARTIFACTS:
            if art not in self.outputs:
                issues[art] = ["not generated"]
                continue
            p = []
            val = self.validation.get(art)
            if val and val["score"] < 3:
                p.append(f"validation {val['score']}/4: {val['feedback']}")
            check = self.checks.get(art)
            if check and check["ok"] is False:
                p.append(check["detail"])
            if self.consistency and self.consistency.get(art):
                p.append("missing spec names: " + ", ".join(self.consistency[art]))
            if p:
                issues[art] = p
        return issues

    def _state_text(self):
        lines = [f"spec: {'ready' if self.spec else 'not built'}; domain: {self.domain}"]
        for art in ARTIFACTS:
            if art not in self.outputs:
                lines.append(f"- {art}: not generated")
                continue
            val = self.validation.get(art, {})
            check = self.checks.get(art)
            needs_check = art in DIAGRAMS or art == "db_schema"
            check_txt = ("not checked" if not check else
                         f"INCOMPLETE, not an error ({check['detail']})" if check.get("incomplete") else
                         "passed" if check["ok"] else "skipped" if check["ok"] is None else f"FAILED ({check['detail']})")
            left = MAX_REVISIONS - self.revisions.get(art, 0)
            line = f"- {art}: score {val.get('score', '?')}/4; revisions left {left}"
            if val.get("score", 4) < 3:
                line += f" ({val.get('feedback')})"
            if needs_check:
                line += f"; check {check_txt}"
            lines.append(line)
        lines.append("consistency: " + ("not checked" if self.consistency is None else
                     json.dumps({k: v for k, v in self.consistency.items() if v}) or "ok"))
        return "\n".join(lines)

    def _fallback_action(self):
        """Deterministic policy used when the planner's reply is unusable."""
        if not self.spec and not any(t["action"] == "analyze_requirements" for t in self.trace):
            return "analyze_requirements", {}
        for art in ARTIFACTS:
            if art not in self.outputs:
                return "generate", {"artifact": art}
        for art in DIAGRAMS:
            if art not in self.checks:
                return "render_check", {"artifact": art}
        if "db_schema" not in self.checks:
            return "sql_check", {}
        if self.spec and self.consistency is None:
            return "consistency_check", {}
        for art, probs in self._problems().items():
            if self.revisions.get(art, 0) < MAX_REVISIONS:
                return "generate", {"artifact": art, "instructions": "; ".join(probs)}
        return "finish", {"summary": ""}

    def _decide(self, steps_left):
        history = "\n".join(
            f"{i + 1}. {t['action']} {json.dumps(t['args'])} -> {t['observation'][:300]}"
            for i, t in enumerate(self.trace[-8:], start=max(0, len(self.trace) - 8))
        ) or "(none yet)"
        prompt = DECIDE_PROMPT.format(description=self.description, tools=TOOL_DOCS,
                                      state=self._state_text(), history=history, steps_left=steps_left,
                                      max_revisions=MAX_REVISIONS)
        raw = self.ask(prompt)
        if not isinstance(raw, str) or raw.startswith("ERROR"):
            self.llm_errors += 1
            return None
        start = raw.find("{")
        if start < 0:
            return None
        try:
            data, _ = json.JSONDecoder().raw_decode(raw[start:])
        except json.JSONDecodeError:
            return None
        action = data.get("action")
        args = data.get("args") or {}
        if action not in self.TOOLS or not isinstance(args, dict):
            return None
        return str(data.get("thought", ""))[:400], action, args

    def run(self):
        for step in range(self.max_steps):
            steps_left = self.max_steps - step
            if steps_left == 1 and not self.finished:
                action, args = "finish", {"summary": ""}
                thought, planner = "Out of steps.", "fallback"
            else:
                decision = self._decide(steps_left)
                if decision:
                    thought, action, args = decision
                    planner = "llm"
                else:
                    action, args = self._fallback_action()
                    thought, planner = "Planner reply unusable; using fallback policy.", "fallback"
            observation = self.TOOLS[action](self, args)
            self.trace.append({"step": step + 1, "planner": planner, "thought": thought,
                               "action": action, "args": args, "observation": observation})
            if self.finished:
                break
            if self.llm_errors >= 4 and not self.outputs:
                break
        return self.result()

    def _auto_summary(self, open_issues):
        made = [LABELS[a] for a in ARTIFACTS if a in self.outputs]
        missing = [LABELS[a] for a in ARTIFACTS if a not in self.outputs]
        checks = sum(1 for c in self.checks.values() if c["ok"])
        text = f"Generated {len(made)}/6 artifacts in {len(self.trace)} steps; {checks} automated check(s) passed."
        if missing:
            text += f" Not generated: {', '.join(missing)}."
        if open_issues:
            text += f" Open issues remain in: {', '.join(LABELS[a] for a in open_issues)}."
        return text

    def result(self):
        for art in self.outputs:
            self.validation[art] = validate_output(art, self.outputs[art], self.domain)
        open_issues = {k: v for k, v in self._problems().items() if v != ["not generated"]}
        for art, check in self.checks.items():
            if check.get("incomplete"):
                open_issues.setdefault(art, []).append("check incomplete: " + check["detail"])
        if not self.summary:
            self.summary = self._auto_summary(open_issues)
        return {
            **{art: self.outputs.get(art, "") for art in ARTIFACTS},
            "validation": {art: self.validation[art] for art in self.outputs},
            "domain_detected": self.domain,
            "spec": self.spec,
            "agent": {
                "finished": self.finished,
                "steps": len(self.trace),
                "max_steps": self.max_steps,
                "summary": self.summary,
                "checks": self.checks,
                "consistency": self.consistency,
                "open_issues": open_issues,
                "trace": self.trace,
            },
        }
