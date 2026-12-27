"""Frontend integration contract checks (exports, CSS namespacing, i18n parity)."""
from __future__ import annotations

import json
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
FE = MODULE_ROOT / "frontend"


def test_required_frontend_files_exist():
    for rel in [
        "module.js",
        "module.css",
        "standalone.html",
        "i18n/en.json",
        "i18n/hi.json",
        "i18n/gu.json",
    ]:
        assert (FE / rel).is_file(), f"Missing {rel}"


def test_module_exports_mount_and_unmount():
    src = (FE / "module.js").read_text(encoding="utf-8")
    assert "export async function mount(" in src
    assert "export function unmount(" in src


def test_css_is_namespaced_with_sm_market():
    css = (FE / "module.css").read_text(encoding="utf-8")
    assert ".sm-market-root" in css
    # Ensure no foreign module prefixes leaked in
    assert ".sm-core-" not in css
    assert ".sm-ai-" not in css
    assert ".sm-learn-" not in css


def test_i18n_key_parity_across_en_hi_gu():
    en = json.loads((FE / "i18n/en.json").read_text(encoding="utf-8"))
    hi = json.loads((FE / "i18n/hi.json").read_text(encoding="utf-8"))
    gu = json.loads((FE / "i18n/gu.json").read_text(encoding="utf-8"))
    assert set(en.keys()) == set(hi.keys()) == set(gu.keys())
    for k in en:
        assert hi[k].strip() != ""
        assert gu[k].strip() != ""
