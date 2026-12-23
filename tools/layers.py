#!/usr/bin/env python3
"""layers: enforce the architecture's dependency direction.

Each folder under the source root is a layer, listed in tools/layers.json from the
bottom up. Code in a layer may import only from its own layer and the layers listed
before it. The error messages are written for coding agents: each says what to do.

Run: python tools/layers.py          (exit 1 when any import breaks the rule)
Standard library only. Reads Python and TypeScript/JavaScript imports.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PY_IMPORT = re.compile(r"^\s*(?:from\s+(\.*[\w.]*)\s+import|import\s+([\w.]+))")
JS_IMPORT = re.compile(r"""(?:import|export)\s[^'"]*?from\s+['"]([^'"]+)['"]|import\(\s*['"]([^'"]+)['"]\s*\)|require\(\s*['"]([^'"]+)['"]\s*\)""")


def load(root: Path) -> dict:
    path = root / "tools" / "layers.json"
    if not path.is_file():
        sys.exit("layers: tools/layers.json not found")
    return json.loads(path.read_text(encoding="utf-8"))


def layer_of(parts: list, config: dict):
    """Layer name for a path inside the source root, given as a list of parts."""
    if config.get("package"):
        if not parts or parts[0] != config["package"]:
            return None
        parts = parts[1:]
    return parts[0] if parts and parts[0] in config["layers"] else None


def py_target(spec: str, file_parts: list, config: dict):
    if spec.startswith("."):
        dots = len(spec) - len(spec.lstrip("."))
        base = file_parts[:-1][: len(file_parts) - dots]
        parts = base + [p for p in spec.lstrip(".").split(".") if p]
    else:
        parts = spec.split(".")
        if parts and parts[0] == Path(config["source_root"]).name:
            parts = parts[1:]
    return layer_of(parts, config)


def js_target(spec: str, file: Path, src: Path, config: dict):
    if spec.startswith("@/"):
        parts = spec[2:].split("/")
    elif spec.startswith("."):
        try:
            parts = list((file.parent / spec).resolve().relative_to(src.resolve()).parts)
        except ValueError:
            return None
    else:
        return None
    return layer_of(parts, config)


def check(root: Path) -> list:
    config = load(root)
    src = root / config["source_root"]
    order = {name: i for i, name in enumerate(config["layers"])}
    problems = []
    if not src.is_dir():
        return problems
    for file in sorted(src.rglob("*")):
        if file.suffix not in config["extensions"] or "node_modules" in file.parts:
            continue
        rel = list(file.relative_to(src).with_suffix("").parts)
        own = layer_of(rel, config)
        if own is None:
            problems.append((file, 0, f"is outside every layer. Move it into one of "
                                      f"{config['source_root']}/{{{','.join(config['layers'])}}}/"))
            continue
        for number, line in enumerate(file.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
            targets = []
            if file.suffix == ".py":
                m = PY_IMPORT.match(line)
                if m:
                    targets.append(py_target(m.group(1) or m.group(2), rel, config))
            else:
                for m in JS_IMPORT.finditer(line):
                    spec = next(g for g in m.groups() if g)
                    targets.append(js_target(spec, file, src, config))
            for target in targets:
                if target and order[target] > order[own]:
                    allowed = ", ".join(config["layers"][: order[own] + 1])
                    problems.append((file, number,
                        f"'{own}' imports from '{target}', a higher layer. '{own}' may import only "
                        f"from: {allowed}. Fix: move what '{own}' needs down into '{own}' or a lower "
                        f"layer, or have '{target}' pass it in as an argument. Do not edit "
                        f"tools/layers.json to allow this; that needs a human decision."))
    return problems


def main(argv=None) -> int:
    root = Path(argv[0]).resolve() if argv else Path.cwd()
    problems = check(root)
    for file, number, message in problems:
        where = f"{file.relative_to(root)}:{number}" if number else str(file.relative_to(root))
        print(f"ERROR   {where}: {message}")
    print(f"layers: {len(problems)} error(s)" + (" - FAILED" if problems else " - ok"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
