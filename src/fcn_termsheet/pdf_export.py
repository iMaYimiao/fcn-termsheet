"""
条款单 PDF 生成 —— 用本地 Chromium 打印

方案选择（为什么不用 reportlab / weasyprint）：
· weasyprint：需 pango/cairo 系统库，安装门槛高
· reportlab：需手工排版，中文字体要单独注册，维护成本高
· Chromium 打印：Playwright 自带，中文渲染开箱即用，样式与 HTML 完全一致

实现要点：
1. 直接复用 termsheet.build_termsheet_html() 的 HTML，PDF 与网页视觉一致
2. 等 document.fonts.ready 再打印，避免字体未加载导致中文变方块
3. 失败时降级为保留 HTML（浏览器可手动打印），不中断批量流程
"""

from __future__ import annotations

from pathlib import Path


async def html_to_pdf(html: str, out_path: Path) -> bool:
    """把 HTML 渲染为 A4 PDF。"""
    from playwright.async_api import async_playwright

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()

            # set_content 不加载外部资源，但字体由系统提供
            await page.set_content(html, wait_until="networkidle")

            # 等待字体就绪，否则中文可能渲染为方块
            try:
                await page.evaluate("document.fonts.ready")
            except Exception:
                pass
            await page.wait_for_timeout(300)

            out_path.parent.mkdir(parents=True, exist_ok=True)
            await page.pdf(
                path=str(out_path),
                format="A4",
                margin={"top": "12mm", "bottom": "12mm", "left": "12mm", "right": "12mm"},
                print_background=True,
                prefer_css_page_size=True,
            )
            await browser.close()
        return True
    except Exception as e:
        print(f"    ✗ PDF 生成失败: {type(e).__name__}: {e}")
        return False


async def convert_existing_html(limit: int | None = None) -> tuple[int, int]:
    """
    把已生成的条款单 HTML 批量转为 PDF。
    返回 (成功数, 失败数)
    """
    if not HTML_DIR.exists():
        return (0, 0)

    files = sorted(HTML_DIR.glob("*.html"))
    if limit:
        files = files[:limit]

    ok, fail = 0, 0
    for f in files:
        out = PDF_DIR / f"{f.stem}.pdf"
        html = f.read_text(encoding="utf-8")
        if await html_to_pdf(html, out):
            size_kb = out.stat().st_size / 1024
            print(f"    ✓ {out.name}  ({size_kb:.0f} KB)")
            ok += 1
        else:
            fail += 1
    return (ok, fail)


async def generate_from_opportunities(limit: int = 10) -> tuple[int, int]:
    """
    直接从扫描结果生成条款单 HTML + PDF（一步到位）。
    返回 (成功数, 失败数)
    """
    from .termsheet import build_termsheet_html

    scanner_file = BASE_DIR / "public" / "fcn_opportunities.json"
    if not scanner_file.exists():
        print("    未找到扫描结果，请先运行 options_scanner")
        return (0, 0)

    data = json.loads(scanner_file.read_text(encoding="utf-8"))
    opps = data.get("opportunities", [])[:limit]

    HTML_DIR.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)

    ok, fail = 0, 0
    for o in opps:
        code = f"{o['symbol']}-{o['expiry'].replace('-', '')}-{int(o['strike'])}PUT"
        html = build_termsheet_html(o)

        # 同时保存 HTML（便于浏览器直接查看/手动打印兜底）
        html_path = HTML_DIR / f"{code}.html"
        html_path.write_text(html, encoding="utf-8")

        pdf_path = PDF_DIR / f"{code}.pdf"
        if await html_to_pdf(html, pdf_path):
            size_kb = pdf_path.stat().st_size / 1024
            print(f"    ✓ {pdf_path.name}  ({size_kb:.0f} KB)")
            ok += 1
        else:
            fail += 1

    return (ok, fail)


async def main_async() -> None:
    ok_flag, msg = _ensure_playwright()
    if not ok_flag:
        print(f"✗ {msg}")
        sys.exit(1)

    print("=" * 60)
    print("条款单 PDF 生成（Chromium 打印）")
    print("=" * 60)

    ok, fail = await generate_from_opportunities(limit=10)

    print()
    print("=" * 60)
    print(f"成功 {ok} 份，失败 {fail} 份")
    print(f"输出目录: {PDF_DIR}")
    print("=" * 60)


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
