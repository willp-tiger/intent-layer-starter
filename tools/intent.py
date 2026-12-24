#!/usr/bin/env python3
"""intent: lint, trace and guard specs for the Intent Layer.

Standard library only, so it runs in any repo and any CI image with Python 3.9+.

Commands
  new ID "Title"         scaffold specs/<ID>-<slug>/spec.md from the template
  outcome ID "Title"     scaffold outcomes/<ID>-<slug>.md
  lint                   check specs, outcomes, decision ledgers and the failure log
  trace                  print the requirement -> oracle matrix (markdown or json)
  approve ID --role R    a human records approval for 1 role; the lock is written
                         once every role the spec's risk tier needs has approved
  guard                  fail if approved requirements, oracles or risk changed
  decisions              list open decisions, oldest first
  failures               summarize the failure log: causes, fixes, recurrences
  status                 report by outcome and spec: requirements, coverage, decisions
  check                  lint + guard + orphan-tag scan (what CI runs)
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

STATUSES = ("draft", "approved", "shipped", "retired")
RISKS = ("low", "standard", "high")
RISK_ALIASES = {"medium": "standard"}
DECISION_STATUSES = ("open", "ratified", "rejected", "expired")
FAILURE_SOURCES = ("test", "lint", "review", "decision", "holdout", "incident")
FAILURE_FIELDS = ("id", "date", "spec", "source", "cause", "fix", "recurrence_of")
DECISIONS_NAME = "decisions.md"
PENDING_NAME = "approvals.json"
CONFIG_NAME = "intent.json"
FAILURE_LOG = Path("failures") / "log.csv"
OUTCOME_META = ("id", "title", "owner", "measure", "target", "status")
DEFAULT_CONFIG = {
    # Who must approve a spec at each risk tier. "any" means 1 person in any role.
    "tiers": {"low": ["any"], "standard": ["requirements", "tests"],
              "high": ["requirements", "tests", "security"]},
    # Each role at a tier must be a different person.
    "distinct_approvers": True,
    # Open low-risk decisions older than this are reported as ready to expire.
    "decision_expiry_days": 14,
    # Failure-log rows with no fix after this many days are reported.
    "unfixed_failure_days": 7,
}
# "proof" is a contract or specification file verified by a prover (e.g. Rattle).
# Like a test oracle it is hashed and locked, and it must carry the REQ tag.
KINDS = ("example", "property", "e2e", "manual", "proof")
# Text copied straight from the spec or outcome template and never filled in.
PLACEHOLDERS = (
    "<trigger>", "<response>", "<precondition>",
    "Delete this sentence.", "Why this exists",
)
REQUIRED_SECTIONS = ("Intent", "Non-goals", "Requirements", "Verification")
REQUIRED_META = ("id", "title", "status", "owner", "risk")
LOCK_NAME = "oracles.lock"
MAX_LINES = 200

REQ_ID = r"[A-Z][A-Z0-9]*-\d+\.\d+"
REQ_LINE = re.compile(rf"^- ({REQ_ID}):\s*(.*)$")
SPEC_ID = re.compile(r"^[A-Z][A-Z0-9]*-\d+$")
REQ_ID_RE = re.compile(REQ_ID)
EARS_START = re.compile(r"^(WHEN|WHILE|IF|WHERE|THE)\b")
FENCE = re.compile(r"^```\s*([A-Za-z0-9_+-]*)")
VAGUE = (
    "should", "fast", "quickly", "user-friendly", "appropriate", "as needed",
    "robust", "etc", "reasonable", "efficiently", "seamless", "intuitive",
)
IMPL_LANGS = {
    "python", "py", "ts", "typescript", "js", "javascript", "tsx", "jsx",
    "java", "go", "rust", "kotlin", "csharp", "cs", "sql",
}
SOURCE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__",
    "specs", ".pytest_cache", ".mypy_cache", "examples", "prototypes",
}


@dataclass
class Finding:
    level: str  # "error" | "warning"
    where: str
    message: str

    def __str__(self) -> str:
        return f"{self.level.upper():7} {self.where}: {self.message}"


@dataclass
class Spec:
    path: Path
    meta: dict = field(default_factory=dict)
    sections: dict = field(default_factory=dict)
    requirements: dict = field(default_factory=dict)  # id -> text
    oracles: list = field(default_factory=list)  # (req_id, path, kind)
    fence_langs: list = field(default_factory=list)
    line_count: int = 0
    parse_errors: list = field(default_factory=list)

    @property
    def id(self) -> str:
        return self.meta.get("id", self.path.parent.name)

    @property
    def status(self) -> str:
        return self.meta.get("status", "")

    @property
    def dir(self) -> Path:
        return self.path.parent

    @property
    def risk(self) -> str:
        raw = self.meta.get("risk", "")
        return RISK_ALIASES.get(raw, raw)


def load_config(root: Path) -> dict:
    config = json.loads(json.dumps(DEFAULT_CONFIG))
    path = root / CONFIG_NAME
    if path.is_file():
        try:
            user = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            sys.exit(f"intent: {CONFIG_NAME} is not valid JSON ({exc})")
        tiers = user.pop("tiers", {})
        config.update(user)
        config["tiers"].update(tiers)
    return config


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def today() -> datetime.date:
    fixed = os.environ.get("INTENT_TODAY")  # lets tests pin the date
    return datetime.date.fromisoformat(fixed) if fixed else datetime.date.today()


# ---------------------------------------------------------------- parsing

def _clean_value(raw: str) -> str:
    value = raw.strip()
    if value[:1] in "\"'":
        quote = value[0]
        end = value.find(quote, 1)
        return value[1:end] if end > 0 else value[1:]
    value = re.split(r"\s+#", value, maxsplit=1)[0]
    return value.strip()


def parse_spec(path: Path) -> Spec:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    lines = text.split("\n")
    spec = Spec(path=path, line_count=len(lines))

    body_start = 0
    if lines and lines[0].strip() == "---":
        try:
            end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
        except StopIteration:
            spec.parse_errors.append("front matter is not closed with '---'")
            end = 0
        for line in lines[1:end]:
            if ":" in line and not line.lstrip().startswith("#"):
                key, _, raw = line.partition(":")
                spec.meta[key.strip()] = _clean_value(raw)
        body_start = end + 1
    else:
        spec.parse_errors.append("missing front matter (file must start with '---')")

    current = None
    in_fence = False
    for line in lines[body_start:]:
        fence = FENCE.match(line)
        if fence:
            if not in_fence:
                spec.fence_langs.append(fence.group(1).lower())
            in_fence = not in_fence
        if not in_fence and line.startswith("## "):
            current = line[3:].strip()
            spec.sections[current] = []
            continue
        if current is not None:
            spec.sections[current].append(line)
    spec.sections = {k: "\n".join(v).strip() for k, v in spec.sections.items()}

    last = None
    for line in spec.sections.get("Requirements", "").split("\n"):
        match = REQ_LINE.match(line)
        if match:
            last = match.group(1)
            if last in spec.requirements:
                spec.parse_errors.append(f"requirement {last} is defined twice")
            spec.requirements[last] = match.group(2).strip()
        elif last and line.startswith((" ", "\t")) and line.strip():
            spec.requirements[last] += " " + line.strip()
        elif line.strip():
            last = None

    for line in spec.sections.get("Verification", "").split("\n"):
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or not REQ_ID_RE.fullmatch(cells[0]):
            continue  # header, separator or malformed row
        spec.oracles.append((cells[0], cells[1], cells[2].lower()))
    return spec


def find_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "specs").is_dir():
            return candidate
    sys.exit("intent: no 'specs/' directory found here or in any parent directory")


def load_specs(root: Path) -> list:
    paths = sorted(
        p for p in (root / "specs").glob("*/spec.md") if not p.parent.name.startswith("_")
    )
    return [parse_spec(p) for p in paths]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_text(path.read_text(encoding="utf-8", errors="replace"))


def requirements_digest(spec: Spec) -> str:
    """Hash of the parts of a spec that an approval covers."""
    parts = [spec.sections.get("Requirements", ""), spec.sections.get("Contracts", "")]
    return sha256_text("\n\n".join(parts))


def tags_in(path: Path) -> set:
    found = set()
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return found
    for line in text.split("\n"):
        if "REQ:" in line:
            found.update(REQ_ID_RE.findall(line.split("REQ:", 1)[1]))
    return found


# ---------------------------------------------------------------- lint

def placeholder_hits(text: str) -> list:
    """Template placeholders left unfilled in a spec or outcome."""
    return [p for p in PLACEHOLDERS if p in text]


def lint_spec(spec: Spec, root: Path, as_status: str | None = None) -> list:
    out = []
    where = str(spec.path.relative_to(root))
    status = as_status or spec.status

    def err(msg):
        out.append(Finding("error", where, msg))

    def warn(msg):
        out.append(Finding("warning", where, msg))

    for msg in spec.parse_errors:
        err(msg)
    for key in REQUIRED_META:
        if not spec.meta.get(key):
            err(f"front matter is missing '{key}'")
    if spec.meta.get("id") and not SPEC_ID.match(spec.meta["id"]):
        err(f"id '{spec.meta['id']}' must look like PAY-012 (PREFIX-number)")
    if spec.status and spec.status not in STATUSES:
        err(f"status '{spec.status}' must be one of {', '.join(STATUSES)}")
    if spec.meta.get("risk") and spec.risk not in RISKS:
        err(f"risk '{spec.meta['risk']}' must be one of {', '.join(RISKS)}")
    outcome = spec.meta.get("outcome")
    if outcome and not outcome_path(root, outcome):
        err(f"outcome '{outcome}' has no file in outcomes/; run: intent outcome {outcome} \"<title>\"")
    if status == "retired":
        return out

    placeholder = err if status in ("approved", "shipped") else warn
    for marker in placeholder_hits(spec.path.read_text(encoding="utf-8", errors="replace")):
        placeholder(f"still has the template placeholder '{marker}'; replace it with real content")

    for name in REQUIRED_SECTIONS:
        if name not in spec.sections:
            err(f"missing section '## {name}'")
        elif not spec.sections[name] and name != "Verification":
            (err if status in ("approved", "shipped") else warn)(f"section '## {name}' is empty")

    if not spec.requirements and "Requirements" in spec.sections:
        err("no requirements found; write them as '- PAY-012.1: WHEN ..., THE SYSTEM SHALL ...'")
    for req_id, text in spec.requirements.items():
        if spec.meta.get("id") and not req_id.startswith(spec.meta["id"] + "."):
            err(f"{req_id} does not belong to spec {spec.meta['id']}")
        if not re.search(r"\bSHALL\b", text):
            err(f"{req_id} has no SHALL; state one checkable behavior")
        elif not EARS_START.match(text):
            warn(f"{req_id} should start with WHEN, WHILE, IF, WHERE or THE (EARS form)")
        if len(re.findall(r"\bSHALL\b", text)) > 2:
            warn(f"{req_id} has several SHALLs; split it so each can be tested alone")
        lowered = text.lower()
        vague = [w for w in VAGUE if re.search(rf"\b{re.escape(w)}\b", lowered)]
        if vague:
            warn(f"{req_id} uses vague wording ({', '.join(vague)}); say what can be measured")

    leaked = sorted({lang for lang in spec.fence_langs if lang in IMPL_LANGS})
    if leaked:
        warn(f"contains implementation code blocks ({', '.join(leaked)}); "
             "keep the spec to contracts and examples")
    if spec.line_count > MAX_LINES:
        warn(f"is {spec.line_count} lines; split it or cut detail (limit {MAX_LINES})")

    final = status in ("approved", "shipped")
    covered = set()
    for req_id, rel, kind in spec.oracles:
        if req_id not in spec.requirements:
            err(f"Verification lists {req_id}, which is not a requirement in this spec")
            continue
        if kind not in KINDS:
            err(f"{req_id}: oracle kind '{kind}' must be one of {', '.join(KINDS)}")
        target = root / rel
        if not target.is_file():
            (err if final else warn)(f"{req_id}: oracle file '{rel}' does not exist")
            continue
        if kind != "manual" and req_id not in tags_in(target):
            (err if final else warn)(
                f"{req_id}: '{rel}' has no 'REQ: {req_id}' tag, so nothing ties it to the requirement")
            continue
        covered.add(req_id)
    for req_id in spec.requirements:
        if req_id not in covered:
            (err if final else warn)(f"{req_id} has no working oracle in the Verification table")

    if spec.risk == "high":
        level = err if final else warn
        if not spec.sections.get("Non-functional"):
            level("risk is high: add a '## Non-functional' section (security, limits, observability)")
        if not any(kind == "property" for _, _, kind in spec.oracles):
            level("risk is high: at least one oracle must be a property test")
    return out


def lint_all(specs: list, root: Path) -> list:
    out = []
    seen = {}
    for spec in specs:
        out.extend(lint_spec(spec, root))
        if spec.meta.get("id"):
            if spec.id in seen:
                out.append(Finding("error", str(spec.path.relative_to(root)),
                                   f"id {spec.id} is also used by {seen[spec.id]}"))
            seen[spec.id] = spec.path.relative_to(root)
    config = load_config(root)
    for spec in specs:
        out.extend(lint_decisions(spec, root, config))
    out.extend(lint_outcomes(root))
    out.extend(lint_failures(root, config))
    return out


# ---------------------------------------------------------------- outcomes

def outcome_files(root: Path) -> list:
    folder = root / "outcomes"
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob("*.md") if not p.name.startswith(("_", "README")))


def outcome_meta(path: Path) -> dict:
    meta = {}
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            if ":" in line and not line.lstrip().startswith("#"):
                key, _, raw = line.partition(":")
                meta[key.strip()] = _clean_value(raw)
    return meta


def outcome_path(root: Path, outcome_id: str):
    for path in outcome_files(root):
        if outcome_meta(path).get("id") == outcome_id:
            return path
    return None


def lint_outcomes(root: Path) -> list:
    out = []
    for path in outcome_files(root):
        meta = outcome_meta(path)
        where = str(path.relative_to(root))
        for key in OUTCOME_META:
            if not meta.get(key):
                out.append(Finding("error", where, f"front matter is missing '{key}'"))
        if meta.get("id") and not SPEC_ID.match(meta["id"]):
            out.append(Finding("error", where, f"id '{meta['id']}' must look like OUT-1"))
        for marker in placeholder_hits(path.read_text(encoding="utf-8", errors="replace")):
            out.append(Finding("error", where,
                               f"still has the template placeholder '{marker}'; replace it with real content"))
    return out


# ---------------------------------------------------------------- decision ledger

@dataclass
class Decision:
    id: str
    question: str
    choice: str
    risk: str
    owner: str
    status: str
    opened: str
    resolution: str


def parse_decisions(path: Path) -> list:
    rows = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 8 or not re.fullmatch(r"D\d+", cells[0]):
            continue  # header, separator or example row
        rows.append(Decision(*cells[:8]))
    return rows


def lint_decisions(spec: Spec, root: Path, config: dict) -> list:
    out = []
    path = spec.dir / DECISIONS_NAME
    where = str(path.relative_to(root))
    final = spec.status in ("approved", "shipped")
    if not path.is_file():
        if final:
            out.append(Finding("error", str(spec.path.relative_to(root)),
                               f"approved specs need a {DECISIONS_NAME} (an empty table is fine): "
                               "the agent lists every choice no requirement covered"))
        return out
    seen = set()
    for d in parse_decisions(path):
        def err(msg, d=d):
            out.append(Finding("error", where, f"{d.id}: {msg}"))

        def warn(msg, d=d):
            out.append(Finding("warning", where, f"{d.id}: {msg}"))
        if d.id in seen:
            err("is listed twice")
        seen.add(d.id)
        risk = RISK_ALIASES.get(d.risk, d.risk)
        if risk not in RISKS:
            err(f"risk '{d.risk}' must be one of {', '.join(RISKS)}")
        if d.status not in DECISION_STATUSES:
            err(f"status '{d.status}' must be one of {', '.join(DECISION_STATUSES)}")
            continue
        if not d.owner:
            err("has no owner; name the person who decides")
        try:
            opened = datetime.date.fromisoformat(d.opened)
        except ValueError:
            err(f"opened date '{d.opened}' must be YYYY-MM-DD")
            opened = None
        if d.status == "ratified":
            named = [r for r in REQ_ID_RE.findall(d.resolution) if r in spec.requirements]
            if not named:
                err("is ratified but Resolution names no requirement of this spec; "
                    "a ratified decision becomes a requirement with a test")
        elif d.status == "rejected" and not d.resolution:
            err("is rejected but Resolution does not say what the agent must change")
        elif d.status == "open":
            if risk == "high" and final:
                err(f"high-risk decision is open; {d.owner or 'its owner'} must ratify or reject it "
                    "before this merges")
            elif risk == "standard":
                warn(f"is open and waiting for {d.owner or 'an owner'}")
            elif risk == "low" and opened and (today() - opened).days > config["decision_expiry_days"]:
                warn(f"has been open more than {config['decision_expiry_days']} days; "
                     "mark it expired or decide it")
    return out


def open_decisions(specs: list) -> list:
    rows = []
    for spec in specs:
        path = spec.dir / DECISIONS_NAME
        if path.is_file():
            rows.extend((spec, d) for d in parse_decisions(path) if d.status == "open")
    return sorted(rows, key=lambda r: (r[1].opened, r[0].id, r[1].id))


# ---------------------------------------------------------------- failure log

def read_failures(root: Path) -> list:
    import csv
    path = root / FAILURE_LOG
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(line for line in handle if not line.startswith("#"))
        return [{k: (v or "").strip() for k, v in row.items() if k} for row in reader]


def lint_failures(root: Path, config: dict) -> list:
    out = []
    path = root / FAILURE_LOG
    if not path.is_file():
        return out
    where = str(FAILURE_LOG)
    rows = read_failures(root)
    if rows and tuple(rows[0].keys())[:len(FAILURE_FIELDS)] != FAILURE_FIELDS:
        return [Finding("error", where, f"header must be: {','.join(FAILURE_FIELDS)}")]
    ids = {r["id"] for r in rows}
    for row in rows:
        tag = row.get("id") or "?"
        if row.get("source") not in FAILURE_SOURCES:
            out.append(Finding("error", where,
                               f"{tag}: source must be one of {', '.join(FAILURE_SOURCES)}"))
        if row.get("recurrence_of") and row["recurrence_of"] not in ids:
            out.append(Finding("error", where,
                               f"{tag}: recurrence_of names {row['recurrence_of']}, which is not in the log"))
        try:
            age = (today() - datetime.date.fromisoformat(row.get("date", ""))).days
        except ValueError:
            out.append(Finding("error", where, f"{tag}: date must be YYYY-MM-DD"))
            continue
        if not row.get("fix") and age > config["unfixed_failure_days"]:
            out.append(Finding("warning", where,
                               f"{tag}: no fix after {age} days; add the rule, test, generator "
                               "or document that stops it recurring"))
    return out


# ---------------------------------------------------------------- guard

def guard_spec(spec: Spec, root: Path) -> list:
    out = []
    where = str(spec.path.relative_to(root))
    if spec.status not in ("approved", "shipped"):
        return out
    lock_path = spec.dir / LOCK_NAME
    if not lock_path.is_file():
        return [Finding("error", where,
                        f"status is {spec.status} but there is no {LOCK_NAME}; "
                        f"the approvers must run: intent approve {spec.id} --role <role>")]
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [Finding("error", where, f"{LOCK_NAME} is not valid JSON ({exc})")]
    roles = {a.get("role") for a in lock.get("approvals", [])}
    if not roles and lock.get("approved_by"):
        roles = {"any"}
    if lock.get("risk") and lock["risk"] != spec.risk:
        out.append(Finding("error", where,
                           f"risk changed from {lock['risk']} to {spec.risk} since approval; "
                           f"approve again at the new tier: intent approve {spec.id} --role <role>"))
    else:
        needed = load_config(root)["tiers"].get(spec.risk, [])
        missing = [r for r in needed if r != "any" and r not in roles]
        if missing:
            out.append(Finding("error", where,
                               f"the lock lacks approval from: {', '.join(missing)} "
                               f"(risk {spec.risk})"))
    if lock.get("requirements_sha256") != requirements_digest(spec):
        out.append(Finding("error", where,
                           "Requirements or Contracts changed since approval; "
                           f"the approvers must review and run: intent approve {spec.id} --role <role>"))
    locked = lock.get("oracles", {})
    for rel in dict.fromkeys(rel for _, rel, _ in spec.oracles):
        target = root / rel
        if rel not in locked:
            out.append(Finding("error", where, f"oracle '{rel}' was added after approval"))
        elif not target.is_file():
            out.append(Finding("error", where, f"approved oracle '{rel}' was deleted"))
        elif sha256_file(target) != locked[rel]:
            out.append(Finding("error", where,
                               f"approved oracle '{rel}' was modified; "
                               f"the approvers must review and run: intent approve {spec.id} --role <role>"))
    listed = {rel for _, rel, _ in spec.oracles}
    for rel in locked:
        if rel not in listed:
            out.append(Finding("error", where,
                               f"approved oracle '{rel}' was removed from the Verification table"))
    return out


def orphan_tags(specs: list, root: Path) -> list:
    known = {req for spec in specs for req in spec.requirements}
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = Path(dirpath) / name
            if path.suffix not in SOURCE_EXT:
                continue
            if path.resolve().parent == Path(__file__).resolve().parent:
                continue  # the checker and its own tests
            for tag in sorted(tags_in(path) - known):
                out.append(Finding("warning", str(path.relative_to(root)),
                                   f"tag 'REQ: {tag}' matches no requirement in any spec"))
    return out


# ---------------------------------------------------------------- commands

def report(findings: list, strict: bool) -> int:
    for finding in findings:
        print(finding)
    errors = sum(f.level == "error" for f in findings)
    warnings = len(findings) - errors
    failed = errors > 0 or (strict and warnings > 0)
    print(f"intent: {errors} error(s), {warnings} warning(s)" + (" - FAILED" if failed else " - ok"))
    return 1 if failed else 0


def cmd_lint(args, root):
    return report(lint_all(load_specs(root), root), args.strict)


def cmd_guard(args, root):
    findings = []
    for spec in load_specs(root):
        findings.extend(guard_spec(spec, root))
    return report(findings, False)


def cmd_check(args, root):
    specs = load_specs(root)
    findings = lint_all(specs, root)
    for spec in specs:
        findings.extend(guard_spec(spec, root))
    findings.extend(orphan_tags(specs, root))
    return report(findings, args.strict)


def trace_rows(specs: list, root: Path) -> list:
    rows = []
    for spec in specs:
        if spec.status == "retired":
            continue
        for req_id, text in spec.requirements.items():
            oracles = [(rel, kind) for rid, rel, kind in spec.oracles if rid == req_id]
            good = [
                rel for rel, kind in oracles
                if (root / rel).is_file() and (kind == "manual" or req_id in tags_in(root / rel))
            ]
            state = "covered" if good else ("broken" if oracles else "missing")
            rows.append({
                "spec": spec.id, "status": spec.status, "requirement": req_id,
                "text": text, "oracles": [rel for rel, _ in oracles], "state": state,
            })
    return rows


def cmd_trace(args, root):
    rows = trace_rows(load_specs(root), root)
    if args.format == "json":
        print(json.dumps(rows, indent=2))
        return 0
    covered = sum(r["state"] == "covered" for r in rows)
    print(f"### Requirement coverage: {covered}/{len(rows)}\n")
    print("| Requirement | Spec status | State | Oracles |")
    print("| --- | --- | --- | --- |")
    for row in rows:
        oracles = "<br>".join(f"`{o}`" for o in row["oracles"]) or "-"
        print(f"| {row['requirement']} | {row['status']} | {row['state']} | {oracles} |")
    return 0


def _approver(explicit: str | None) -> str:
    if explicit:
        return explicit
    try:
        name = subprocess.run(["git", "config", "user.name"], capture_output=True,
                              text=True, timeout=5).stdout.strip()
        if name:
            return name
    except (OSError, subprocess.SubprocessError):
        pass
    return os.environ.get("USER", "unknown")


def approval_digest(spec: Spec, root: Path) -> str:
    """What a partial approval covers: requirements, oracles and risk."""
    oracles = sorted(set(rel for _, rel, _ in spec.oracles))
    parts = [requirements_digest(spec), spec.risk] + [
        f"{rel}:{sha256_file(root / rel)}" for rel in oracles if (root / rel).is_file()]
    return sha256_text("\n".join(parts))


def cmd_approve(args, root):
    if os.environ.get("CI"):
        print("intent: approve is a human action and does not run in CI")
        return 1
    matches = [s for s in load_specs(root) if s.id == args.id]
    if not matches:
        print(f"intent: no spec with id {args.id}")
        return 1
    spec = matches[0]
    findings = lint_spec(spec, root, as_status="approved")
    errors = [f for f in findings if f.level == "error"]
    if errors:
        for finding in findings:
            print(finding)
        print(f"intent: {args.id} cannot be approved until the errors above are fixed")
        return 1
    config = load_config(root)
    needed = config["tiers"].get(spec.risk)
    if not needed:
        print(f"intent: no approval tier is configured for risk '{spec.risk}'")
        return 1
    role = args.role or ("any" if needed == ["any"] else None)
    if role is None:
        print(f"intent: risk {spec.risk} needs approval from: {', '.join(needed)}. "
              f"Run: intent approve {spec.id} --role <{'|'.join(needed)}>")
        return 1
    if needed != ["any"] and role not in needed:
        print(f"intent: role '{role}' is not part of the {spec.risk} tier ({', '.join(needed)})")
        return 1
    by = _approver(args.by)
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    digest = approval_digest(spec, root)
    pending_path = spec.dir / PENDING_NAME
    pending = {"digest": digest, "approvals": []}
    if pending_path.is_file():
        old = json.loads(pending_path.read_text(encoding="utf-8"))
        if old.get("digest") == digest:
            pending = old
        else:
            print("intent: the spec, its oracles or its risk changed since the earlier approvals; "
                  "they were cleared and must be given again")
    others = [a for a in pending["approvals"] if a["role"] != role]
    if config.get("distinct_approvers") and any(a["by"] == by for a in others):
        print(f"intent: {by} already approved {spec.id} in another role; "
              "each role needs a different person")
        return 1
    pending["approvals"] = others + [{"role": role, "by": by, "at": now}]
    have = {a["role"] for a in pending["approvals"]}
    missing = [] if needed == ["any"] else [r for r in needed if r not in have]
    if missing:
        pending_path.write_text(json.dumps(pending, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"intent: recorded {role} approval of {spec.id} by {by}; "
              f"still needed: {', '.join(missing)}")
        return 0
    if spec.status == "draft":
        text = spec.path.read_text(encoding="utf-8")
        text = re.sub(r"(?m)^status:\s*draft\b", "status: approved", text, count=1)
        spec.path.write_text(text, encoding="utf-8")
    lock = {
        "spec": spec.id,
        "risk": spec.risk,
        "approvals": sorted(pending["approvals"], key=lambda a: a["role"]),
        "approved_at": now,
        "requirements_sha256": requirements_digest(spec),
        "oracles": {rel: sha256_file(root / rel) for _, rel, _ in spec.oracles},
    }
    (spec.dir / LOCK_NAME).write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n",
                                      encoding="utf-8")
    if pending_path.is_file():
        pending_path.unlink()
    if not (spec.dir / DECISIONS_NAME).is_file():
        (spec.dir / DECISIONS_NAME).write_text(DECISIONS_TEMPLATE.replace("{{ID}}", spec.id),
                                               encoding="utf-8")
    names = ", ".join(f"{a['by']} ({a['role']})" for a in lock["approvals"])
    print(f"intent: approved {spec.id} at risk {spec.risk} "
          f"({plural(len(spec.requirements), 'requirement')}, {plural(len(lock['oracles']), 'oracle file')}) by {names}")
    return 0


DECISIONS_TEMPLATE = """# Decision ledger: {{ID}}

