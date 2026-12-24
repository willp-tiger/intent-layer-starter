"""Tests for the intent checker itself. Run: pytest tools/test_intent.py"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import intent  # noqa: E402

SPEC = """---
id: DEMO-001
title: Demo
status: {status}
owner: "@team"
risk: {risk}
---

## Intent

Demo.

## Non-goals

- None.

## Requirements

- DEMO-001.1: WHEN a thing happens, THE SYSTEM SHALL respond.
- DEMO-001.2: IF it breaks, THEN THE SYSTEM SHALL
  report the failure.

## Verification

| Requirement | Oracle | Kind |
| --- | --- | --- |
| DEMO-001.1 | tests/test_demo.py | example |
| DEMO-001.2 | tests/test_demo.py | example |
"""

ORACLE = "# REQ: DEMO-001.1\n# REQ: DEMO-001.2\ndef test_demo():\n    assert True\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    (tmp_path / "specs" / "DEMO-001-demo").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    write_spec(tmp_path)
    (tmp_path / "tests" / "test_demo.py").write_text(ORACLE)
    return tmp_path


def write_spec(root, status="draft", risk="medium", text=None):
    path = root / "specs" / "DEMO-001-demo" / "spec.md"
    path.write_text(text or SPEC.format(status=status, risk=risk))
    return path


def run(root, *argv):
    return intent.main(["--root", str(root), *argv])


def approve_all(root, spec="DEMO-001"):
    """Standard tier: the requirements and tests roles, 2 different people."""
    run(root, "approve", spec, "--role", "requirements", "--by", "Ada")
    return run(root, "approve", spec, "--role", "tests", "--by", "Grace")


SPEC_DIR = "specs/DEMO-001-demo"
LEDGER_HEAD = ("| ID | Question | Agent's choice | Risk | Owner | Status | Opened | Resolution |\n"
               "| --- | --- | --- | --- | --- | --- | --- | --- |\n")


def ledger(root, *rows):
    (root / SPEC_DIR / "decisions.md").write_text(LEDGER_HEAD + "".join(r + "\n" for r in rows))


def errors(root):
    specs = intent.load_specs(root)
    found = intent.lint_all(specs, root)
    for spec in specs:
        found.extend(intent.guard_spec(spec, root))
    return [f.message for f in found if f.level == "error"]


def test_valid_draft_passes(repo):
    assert run(repo, "check") == 0


def test_multiline_requirement_is_joined(repo):
    spec = intent.load_specs(repo)[0]
    assert spec.requirements["DEMO-001.2"].endswith("report the failure.")


def test_requirement_without_shall_fails(repo):
    write_spec(repo, text=SPEC.format(status="draft", risk="medium").replace(
        "THE SYSTEM SHALL respond", "the system responds"))
    assert any("no SHALL" in m for m in errors(repo))
    assert run(repo, "lint") == 1


def test_draft_missing_oracle_is_only_a_warning(repo):
    (repo / "tests" / "test_demo.py").unlink()
    assert run(repo, "lint") == 0
    assert run(repo, "lint", "--strict") == 1


def test_approved_without_lock_fails(repo):
    write_spec(repo, status="approved")
    assert any("no oracles.lock" in m for m in errors(repo))


def test_approved_requires_tag_in_oracle(repo):
    write_spec(repo, status="approved")
    (repo / "tests" / "test_demo.py").write_text("# REQ: DEMO-001.1\n")
    assert any("DEMO-001.2" in m and "tag" in m for m in errors(repo))


def test_approve_writes_lock_and_sets_status(repo):
    assert approve_all(repo) == 0
    lock = json.loads((repo / "specs" / "DEMO-001-demo" / "oracles.lock").read_text())
    assert [a["by"] for a in lock["approvals"]] == ["Ada", "Grace"]
    assert lock["risk"] == "standard"
    assert list(lock["oracles"]) == ["tests/test_demo.py"]
    assert intent.load_specs(repo)[0].status == "approved"
    assert run(repo, "check") == 0


def test_approve_refuses_in_ci(repo, monkeypatch):
    monkeypatch.setenv("CI", "true")
    assert run(repo, "approve", "DEMO-001") == 1


def test_approve_refuses_spec_with_errors(repo):
    (repo / "tests" / "test_demo.py").unlink()
    assert run(repo, "approve", "DEMO-001") == 1
    assert not (repo / "specs" / "DEMO-001-demo" / "oracles.lock").exists()


def test_guard_catches_modified_oracle(repo):
    approve_all(repo)
    (repo / "tests" / "test_demo.py").write_text(ORACLE.replace("assert True", "pass"))
    assert any("was modified" in m for m in errors(repo))
    assert run(repo, "guard") == 1


def test_guard_catches_deleted_oracle(repo):
    approve_all(repo)
    (repo / "tests" / "test_demo.py").unlink()
    assert run(repo, "guard") == 1


def test_guard_catches_changed_requirement(repo):
    approve_all(repo)
    path = repo / "specs" / "DEMO-001-demo" / "spec.md"
    path.write_text(path.read_text().replace("SHALL respond", "SHALL respond within 1 second"))
    assert any("changed since approval" in m for m in errors(repo))


def test_guard_ignores_edits_outside_requirements(repo):
    approve_all(repo)
    path = repo / "specs" / "DEMO-001-demo" / "spec.md"
    path.write_text(path.read_text().replace("Demo.", "Demo, reworded."))
    assert run(repo, "check") == 0


def test_guard_catches_oracle_dropped_from_table(repo):
    approve_all(repo)
    (repo / "tests" / "test_other.py").write_text(ORACLE)
    path = repo / "specs" / "DEMO-001-demo" / "spec.md"
    path.write_text(path.read_text().replace("tests/test_demo.py", "tests/test_other.py"))
    messages = errors(repo)
    assert any("added after approval" in m for m in messages)
    assert any("removed from the Verification table" in m for m in messages)


def test_high_risk_needs_property_oracle_and_nonfunctional(repo):
    write_spec(repo, status="approved", risk="high")
    messages = errors(repo)
    assert any("Non-functional" in m for m in messages)
    assert any("property test" in m for m in messages)


def test_implementation_code_block_warns(repo):
    path = write_spec(repo)
    path.write_text(path.read_text() + "\n```python\nprint('x')\n```\n")
    spec = intent.load_specs(repo)[0]
    assert any("implementation code" in f.message for f in intent.lint_spec(spec, repo))


def test_heading_inside_code_fence_is_not_a_section(repo):
    path = write_spec(repo)
    path.write_text(path.read_text() + "\n## Contracts\n\n```contract\n## not a heading\n```\n")
    assert "not a heading" not in intent.load_specs(repo)[0].sections


def test_orphan_tag_is_reported(repo):
    (repo / "tests" / "test_stray.py").write_text("# REQ: GONE-009.1\n")
    found = intent.orphan_tags(intent.load_specs(repo), repo)
    assert len(found) == 1 and "GONE-009.1" in found[0].message


def test_trace_reports_states(repo):
    rows = intent.trace_rows(intent.load_specs(repo), repo)
    assert [r["state"] for r in rows] == ["covered", "covered"]
    (repo / "tests" / "test_demo.py").unlink()
    rows = intent.trace_rows(intent.load_specs(repo), repo)
    assert [r["state"] for r in rows] == ["broken", "broken"]


def test_new_scaffolds_a_lintable_spec(repo):
    assert run(repo, "new", "DEMO-002", "Second thing", "--owner", "@me") == 0
    assert (repo / "specs" / "DEMO-002-second-thing" / "spec.md").is_file()
    assert run(repo, "new", "DEMO-002", "Again") == 1
    assert run(repo, "lint") == 0


def test_duplicate_spec_id_fails(repo):
    (repo / "specs" / "DEMO-001-copy").mkdir()
    (repo / "specs" / "DEMO-001-copy" / "spec.md").write_text(
        SPEC.format(status="draft", risk="medium"))
    assert any("also used by" in m for m in errors(repo))


# ---------------------------------------------------------------- template placeholders

def test_placeholder_in_draft_is_only_a_warning(repo):
    path = write_spec(repo)
    path.write_text(path.read_text().replace("THE SYSTEM SHALL respond.", "THE SYSTEM SHALL <response>."))
    findings = intent.lint_spec(intent.load_specs(repo)[0], repo)
    assert not any(f.level == "error" and "placeholder" in f.message for f in findings)
    assert any(f.level == "warning" and "placeholder" in f.message for f in findings)
    assert run(repo, "lint") == 0
    assert run(repo, "lint", "--strict") == 1


def test_placeholder_in_approved_spec_is_an_error(repo):
    path = write_spec(repo, status="approved")
    path.write_text(path.read_text().replace("THE SYSTEM SHALL respond.", "THE SYSTEM SHALL <response>."))
    assert any("placeholder" in m and "<response>" in m for m in errors(repo))


def test_placeholder_blocks_approval(repo):
    path = write_spec(repo)
    path.write_text(path.read_text().replace("WHEN a thing happens", "WHEN <trigger>"))
    assert run(repo, "approve", "DEMO-001", "--role", "requirements", "--by", "Ada") == 1
    assert not (repo / SPEC_DIR / "oracles.lock").exists()
    assert not (repo / SPEC_DIR / "approvals.json").exists()


def test_placeholder_in_outcome_is_an_error(repo):
    assert run(repo, "outcome", "OUT-1", "Fewer missed deliveries") == 0
    path = next((repo / "outcomes").glob("OUT-1-*.md"))
    path.write_text(path.read_text() + "\nWhy this exists, at length.\n")
    found = intent.lint_outcomes(repo)
    assert any("placeholder" in f.message and "Why this exists" in f.message for f in found)


# ---------------------------------------------------------------- proof oracles

def use_proof_oracle(repo, tag=True):
    """Point both requirements at a contract file verified by a proof oracle."""
    (repo / "contracts").mkdir(exist_ok=True)
    body = "// a verified contract\nfn demo() {}\n"
    if tag:
        body = "// REQ: DEMO-001.1\n// REQ: DEMO-001.2\n" + body
    (repo / "contracts" / "demo.rs").write_text(body)
    text = SPEC.format(status="draft", risk="medium")
    text = text.replace("| DEMO-001.1 | tests/test_demo.py | example |",
                        "| DEMO-001.1 | contracts/demo.rs | proof |")
    text = text.replace("| DEMO-001.2 | tests/test_demo.py | example |",
                        "| DEMO-001.2 | contracts/demo.rs | proof |")
    return write_spec(repo, text=text)


def test_proof_oracle_is_accepted_and_locked(repo):
    use_proof_oracle(repo)
    assert run(repo, "lint") == 0
    assert approve_all(repo) == 0
    lock = json.loads((repo / SPEC_DIR / "oracles.lock").read_text())
    assert "contracts/demo.rs" in lock["oracles"]
    assert run(repo, "check") == 0


def test_guard_catches_weakened_proof_oracle(repo):
    use_proof_oracle(repo)
    approve_all(repo)
    path = repo / "contracts" / "demo.rs"
    path.write_text(path.read_text().replace("a verified contract", "a weaker contract"))
    assert any("was modified" in m for m in errors(repo))
    assert run(repo, "guard") == 1


def test_proof_oracle_needs_req_tag_in_its_file(repo):
    use_proof_oracle(repo, tag=False)
    spec = intent.load_specs(repo)[0]
    findings = intent.lint_spec(spec, repo, as_status="approved")
    assert any("has no 'REQ:" in f.message and f.level == "error" for f in findings)

def test_standard_tier_needs_both_roles_before_the_lock(repo):
    assert run(repo, "approve", "DEMO-001", "--role", "requirements", "--by", "Ada") == 0
    assert not (repo / SPEC_DIR / "oracles.lock").exists()
    assert intent.load_specs(repo)[0].status == "draft"
    assert run(repo, "approve", "DEMO-001", "--role", "tests", "--by", "Grace") == 0
    assert (repo / SPEC_DIR / "oracles.lock").exists()
    assert (repo / SPEC_DIR / "decisions.md").exists()


def test_role_is_required_above_low_risk(repo):
    assert run(repo, "approve", "DEMO-001", "--by", "Ada") == 1


def test_low_risk_needs_one_approver(repo):
    write_spec(repo, risk="low")
    assert run(repo, "approve", "DEMO-001", "--by", "Ada") == 0
    assert run(repo, "check") == 0


def test_same_person_cannot_fill_two_roles(repo):
    run(repo, "approve", "DEMO-001", "--role", "requirements", "--by", "Ada")
    assert run(repo, "approve", "DEMO-001", "--role", "tests", "--by", "Ada") == 1


def test_partial_approval_resets_when_the_spec_changes(repo):
    run(repo, "approve", "DEMO-001", "--role", "requirements", "--by", "Ada")
    path = repo / SPEC_DIR / "spec.md"
    path.write_text(path.read_text().replace("SHALL respond", "SHALL respond in 1 second"))
    run(repo, "approve", "DEMO-001", "--role", "tests", "--by", "Grace")
    assert not (repo / SPEC_DIR / "oracles.lock").exists()


def test_high_tier_needs_security(repo):
    text = SPEC.format(status="draft", risk="high").replace(
        "| DEMO-001.1 | tests/test_demo.py | example |", "| DEMO-001.1 | tests/test_demo.py | property |")
    write_spec(repo, text=text + "\n## Non-functional\n\n- Logged.\n")
    approve_all(repo)
    assert not (repo / SPEC_DIR / "oracles.lock").exists()
    assert run(repo, "approve", "DEMO-001", "--role", "security", "--by", "Linus") == 0
    assert run(repo, "check") == 0


def test_lowering_risk_after_approval_fails(repo):
    approve_all(repo)
    path = repo / SPEC_DIR / "spec.md"
    path.write_text(path.read_text().replace("risk: medium", "risk: low"))
    assert any("risk changed" in m for m in errors(repo))


def test_medium_is_read_as_standard(repo):
    assert intent.load_specs(repo)[0].risk == "standard"


# ---------------------------------------------------------------- decision ledger

def test_approved_spec_needs_a_ledger(repo):
    approve_all(repo)
    (repo / SPEC_DIR / "decisions.md").unlink()
    assert any("decisions.md" in m for m in errors(repo))


def test_open_high_risk_decision_blocks(repo):
    approve_all(repo)
    ledger(repo, "| D1 | Which time zone? | Depot's | high | @pm | open | 2026-12-01 | |")
    assert any("high-risk decision is open" in m for m in errors(repo))
    assert run(repo, "check") == 1


def test_ratified_decision_must_name_a_requirement(repo):
    approve_all(repo)
    ledger(repo, "| D1 | Which time zone? | Depot's | standard | @pm | ratified | 2026-12-01 | yes |")
    assert any("names no requirement" in m for m in errors(repo))
    ledger(repo, "| D1 | Which time zone? | Depot's | standard | @pm | ratified | 2026-12-01 | DEMO-001.2 |")
    assert run(repo, "check") == 0


def test_rejected_decision_needs_a_resolution(repo):
    ledger(repo, "| D1 | Q | C | low | @pm | rejected | 2026-12-01 | |")
    assert any("rejected" in m for m in errors(repo))


def test_old_low_risk_decision_is_flagged_to_expire(repo, monkeypatch):
    monkeypatch.setenv("INTENT_TODAY", "2026-12-30")
    ledger(repo, "| D1 | Q | C | low | @pm | open | 2026-12-01 | |")
    found = intent.lint_all(intent.load_specs(repo), repo)
    assert any("mark it expired" in f.message for f in found)


def test_decisions_command_lists_open_rows(repo, capsys):
    ledger(repo, "| D1 | Which time zone? | Depot's | standard | @pm | open | 2026-12-01 | |")
    assert run(repo, "decisions") == 0
    assert "Which time zone?" in capsys.readouterr().out


# ---------------------------------------------------------------- failure log and outcomes

def failures(root, *rows):
    (root / "failures").mkdir(exist_ok=True)
    (root / "failures" / "log.csv").write_text(
        "id,date,spec,source,cause,fix,recurrence_of\n" + "".join(r + "\n" for r in rows))


def test_failure_log_summary(repo, capsys, monkeypatch):
    monkeypatch.setenv("INTENT_TODAY", "2026-12-23")
    failures(repo, "F1,2026-12-20,DEMO-001,test,missing-context,AGENTS.md,",
             "F2,2026-12-22,DEMO-001,review,missing-context,,F1")
    assert run(repo, "failures") == 0
    out = capsys.readouterr().out
    assert "50% repeat-failure rate" in out and "No fix yet: F2" in out


def test_failure_log_rejects_unknown_recurrence_and_flags_old_unfixed(repo, monkeypatch):
    monkeypatch.setenv("INTENT_TODAY", "2026-12-23")
    failures(repo, "F1,2026-12-01,DEMO-001,test,layering,,F9")
    found = intent.lint_all(intent.load_specs(repo), repo)
    assert any("F9" in f.message and f.level == "error" for f in found)
    assert any("no fix after" in f.message for f in found)


def test_outcome_scaffold_and_link(repo, capsys):
    assert run(repo, "outcome", "OUT-1", "Fewer missed deliveries") == 0
    path = repo / SPEC_DIR / "spec.md"
    path.write_text(path.read_text().replace("risk: medium", "risk: medium\noutcome: OUT-1"))
    found = [f.message for f in intent.lint_all(intent.load_specs(repo), repo) if f.level == "error"]
    assert any("measure" in m for m in found)  # the scaffold leaves the measure to fill in
    assert not any("has no file" in m for m in found)
    assert run(repo, "status") == 0
    assert "OUT-1" in capsys.readouterr().out


def test_unknown_outcome_fails(repo):
    path = repo / SPEC_DIR / "spec.md"
    path.write_text(path.read_text().replace("risk: medium", "risk: medium\noutcome: OUT-9"))
    assert any("OUT-9" in m for m in errors(repo))
