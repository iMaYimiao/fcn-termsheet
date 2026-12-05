# FCN 结构化票据条款单生成器

<img src="./assets/banner.svg" width="100%" alt="banner" />

![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white) ![License](https://img.shields.io/badge/license-MIT-2EA44F?style=flat-square) ![Zero Dependency](https://img.shields.io/badge/HTML-zero%20dependency-E87E28?style=flat-square) ![Build](https://img.shields.io/badge/build-none-lightgrey?style=flat-square)

> 把一张期权扫描结果，变成一份**客户能看懂、能直接发出去**的结构化票据条款单。
> 零依赖渲染 HTML，可选 Chromium 打印为 A4 PDF。

![条款单预览](examples/preview.png)

---

## 这是什么

卖 Put 本质上就是「卖保险」：收一笔权利金，承担接货义务。

但期权链上的数字（strike / delta / IV / OI）客户看不懂，从业者却要花 20 分钟手工做一份条款单。

这个工具把这一过程自动化：

```
扫描结果 JSON  →  fcn-termsheet  →  自包含 HTML 条款单  →  A4 PDF
```

**输出面向客户，不面向交易员**：不讲希腊字母，只讲四个数——接货折扣、年化票息、胜率、安全垫。并强制附带完整的风险揭示与免责声明。

### English

Turn an options scan result into a client-ready **FCN (Fixed Coupon Note) term sheet** — self-contained HTML, optional A4 PDF via headless Chromium. Zero heavy dependencies (no reportlab / weasyprint). Includes a full risk-disclosure section designed for compliance-sensitive distribution.

---

## 快速开始

```bash
# 1. 安装（HTML 渲染零依赖）
pip install -e .

# 2. 看看有哪些产品可渲染
fcn-termsheet list examples/fcn_opportunities.sample.json

# 3. 渲染一份
fcn-termsheet render examples/fcn_opportunities.sample.json CRCL-20261224-43PUT --out out/

# 4. 批量渲染前 10 份 + PDF
pip install -e ".[pdf]" && playwright install chromium
fcn-termsheet render-all examples/fcn_opportunities.sample.json --top 10 --out out/ --pdf
```

也可以不用安装，直接：

```bash
PYTHONPATH=src python3 -m fcn_termsheet.cli render examples/fcn_opportunities.sample.json CRCL-20261224-43PUT --out out/
```

---

## 输入数据格式

只需要一个 JSON，结构如下（完整示例见 `examples/fcn_opportunities.sample.json`）：

```jsonc
{
  "generated_at": "2026-12-05T05:35:48Z",
  "data_source": "tiger",
  "strategy": "csp",
  "opportunities": [
    {
      "symbol": "CRCL",
      "expiry": "2026-12-24",
      "dte": 19,
      "strike": 43,
      "spot": 44.7,
      "premium": 2.8,            // 每股权利金
      "iv": 0.9536,
      "hv30": 0.7175,
      "win_rate": 0.5324,        // 不被指派概率
      "capital_required": 4300,
      "annualized": 1.2509,
      "breakeven": 40.2,
      "strike_ratio": 0.962,
      "cost_ratio": 0.8993,
      "open_interest": 398,
      "spread_pct": 0.25,
      "risk_flags": ["跨宏观事件", "价差偏大"],
      "macro_events": ["CPI 通胀数据（11月 CPI）"],
      "cross_earnings": false
    }
  ]
}
```

字段缺失不会崩——会渲染为 `—`。最少只需要 `symbol / expiry / strike / spot / premium / dte / capital_required`。

---

## 条款单里有什么

| 区块 | 内容 | 设计意图 |
|---|---|---|
| 价格结构条 | 亏损 / 缓冲 / 安全 三段，标出接货成本、触发价、现价 | 一秒钟看懂「跌到多少开始亏」 |
| 核心条款 | 接货折扣、年化票息、期限（第一梯队，字号最大） | 客户最先问的三个数 |
| 定价与资金 | 接货成本、触发价、单张资金、本期实得、胜率、现价 | 钱的事说清楚 |
| 到期情景测算 | 上涨 10% / 等于触发价 / 等于接货成本 / 股价腰斩 | **故意用 −50% 而不是 −10%**，避免让客户误以为最惨只亏一点 |
| 风险评级 | 本金风险 / 流动性 / 事件风险 三档 | 用 HV、OI、财报与宏观日历自动判定 |
| 风险揭示 | 只写评级栏没说到的，避免重复 | 不重复即专业 |
| 免责声明 | 数学测算、非投资建议、非发行文件、IV 假设 | 合规底线 |

---

## 设计取舍（为什么这么写）

**1. 不引 reportlab / weasyprint。**
两者一个要 pango/cairo 系统库、一个要手工注册中文字体，装起来都劝退。改用「HTML + 浏览器打印」：中文开箱即用，样式所见即所得，跨平台零成本。

**2. PDF 不在请求路径里实时生成。**
Chromium 启动要 1–2 秒。批量预生成到磁盘，页面只读缓存；缓存必须比源数据新，否则重算——避免发出过期报价。

**3. 风险披露按「客户视角」排序，不按「合规清单」堆砌。**
最坏情景用「股价腰斩 −50%」而不是「跌 10%」：跌 10% 只亏几百美元，会让投资人误以为最惨就这么多。

**4. 免责声明写在最显眼处。**
本工具输出的是**数学测算结果**，不是投资建议、不是要约、不是产品发行文件。任何对外使用都必须保留该声明。

---

## 目录结构

```
fcn-termsheet/
├── src/fcn_termsheet/
│   ├── termsheet.py      # 核心：扫描结果 → 条款单 HTML（含完整模板与风险引擎）
│   ├── pdf_export.py     # Chromium 打印 PDF
│   └── cli.py            # 命令行：list / render / render-all
├── examples/
│   ├── fcn_opportunities.sample.json
│   ├── CRCL-20261224-43PUT.html   # 预渲染示例，浏览器直接打开
│   └── preview.png
└── tests/
```

---

## 测试

```bash
pip install -e .
python -m pytest tests/ -q
```

---

## 免责声明

本项目仅用于**研究与教育目的**。输出内容基于公开市场数据的数学测算，不构成任何投资建议、要约或要约邀请，亦不构成任何形式的产品发行文件。

期权与结构化产品交易存在重大风险，可能导致本金全部损失。任何将本工具用于对外展业的行为，由使用者自行承担全部合规与法律责任，并必须保留输出中的完整风险揭示与免责声明。

## License

MIT