Every choice the agent made that no requirement covered. The agent adds rows after each
run; the owner ratifies (name the new requirement in Resolution), rejects (say what must
change), or lets a low-risk row expire. `intent check` fails on an open high-risk row.

| ID | Question | Agent's choice | Risk | Owner | Status | Opened | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- |
"""


def cmd_decisions(args, root):
    rows = open_decisions(load_specs(root))
    if not rows:
        print("intent: no open decisions")
        return 0
    print("| Spec | Decision | Risk | Owner | Opened | Days open | Question |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for spec, d in rows:
        try:
            age = str((today() - datetime.date.fromisoformat(d.opened)).days)
        except ValueError:
            age = "?"
        print(f"| {spec.id} | {d.id} | {d.risk} | {d.owner} | {d.opened} | {age} | {d.question} |")
    return 0


def cmd_failures(args, root):
    rows = read_failures(root)
    if not rows:
        print(f"intent: no failures logged in {FAILURE_LOG}")
        return 0
    fixed = [r for r in rows if r.get("fix")]
    recurring = [r for r in rows if r.get("recurrence_of")]
    print(f"### Failure log: {plural(len(rows), 'failure')}\n")
    print(f"- Fixed in the repository: {len(fixed)} of {len(rows)}")
    print(f"- Recurred after an earlier failure: {len(recurring)} "
          f"({100 * len(recurring) // len(rows)}% repeat-failure rate)")
    causes = {}
    for row in rows:
        causes[row.get("cause") or "unknown"] = causes.get(row.get("cause") or "unknown", 0) + 1
    print("\n| Cause | Failures |\n| --- | --- |")
    for cause, count in sorted(causes.items(), key=lambda kv: -kv[1]):
        print(f"| {cause} | {count} |")
    unfixed = [r for r in rows if not r.get("fix")]
    if unfixed:
        print("\nNo fix yet: " + ", ".join(r["id"] for r in unfixed))
    return 0


def cmd_status(args, root):
    specs = [s for s in load_specs(root) if s.status != "retired"]
    rows = trace_rows(specs, root)
    decisions = open_decisions(specs)
    groups = {}
    for spec in specs:
        groups.setdefault(spec.meta.get("outcome") or "(no outcome)", []).append(spec)
    print("| Outcome | Spec | Status | Risk | Requirements covered | Open decisions |")
    print("| --- | --- | --- | --- | --- | --- |")
    for outcome in sorted(groups):
        for spec in groups[outcome]:
            mine = [r for r in rows if r["spec"] == spec.id]
            covered = sum(r["state"] == "covered" for r in mine)
            open_count = sum(1 for s, _ in decisions if s.id == spec.id)
            print(f"| {outcome} | {spec.id} | {spec.status} | {spec.risk} | "
                  f"{covered}/{len(mine)} | {open_count} |")
    return 0


OUTCOME_TEMPLATE = """---
id: {{ID}}
title: {{TITLE}}
owner: "{{OWNER}}"         # usually the product manager; on an FDE engagement, the customer
stakeholder: ""
measure: ""                # what shows the goal was met, e.g. share of deliveries missed
baseline: ""
target: ""
review: ""                 # date of the next review of the measure, YYYY-MM-DD
status: active             # active | met | dropped
---

