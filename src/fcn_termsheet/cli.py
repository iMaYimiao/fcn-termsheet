"""命令行入口：把扫描结果 JSON 渲染为条款单 HTML / PDF。

用法：
  fcn-termsheet list data/fcn_opportunities.json
  fcn-termsheet render data/fcn_opportunities.json CRCL-20261224-43PUT --out out/
  fcn-termsheet render-all data/fcn_opportunities.json --top 10 --out out/ --pdf
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from .termsheet import build_termsheet_html, product_code


def _load(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    # 兼容两种形态：{opportunities: [...]} 或直接是数组
    if isinstance(data, dict):
        return data.get("opportunities") or []
    return data or []


def _write_html(opp: dict, out_dir: Path) -> Path:
    code = product_code(opp)
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{code}.html"
    p.write_text(build_termsheet_html(opp), encoding="utf-8")
    return p


def cmd_list(args: argparse.Namespace) -> int:
    opps = _load(Path(args.data))
    if not opps:
        print("未找到 opportunities 数据", file=sys.stderr)
        return 1
    print(f"{'代码':<28} {'年化':>8} {'胜率':>8} {'期限':>6}")
    for o in opps:
        print(
            f"{product_code(o):<28} "
            f"{o.get('annualized', 0) * 100:>7.1f}% "
            f"{o.get('win_rate', 0) * 100:>7.1f}% "
            f"{o.get('dte', 0):>5}d"
        )
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    opps = _load(Path(args.data))
    code = args.code.upper()
    opp = next((o for o in opps if product_code(o).upper() == code), None)
    if opp is None:
        print(f"未找到产品代码 {code}", file=sys.stderr)
        return 1
    out_dir = Path(args.out)
    p = _write_html(opp, out_dir)
    print(f"✓ {p}")
    if args.pdf:
        from .pdf_export import html_to_pdf

        pdf_path = out_dir / f"{code}.pdf"
        ok = asyncio.run(html_to_pdf(build_termsheet_html(opp), pdf_path))
        if ok:
            print(f"✓ {pdf_path}")
        else:
            print("✗ PDF 生成失败（可先用浏览器打开 HTML 再打印）", file=sys.stderr)
            return 1
    return 0


def cmd_render_all(args: argparse.Namespace) -> int:
    opps = _load(Path(args.data))[: args.top]
    if not opps:
        print("未找到 opportunities 数据", file=sys.stderr)
        return 1
    out_dir = Path(args.out)
    html_paths = [_write_html(o, out_dir) for o in opps]
    for p in html_paths:
        print(f"✓ {p}")
    if args.pdf:
        from .pdf_export import html_to_pdf

        for o, p in zip(opps, html_paths):
            pdf_path = p.with_suffix(".pdf")
            ok = asyncio.run(html_to_pdf(build_termsheet_html(o), pdf_path))
            print(("✓ " if ok else "✗ ") + str(pdf_path))
    print(f"\n共 {len(html_paths)} 份条款单 → {out_dir}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fcn-termsheet", description="FCN 结构化票据条款单生成器")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="列出扫描结果里的可渲染产品")
    p_list.add_argument("data", help="扫描结果 JSON 路径")
    p_list.set_defaults(func=cmd_list)

    p_one = sub.add_parser("render", help="渲染单个产品代码")
    p_one.add_argument("data", help="扫描结果 JSON 路径")
    p_one.add_argument("code", help="产品代码，如 CRCL-20261224-43PUT")
    p_one.add_argument("--out", default="out", help="输出目录（默认 out/）")
    p_one.add_argument("--pdf", action="store_true", help="同时生成 PDF（需 playwright）")
    p_one.set_defaults(func=cmd_render)

    p_all = sub.add_parser("render-all", help="批量渲染前 N 个产品")
    p_all.add_argument("data", help="扫描结果 JSON 路径")
    p_all.add_argument("--top", type=int, default=10, help="渲染数量（默认 10）")
    p_all.add_argument("--out", default="out", help="输出目录（默认 out/）")
    p_all.add_argument("--pdf", action="store_true", help="同时生成 PDF（需 playwright）")
    p_all.set_defaults(func=cmd_render_all)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
