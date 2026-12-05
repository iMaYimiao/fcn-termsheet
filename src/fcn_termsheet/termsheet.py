"""
条款单导出 —— 生成可直接发给客户的 HTML / 打印为 PDF

设计考量：
· 不引入 reportlab/weasyprint 等重依赖（安装慢、体积大、平台兼容差）
· 生成自包含 HTML，浏览器 Ctrl+P 即可存 PDF，跨平台零成本
· 面向客户：不讲希腊字母，只讲期限/票息/胜率/安全垫/门槛
· 必须带完整风险揭示与免责声明（合规要求）
"""

from __future__ import annotations

import html
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = Path(os.environ.get("FCN_TERMSHEET_OUT", str(BASE_DIR / "output")))


def product_code(opp: dict[str, Any]) -> str:
    """把一条机会映射为产品代码，如 CRCL-20261224-43PUT。"""
    return f"{opp['symbol']}-{str(opp['expiry']).replace('-', '')}-{int(round(float(opp['strike'])))}PUT"


def _esc(v: Any) -> str:
    return html.escape(str(v))


def _pct(v: float | None, digits: int = 1) -> str:
    if v is None:
        return "—"
    return f"{v * 100:.{digits}f}%"


def _money(v: float | None, digits: int = 2) -> str:
    if v is None:
        return "—"
    return f"${v:,.{digits}f}"


def _discount(ratio: float | None) -> str:
    """折扣率转中文「折」：0.90 → 「9.0折」"""
    if ratio is None:
        return "—"
    return f"{ratio * 10:.1f}折"