## Goal

One paragraph: the stakeholder goal in their words, and why it matters now.

## Specs

Specs that serve this outcome set `outcome: {{ID}}` in their front matter.
Run `python tools/intent.py status` to see them with their coverage and open decisions.

## Reviews

- YYYY-MM-DD: measure at <value>; decision: continue | change course | stop
"""


def cmd_outcome(args, root):
    if not SPEC_ID.match(args.id):
        print("intent: id must look like OUT-1 (PREFIX-number)")
        return 1
    if outcome_path(root, args.id):
        print(f"intent: {args.id} already exists")
        return 1
    slug = re.sub(r"[^a-z0-9]+", "-", args.title.lower()).strip("-")
    target = root / "outcomes" / f"{args.id}-{slug}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(OUTCOME_TEMPLATE.replace("{{ID}}", args.id).replace("{{TITLE}}", args.title)
                      .replace("{{OWNER}}", args.owner), encoding="utf-8")
    print(f"intent: created {target.relative_to(root)}")
    return 0


BUILTIN_TEMPLATE = """---
id: {{ID}}
title: {{TITLE}}
status: draft
owner: "{{OWNER}}"
risk: standard
---

## Intent

## Non-goals

## Requirements

- {{ID}}.1: WHEN <trigger>, THE SYSTEM SHALL <response>.

