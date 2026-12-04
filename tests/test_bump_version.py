"""scripts/bump_version.py changes our version and never a dependency's."""
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "bump_version.py"


def _load():
    spec = importlib.util.spec_from_file_location("bump_version", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_bump_leaves_a_dependency_with_the_same_number(tmp_path, monkeypatch):
    bump = _load()
    monkeypatch.setattr(bump, "ROOT", tmp_path)
    files = {
        "openleads/__init__.py": '__version__ = "1.2.3"\n',
        "pyproject.toml": 'name = "openleads"\nversion = "1.2.3"\ndeps = ["x==1.2.3"]\n',
        "CHANGELOG.md": "# Changelog\n\n## [Unreleased]\n\n- a thing\n",
    }
    for rel in bump.TEXT:
        files[rel] = "pipx install openleads==1.2.3 (not 11.2.3 or 1.2.30)\n"
    for rel in bump.PACKAGES:
        files[rel] = json.dumps({"name": "x", "version": "1.2.3",
                                 "dependencies": {"dep": "^1.2.3"}}, indent=2) + "\n"
    lock = {"name": "x", "version": "1.2.3", "lockfileVersion": 3, "packages": {
        "": {"name": "x", "version": "1.2.3"},
        "node_modules/dep": {"version": "1.2.3",
                             "resolved": "https://registry.npmjs.org/dep/-/dep-1.2.3.tgz"}}}
    for rel in bump.LOCKS:
        files[rel] = json.dumps(lock, indent=2) + "\n"
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text)

    changed = bump.bump("1.3.0", today="2026-12-04")
    assert len(changed) == 3 + len(bump.TEXT) + len(bump.PACKAGES) + len(bump.LOCKS)
    assert (tmp_path / "openleads/__init__.py").read_text() == '__version__ = "1.3.0"\n'
    assert 'version = "1.3.0"' in (tmp_path / "pyproject.toml").read_text()
    assert '"x==1.2.3"' in (tmp_path / "pyproject.toml").read_text()
    assert (tmp_path / bump.TEXT[0]).read_text() == \
        "pipx install openleads==1.3.0 (not 11.2.3 or 1.2.30)\n"
    pkg = json.loads((tmp_path / bump.PACKAGES[0]).read_text())
    assert pkg["version"] == "1.3.0" and pkg["dependencies"]["dep"] == "^1.2.3"
    got = json.loads((tmp_path / bump.LOCKS[0]).read_text())
    assert got["version"] == "1.3.0" and got["packages"][""]["version"] == "1.3.0"
    assert got["packages"]["node_modules/dep"]["version"] == "1.2.3"
    assert got["packages"]["node_modules/dep"]["resolved"].endswith("dep-1.2.3.tgz")
    assert "## [Unreleased]\n\n## [1.3.0] - 2026-12-04\n\n- a thing" in \
        (tmp_path / "CHANGELOG.md").read_text()
