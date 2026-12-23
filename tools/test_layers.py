"""Tests for the layer check. Run: pytest tools/test_layers.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import layers  # noqa: E402


def make(tmp_path, files, package=""):
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "layers.json").write_text(json.dumps({
        "source_root": "src", "package": package,
        "layers": ["types", "repo", "service", "ui"],
        "extensions": [".py", ".ts"]}))
    for rel, text in files.items():
        path = tmp_path / "src" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return layers.check(tmp_path)


def test_downward_imports_pass(tmp_path):
    assert make(tmp_path, {
        "service/orders.py": "from src.repo.orders import load\nfrom ..types import Order\n",
        "ui/page.ts": "import { place } from '../service/orders';\n"}) == []


def test_python_upward_import_fails_with_a_fix(tmp_path):
    found = make(tmp_path, {"repo/orders.py": "from src.service.pricing import price\n"})
    assert len(found) == 1 and "Fix:" in found[0][2] and "'repo' imports from 'service'" in found[0][2]


def test_relative_python_upward_import_fails(tmp_path):
    assert len(make(tmp_path, {"types/order.py": "from ..ui import widgets\n"})) == 1


def test_typescript_upward_import_fails(tmp_path):
    found = make(tmp_path, {"service/x.ts": "import { Button } from '@/ui/button';\n"})
    assert len(found) == 1


def test_file_outside_layers_fails(tmp_path):
    found = make(tmp_path, {"helpers/util.py": "x = 1\n"})
    assert len(found) == 1 and "outside every layer" in found[0][2]


def test_package_prefix(tmp_path):
    assert make(tmp_path, {"app/repo/a.py": "from app.ui import page\n"}, package="app") != []
    (tmp_path / "src" / "app" / "repo" / "a.py").write_text("from app.types import T\n")
    assert layers.check(tmp_path) == []