## Verification

| Requirement | Oracle | Kind |
| --- | --- | --- |
"""


def cmd_new(args, root):
    if not SPEC_ID.match(args.id):
        print("intent: id must look like PAY-012 (PREFIX-number)")
        return 1
    if any(s.id == args.id for s in load_specs(root)):
        print(f"intent: {args.id} already exists")
        return 1
    slug = re.sub(r"[^a-z0-9]+", "-", args.title.lower()).strip("-")
    target = root / "specs" / f"{args.id}-{slug}" / "spec.md"
    template_path = root / "specs" / "_template" / "spec.md"
    template = (template_path.read_text(encoding="utf-8")
                if template_path.is_file() else BUILTIN_TEMPLATE)
    content = (template.replace("{{ID}}", args.id).replace("{{TITLE}}", args.title)
               .replace("{{OWNER}}", args.owner))
    target.parent.mkdir(parents=True, exist_ok=False)
    target.write_text(content, encoding="utf-8")
    print(f"intent: created {target.relative_to(root)}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="intent", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", help="repo root (default: nearest parent with specs/)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("new", help="scaffold a spec")
    p.add_argument("id")
    p.add_argument("title")
    p.add_argument("--owner", default="@owner")
    p.set_defaults(func=cmd_new)

    for name, func, text in (("lint", cmd_lint, "check spec structure and oracles"),
                             ("check", cmd_check, "lint + guard + orphan tags")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--strict", action="store_true", help="treat warnings as failures")
        p.set_defaults(func=func)

    p = sub.add_parser("guard", help="verify approved specs against their locks")
    p.set_defaults(func=cmd_guard)

    p = sub.add_parser("trace", help="print the requirement -> oracle matrix")
    p.add_argument("--format", choices=("md", "json"), default="md")
    p.set_defaults(func=cmd_trace)

    p = sub.add_parser("approve", help="record 1 human approval of a spec and its oracles")
    p.add_argument("id")
    p.add_argument("--role", help="requirements | tests | security (low risk: optional)")
    p.add_argument("--by", help="approver name (default: git user.name)")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("outcome", help="scaffold an outcome")
    p.add_argument("id")
    p.add_argument("title")
    p.add_argument("--owner", default="@owner")
    p.set_defaults(func=cmd_outcome)

    for name, func, text in (("decisions", cmd_decisions, "list open decisions"),
                             ("failures", cmd_failures, "summarize the failure log"),
                             ("status", cmd_status, "report by outcome and spec")):
        p = sub.add_parser(name, help=text)
        p.set_defaults(func=func)

    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else find_root(Path.cwd().resolve())
    return args.func(args, root)


if __name__ == "__main__":
    sys.exit(main())