_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>__CODE__ 条款单</title>
<style>
  @page { size: A4; margin: 12mm; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", -apple-system, sans-serif;
         color: #0C0A09; background: #FAFAF9; -webkit-font-smoothing: antialiased;
         font-size: 11px; line-height: 1.55; }
  .sheet { width: 186mm; margin: 0 auto; background: #fff; }

  .head { display: flex; justify-content: space-between; align-items: flex-start;
          gap: 12px; padding-bottom: 9px; border-bottom: 2px solid #E87E28; }
  .brand { font-size: 8.5px; letter-spacing: .2em; text-transform: uppercase;
           color: #E87E28; font-weight: 600; }
  h1 { font-size: 20px; font-weight: 600; margin: 3px 0 2px; }
  .code { font-size: 9.5px; color: #6A6460; letter-spacing: .03em; }
  .badge { padding: 4px 11px; border-radius: 100px; font-size: 8.5px; font-weight: 500;
           background: rgba(232,126,40,.09); color: #E87E28;
           border: 1px solid rgba(232,126,40,.28); white-space: nowrap; }


  h2 { font-size: 10px; font-weight: 600; color: #E87E28; letter-spacing: .14em;
       text-transform: uppercase; margin: 10px 0 5px; }

  .grid { display: grid; grid-template-columns: 1fr 1fr;
          border: 1px solid #E6E1D8; border-radius: 7px; overflow: hidden; }
  .grid.hero { grid-template-columns: repeat(3, 1fr); margin-bottom: 6px; }
  .grid.hero .item:nth-child(2n) { border-right: 1px solid #EDE9E1; }
  .grid.hero .item:nth-child(3n) { border-right: none; }
  .grid.hero .item:nth-last-child(-n+3) { border-bottom: none; }
  .v-hero { font-size: 18px; }
  .item { padding: 6px 12px; border-right: 1px solid #EDE9E1; border-bottom: 1px solid #EDE9E1; }
  .item:nth-child(2n) { border-right: none; }
  .item:nth-last-child(-n+2) { border-bottom: none; }
  .grid:not(.hero) .item:nth-child(2n) { border-right: none; }
  .k { display: block; font-size: 8.5px; color: #9A9490; letter-spacing: .06em;
       text-transform: uppercase; margin-bottom: 1px; }
  .v { display: block; font-size: 13.5px; font-weight: 600; font-variant-numeric: tabular-nums; }
  .v.gold { color: #E87E28; }
  .v small { font-size: 9.5px; font-weight: 400; color: #6A6460; margin-left: 3px; }

  .bar-wrap { position: relative; padding: 0 2px; }
  .bar-above { position: relative; height: 30px; margin-bottom: 2px; }
  .bar-below { position: relative; height: 30px; margin-top: 4px; }
  .ba-cell { position: absolute; bottom: 0; transform: translateX(-50%); text-align: center; }
  .bb-cell { position: absolute; top: 0; }
  .bb-right { transform: translateX(-100%); text-align: right; }
  .bc-k { font-size: 8.5px; color: #9A9490; white-space: nowrap; }
  .bc-v { font-size: 11.5px; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .link-row { position: relative; height: 11px; }
  .link { position: absolute; top: 0; transform: translateX(-50%);
          display: flex; flex-direction: column; align-items: center; }
  .ln { width: 1px; height: 6px; opacity: .5; }
  .ar { width: 0; height: 0; opacity: .8;
        border-left: 3.5px solid transparent; border-right: 3.5px solid transparent;
        border-top: 4.5px solid; }
  .bar { position: relative; height: 24px; background: #E6E1D8; border-radius: 6px; overflow: hidden; }
  .z-loss { position: absolute; left: 0; top: 0; bottom: 0; background: rgba(184,74,42,.20); }
  .z-gold { position: absolute; top: 0; bottom: 0; background: rgba(232,126,40,.45); }
  .z-safe { position: absolute; top: 0; bottom: 0; background: rgba(5,150,105,.28); }
  .z-names { position: absolute; inset: 0; display: flex; align-items: center;
             font-size: 8.5px; font-weight: 600; }
  .z-names span { text-align: center; }
  .n-loss { color: #b84a2a; } .n-gold { color: #8a5a1e; } .n-safe { color: #047857; }
  .mk { position: absolute; top: 0; bottom: 0; width: 2px; z-index: 2; }
  .mk-gold { background: #E87E28; } .mk-warn { background: #b84a2a; } .mk-safe { background: #059669; }

  table.sc { width: 100%; border-collapse: collapse; font-size: 10px; }
  .sc th { text-align: left; padding: 5px 9px; background: #FAFAF9; color: #9A9490;
           font-size: 8.5px; font-weight: 500; letter-spacing: .06em;
           border-bottom: 1px solid #E6E1D8; }
  .sc td { padding: 4px 9px; border-bottom: 1px solid #F2EFE9; font-variant-numeric: tabular-nums; }
  .sc tr:last-child td { border-bottom: none; }
  .sc .gold { color: #E87E28; font-weight: 600; }
  .sc .warn { color: #b84a2a; font-weight: 600; }
  .sc .px { color: #9A9490; font-size: 9px; margin-left: 3px; }

  .risk-cols { display: grid; grid-template-columns: 1fr 1.15fr; gap: 10px; margin-top: 10px; }
  .rating { border: 1px solid #E6E1D8; border-radius: 7px; overflow: hidden; }
  .rt { display: flex; align-items: baseline; gap: 7px; padding: 5px 10px;
        border-bottom: 1px solid #F2EFE9; }
  .rt:last-child { border-bottom: none; }
  .rt-k { font-size: 9px; color: #9A9490; min-width: 52px; }
  .rt-v { font-size: 10.5px; font-weight: 600; }
  .rt-n { font-size: 9px; color: #6A6460; flex: 1; }
  .lv-h { color: #b84a2a; } .lv-m { color: #E87E28; } .lv-l { color: #059669; }
  .risk { background: #FFF9F6; border: 1px solid rgba(184,74,42,.18);
          border-radius: 7px; padding: 8px 11px; }
  .risk ul { padding-left: 13px; }
  .risk li { font-size: 9.5px; color: #3A3632; line-height: 1.5; margin-bottom: 1px; }
  .risk li:last-child { margin-bottom: 0; }

  .disc { margin-top: 9px; padding: 7px 11px; background: #FAFAF9;
          border: 1px solid #EDE9E1; border-radius: 7px;
          font-size: 8.5px; color: #6A6460; line-height: 1.6; }
  .disc b { color: #3A3632; }
  .foot { margin-top: 7px; display: flex; justify-content: space-between;
          font-size: 8px; color: #9A9490; }

  .print-btn { display: block; margin: 16px auto; padding: 10px 28px; border: none;
               border-radius: 100px; background: #E87E28; color: #fff; font-size: 12px;
               font-weight: 500; cursor: pointer; }
  @media print {
    body { background: #fff; }
    .no-print { display: none !important; }
    h2 { break-after: avoid; page-break-after: avoid; }
    .grid, .bar-wrap, table.sc, .risk-cols, .disc { break-inside: avoid; page-break-inside: avoid; }
  }
</style>
</head>
<body>
<div class="sheet">
  <div class="head">
    <div>
      <div class="brand">Structured Note · Term Sheet</div>
      <h1>__SYMBOL__ 结构化票据</h1>
      <div class="code">__CODE__ ｜ 数据 __GENERATED__</div>
    </div>
    <div class="badge">仅供合格投资者</div>
  </div>

  <h2>价格结构</h2>
  <div class="bar-wrap">
    <div class="bar-above">
      <div class="ba-cell" style="left: __P2__%">
        <div class="bc-k">② 触发价</div>
        <div class="bc-v" style="color:#b84a2a">__STRIKE__</div>
      </div>
    </div>
    <div class="link-row">
      <div class="link" style="left: __P2__%">
        <div class="ln" style="background:#b84a2a"></div>
        <div class="ar" style="border-top-color:#b84a2a"></div>
      </div>
    </div>
    <div class="bar">
      <div class="z-loss" style="width: __P1__%"></div>
      <div class="z-gold" style="left: __P1__%; width: __GOLD__%"></div>
      <div class="z-safe" style="left: __P2__%; right: 0"></div>
      <div class="z-names">
        <span class="n-loss" style="width: __P1__%">亏损</span>
        <span class="n-gold" style="width: __GOLD__%">缓冲</span>
        <span class="n-safe" style="width: __GREEN__%">安全</span>
      </div>
      <div class="mk mk-gold" style="left: __P1__%"></div>
      <div class="mk mk-warn" style="left: calc(__P2__% - 1px)"></div>
      <div class="mk mk-safe" style="right: 0"></div>
    </div>
    <div class="link-row">
      <div class="link" style="left: __P1__%">
        <div class="ln" style="background:#E87E28"></div>
        <div class="ar" style="border-top-color:#E87E28"></div>
      </div>
      <div class="link" style="left: 100%">
        <div class="ln" style="background:#059669"></div>
        <div class="ar" style="border-top-color:#059669"></div>
      </div>
    </div>
    <div class="bar-below">
      <div class="bb-cell" style="left: __P1__%">
        <div class="bc-k">① 接货成本</div>
        <div class="bc-v" style="color:#E87E28">__BREAKEVEN__</div>
      </div>
      <div class="bb-cell bb-right" style="left: 100%">
        <div class="bc-k">③ 当前市价</div>
        <div class="bc-v" style="color:#059669">__SPOT__</div>
      </div>
    </div>
  </div>

  <h2>核心条款</h2>
  <!-- 第一梯队：投资人最先要的三个数，字号最大 -->
  <div class="grid hero">
    <div class="item"><span class="k">接货折扣</span><span class="v gold v-hero">__COST_DISCOUNT__</span></div>
    <div class="item"><span class="k">年化票息</span><span class="v gold v-hero">__ANNUALIZED__</span></div>
    <div class="item"><span class="k">期限（到期日）</span><span class="v v-hero">__DTE__ 天<small>__EXPIRY__</small></span></div>
  </div>

  <!-- 第二梯队：定价与资金 -->
  <div class="grid">
    <div class="item"><span class="k">接货成本（盈亏平衡）</span><span class="v gold">__BREAKEVEN__<small>__COST_DISCOUNT__</small></span></div>
    <div class="item"><span class="k">触发价（行权价）</span><span class="v">__STRIKE__<small>__STRIKE_DISC__</small></span></div>
    <div class="item"><span class="k">单张接货资金</span><span class="v">__CAPITAL0__</span></div>
    <div class="item"><span class="k">本期实得</span><span class="v gold">__PREMIUM_CASH__<small>+__PERIOD_RET__</small></span></div>
    <div class="item"><span class="k">胜率（不被指派）</span><span class="v gold">__WINRATE__</span></div>
    <div class="item"><span class="k">标的现价</span><span class="v">__SPOT__</span></div>
  </div>

  <h2>收益机制 · 到期情景测算</h2>
  <table class="sc">
    <thead>
      <tr>
        <th style="width:38%">到期股价</th>
        <th style="width:16%">是否接货</th>
        <th>投资者结果（每张 __SHARES__ 股）</th>
      </tr>
    </thead>
    <tbody>
__SCENARIO_ROWS__
    </tbody>
  </table>

  <div class="risk-cols">
    <div>
      <h2 style="margin-top:0">风险评级</h2>
      <div class="rating">
        <div class="rt"><span class="rt-k">本金风险</span><span class="rt-v __LV_P__">__RISK__</span><span class="rt-n">__RISK_NOTE__</span></div>
        <div class="rt"><span class="rt-k">流动性</span><span class="rt-v __LV_L__">__LIQ__</span><span class="rt-n">OI __OI__ · 价差 __SPREAD__</span></div>
        <div class="rt"><span class="rt-k">事件风险</span><span class="rt-v __LV_E__">__EVENT__</span><span class="rt-n">__EVENT_NOTE__</span></div>
      </div>
    </div>
    <div>
      <h2 style="margin-top:0">风险揭示</h2>
      <div class="risk">
        <ul>__RISK_ITEMS__</ul>
      </div>
    </div>
  </div>

  <div class="disc">
    <b>重要声明：</b>本条款单为基于公开市场数据的数学测算结果，<b>不构成任何投资建议、要约或要约邀请</b>，
    亦不构成任何形式的产品发行文件。收益率按<b>卖方最优买价（bid）</b>测算，偏保守；胜率等概率指标按隐含波动率（通常由中间价推导）测算，偏乐观。未扣除佣金、税费与滑点；
    年化收益率为单次收益按 365/DTE 线性折算，不代表可重复复制的实际回报。
    胜率与盈利概率均基于<b>隐含波动率（IV）</b>与 Black-Scholes 假设测算，并非历史波动率，实际结果可能显著偏离。
    期权及结构化产品交易存在重大风险，可能导致本金全部损失。投资者应在充分理解产品结构及风险后自主决策，
    并咨询持牌专业顾问。本文件仅向符合合格投资者标准的对象一对一提供。
  </div>

  <div class="foot">
    <span>生成时间 __GENERATED__</span>
    <span>数据源：公开市场行情（延迟约 15 分钟）</span>
  </div>
</div>

<button class="print-btn no-print" onclick="window.print()">打印 / 另存为 PDF</button>
</body>
</html>"""


def build_termsheet_html(opp: dict[str, Any], customer_name: str = "") -> str:
    """把扫描结果渲染为客户可读的条款单。"""
    symbol = opp.get("symbol", "")
    strike = opp.get("strike", 0)
    expiry = opp.get("expiry", "")
    dte = opp.get("dte", 0)
    annualized = opp.get("annualized", 0)
    win_rate = opp.get("win_rate", 0)
    pop = opp.get("pop", 0)
    breakeven = opp.get("breakeven", 0)
    capital = opp.get("capital_required", 0)
    otm = opp.get("otm_pct", 0)
    strike_ratio = opp.get("strike_ratio")
    cost_ratio = opp.get("cost_ratio")
    cost_discount = opp.get("cost_discount")

    spot = opp.get("spot", 0)

    # 与详情页同一口径：三段式（亏损 | 缓冲 | 安全）
    # 亏损区固定占位，表达"跌破接货成本后仍会继续跌"
    LOSS_PCT = 13.0
    _rest = 100.0 - LOSS_PCT
    _span = spot - breakeven
    _raw = ((strike - breakeven) / _span * _rest) if _span > 0 else _rest / 2
    gold_pct = min(_rest - 12, max(6.0, _raw))
    green_pct = 100.0 - LOSS_PCT - gold_pct
    p1 = LOSS_PCT
    p2 = LOSS_PCT + gold_pct
    ev = opp.get("expected_value", 0)
    iv = opp.get("iv", 0)
    hv = opp.get("hv30", 0)
    vrp = opp.get("vrp", 0)
    oi = opp.get("open_interest", 0)
    spread = opp.get("spread_pct", 0)
    flags = opp.get("risk_flags", [])
    earnings_note = opp.get("earnings_note", "")
    macro_events = opp.get("macro_events", [])

    code = f"{symbol}-{expiry.replace('-', '')}-{int(strike)}PUT"
    issue_date = datetime.now().date().isoformat()
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    # 风险提示列表
    # ── 到期情景测算：客户最关心「跌到某价我亏多少」 ──
    shares = 100
    premium = opp.get("premium", 0) or 0

    # ── 投资人视角金额 ──
    # 年化票息（121%）与 18 天实得（5.98%）是同一笔钱的两种说法，
    # 但客户拿到手的只有后者，必须同屏给出金额，不能只给年化。
    premium_cash = premium * shares                    # 实收权利金
    net_outlay = max(0.0, capital - premium_cash)      # 净投入（扣掉已收权利金）
    period_ret = (premium_cash / capital) if capital > 0 else 0.0  # 期间实际收益率
    worst_loss = capital                               # 最坏情况：标的归零，本金全损
    # 边界说明：到期价「等于」行权价时，卖 Put 通常按不接货处理（刚好 OTM 作废），
    # 因此标签写「正好等于触发价」而非「跌到触发价」，避免暗示会接货。
    # 最后一档刻意用「腰斩」而非「跌 10%」：
    # 跌 10% 只亏几百美元，会让投资人误以为最惨就这么多。
    # 用 -50% 呈现真实量级的亏损，才是诚实的风险披露。
    scenarios = [
        (spot * 1.10, "上涨 10%", ""),
        (strike, "正好等于触发价", ""),
        (breakeven, "正好等于接货成本", ""),
        (spot * 0.50, "股价腰斩（−50%）", ""),
    ]
    rows_html = []
    for px, label, _ in scenarios:
        if px >= strike:
            # 不接货：只拿票息
            pnl = premium * shares
            result = f'<span class="gold">+{_money(pnl, 0)}</span>'
            take = "不接货"
        else:
            take = "接货"
            # 接货后市值 − 接货成本
            pnl = (px - breakeven) * shares
            if pnl > 0.5:
                result = f'<span class="gold">+{_money(pnl, 0)}</span>'
            elif pnl < -0.5:
                result = f'<span class="warn">−{_money(abs(pnl), 0)}</span>'
            else:
                result = '<span>0（刚好不亏）</span>'
        rows_html.append(
            f'<tr><td>{label}<br><span style="color:#9A9490;font-size:11px">'
            f'{_money(px)}</span></td><td>{take}</td><td>{result}</td></tr>'
        )
    scenario_rows = "".join(rows_html)

    # ── 风险评级 ──
    hv_pct = (hv or 0) * 100
    if hv_pct >= 60:
        risk_level, risk_note = "高", f"历史波动 {hv_pct:.0f}%，单日大幅波动常见"
    elif hv_pct >= 35:
        risk_level, risk_note = "中高", f"历史波动 {hv_pct:.0f}%"
    else:
        risk_level, risk_note = "中", f"历史波动 {hv_pct:.0f}%，相对平稳"

    if oi >= 500:
        liq_level = "较好"
    elif oi >= 100:
        liq_level = "一般"
    else:
        liq_level = "偏弱"

    if opp.get("cross_earnings"):
        event_level = "高"
        event_note = "到期跨越财报，财报后股价可能大幅跳空"
    elif opp.get("macro_events"):
        event_level = "中"
        event_note = "到期跨越宏观事件"
    else:
        event_level = "低"
        event_note = "到期前无重大已知事件"

    # 等级配色：高=红，中/中高=金，低/较好=绿
    lv_principal = {"高": "lv-h", "中高": "lv-m", "中": "lv-m"}.get(risk_level, "lv-l")
    lv_liq = {"偏弱": "lv-h", "一般": "lv-m", "较好": "lv-l"}.get(liq_level, "lv-m")
    lv_event = {"高": "lv-h", "中": "lv-m", "低": "lv-l"}.get(event_level, "lv-m")

    # 风险条目：只写「评级栏没说到的」，避免同一件事讲两遍
    # （流动性/OI/价差已在右侧评级栏，这里不再重复）
    risk_items = []
    # 「是否跨事件」由右侧评级栏负责；此处只讲「跨了会怎样」，避免同一事实说两遍
    if "跨财报" in flags:
        risk_items.append("财报公布后股价可能大幅跳空，届时胜率估算不再可靠。")
    if "跨宏观事件" in flags and macro_events:
        risk_items.append("宏观事件前后市场波动通常放大，可能加剧到期日价格偏离。")
    if "价差偏大" in flags or "流动性偏弱" in flags:
        risk_items.append("平仓时可能面临流动性不足，实际成交价或显著劣于报价。")
    if vrp <= 0:
        risk_items.append("IV 不高于 HV，卖出该期权未获得波动率溢价。")
    risk_items.append("到期若跌破触发价，须按触发价买入标的，可能产生显著浮亏。")
    risk_items.append("卖方理论最大亏损可能远超所收权利金：标的归零即本金全损。")

    customer_line = f"<div class='meta-item'><span class='meta-label'>客户</span><span class='meta-value'>{_esc(customer_name)}</span></div>" if customer_name else ""


    tpl = _TEMPLATE
    repl = {
        "__SYMBOL__": _esc(symbol),
        "__CODE__": _esc(code),
        "__GENERATED__": _esc(generated),
        "__SPOT__": _money(spot),
        "__STRIKE__": _money(strike),
        "__BREAKEVEN__": _money(breakeven),
        "__ANNUALIZED__": _pct(annualized),
        "__WINRATE__": _pct(win_rate, 1),
        "__WINRATE0__": _pct(win_rate, 0),
        "__POP__": _pct(pop, 1),
        "__CAPITAL0__": _money(capital, 0),
        "__STRIKE_DISC__": _discount(strike_ratio),
        "__COST_DISCOUNT__": _discount(cost_ratio),
        "__DTE__": str(dte),
        "__EXPIRY__": _esc(expiry),
        "__P1__": f"{p1:.1f}",
        "__P2__": f"{p2:.1f}",
        "__GOLD__": f"{gold_pct:.1f}",
        "__GREEN__": f"{green_pct:.1f}",
        "__SHARES__": str(shares),
        "__SCENARIO_ROWS__": scenario_rows,
        "__RISK__": _esc(risk_level),
        "__RISK_NOTE__": _esc(risk_note),
        "__LIQ__": _esc(liq_level),
        "__OI__": f"{oi:,}",
        "__SPREAD__": _pct(spread),
        "__EVENT__": _esc(event_level),
        "__EVENT_NOTE__": _esc(event_note),
        "__LV_P__": lv_principal,
        "__LV_L__": lv_liq,
        "__LV_E__": lv_event,
        "__RISK_ITEMS__": "".join(f"<li>{r}</li>" for r in risk_items),
        "__PREMIUM_CASH__": _money(premium_cash, 0),
        "__NET_OUTLAY__": _money(net_outlay, 0),
        "__PERIOD_RET__": _pct(period_ret, 2),
    }
    for k, v in repl.items():
        tpl = tpl.replace(k, v)
    return tpl



def export_top_termsheets(top_n: int = 10) -> list[Path]:
    """为扫描结果 Top N 批量生成条款单。"""
    scanner_file = BASE_DIR / "public" / "fcn_opportunities.json"
    if not scanner_file.exists():
        return []

    data = json.loads(scanner_file.read_text(encoding="utf-8"))
    opps = data.get("opportunities", [])[:top_n]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for o in opps:
        code = product_code(o)
        p = OUT_DIR / f"{code}.html"
        p.write_text(build_termsheet_html(o), encoding="utf-8")
        paths.append(p)
    return paths


if __name__ == "__main__":
    from .cli import main

    main()
