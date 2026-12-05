"""最小测试：确保核心渲染路径不会崩、关键数字落到 HTML 里。"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from fcn_termsheet.termsheet import build_termsheet_html, product_code  # noqa: E402

SAMPLE = ROOT / "examples" / "fcn_opportunities.sample.json"


def _load():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))["opportunities"]


def test_product_code():
    opp = {"symbol": "CRCL", "expiry": "2026-12-24", "strike": 43}
    assert product_code(opp) == "CRCL-20261224-43PUT"


def test_render_contains_key_fields():
    opp = _load()[0]
    html = build_termsheet_html(opp)
    assert opp["symbol"] in html
    assert "条款单" in html or "Term Sheet" in html
    assert "风险揭示" in html
    assert "不构成任何投资建议" in html
    assert "—" not in html.split("<body")[0]  # 模板头不应有未替换占位


def test_render_all_handles_missing_optional_fields():
    opp = {
        "symbol": "TEST",
        "expiry": "2026-01-16",
        "strike": 100,
        "spot": 105,
        "premium": 2,
        "dte": 30,
        "capital_required": 10000,
    }
    html = build_termsheet_html(opp)
    assert "TEST" in html
    assert "100" in html
