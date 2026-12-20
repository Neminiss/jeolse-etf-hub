#!/usr/bin/env python3
"""2026-12-21 EN capital-gains-tax JS 계산 검증 (QuickJS)."""
import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[2]  # deploy/
PAGE = ROOT / "neminiss.github.io" / "en" / "tools" / "capital-gains-tax" / "index.html"

DOM = r"""
var __store = {};
function __el(id) {
  if (!__store[id]) {
    __store[id] = {
      id: id, value: '', textContent: '', innerHTML: '', style: {}, className: '',
      addEventListener: function(){}, setAttribute: function(){}, getAttribute: function(){ return null; }
    };
  }
  return __store[id];
}
var document = { getElementById: function (id) { return __el(id); }, documentElement: __el('__root'), addEventListener: function(){} };
var window = { print: function(){}, addEventListener: function(){} };
"""


def load_script(path: Path) -> str:
    html = path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S)
    inline = [s for s in scripts if "ld+json" not in s and len(s.strip()) > 500]
    if not inline:
        raise SystemExit("no inline script")
    return inline[-1]


ctx = quickjs.Context()
ctx.eval(DOM)
ctx.eval(load_script(PAGE))

passed, failed = [], []


def check(name, got, want, tol=0.01):
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) and isinstance(got, (int, float)) else got == want
    (passed if ok else failed).append((name, got, want))


def run(year, filing, ordinary, lt, st, state_pct="0"):
    expr = json.dumps({"year": year, "filing": filing, "ordinary": ordinary, "lt": lt, "st": st, "stateRate": float(state_pct) / 100})
    return ctx.eval(f"JSON.stringify(window.CAPITAL_GAINS_TOOL.compute({expr}))")


def comp(**kw):
    return json.loads(run(**kw))

# 1. default: 60k ordinary, 20k LT, single 2026, no state
r = comp(year=2026, filing="single", ordinary=60000, lt=20000, st=0)
check("default taxable", r["taxable"], 63900)
check("default ordinaryTaxable", r["ordinaryTaxable"], 43900)
check("default zero slice", r["zeroSlice"], 5550)
check("default 15% slice", r["fifteenSlice"], 14450)
check("default 20% slice", r["twentySlice"], 0)
check("default ltcgTax", r["ltcgTax"], 5550 * 0 + 14450 * 0.15)
check("default niit", r["niit"], 0)
check("default gainTax", r["gainTax"], 2167.5)
check("default effRate", r["effectiveRate"], 2167.5 / 20000)
check("default headroom", r["headroom"], 5550)
check("default shortAlt (20k ST)", r["shortAltTax"], (12400 * 0.10 + (50400 - 12400) * 0.12 + (63900 - 50400) * 0.22) - (12400 * 0.10 + (43900 - 12400) * 0.12))
check("default shortAlt diff", r["shortAltDiff"], 3750 - 2167.5)

# 2. low income: all 0%
r = comp(year=2026, filing="single", ordinary=30000, lt=20000, st=0)
check("low ordinaryTaxable", r["ordinaryTaxable"], 13900)
check("low zero slice", r["zeroSlice"], 20000)
check("low ltcgTax", r["ltcgTax"], 0)
check("low gainTax", r["gainTax"], 0)

# 3. high income: 20% + NIIT + state
r = comp(year=2026, filing="single", ordinary=500000, lt=100000, st=0, state_pct="5")
check("high ordinaryTaxable", r["ordinaryTaxable"], 483900)
check("high zero", r["zeroSlice"], 0)
check("high fifteen", r["fifteenSlice"], 545500 - 483900)
check("high twenty", r["twentySlice"], 100000 - (545500 - 483900))
check("high ltcgTax", r["ltcgTax"], (545500 - 483900) * 0.15 + (100000 - (545500 - 483900)) * 0.20)
check("high niit base", r["niitBase"], 100000)
check("high niit", r["niit"], 3800)
check("high stateTax", r["stateTax"], 5000)

# 4. MFJ 2027 thresholds
r = comp(year=2027, filing="mfj", ordinary=90000, lt=30000, st=0)
# taxable 120000-33200=86800; ordinaryTaxable 90000-33200=56800; 0% to 102100 -> 30000 all zero
check("mfj 2027 zero slice", r["zeroSlice"], 30000)
check("mfj 2027 ltcgTax", r["ltcgTax"], 0)

# 5. short-term gain uses ordinary brackets & 0% room
r = comp(year=2026, filing="single", ordinary=30000, lt=10000, st=10000)
# agi=50000; std 16100; taxable 33900; ordinaryTaxable=30000+10000-16100=23900
check("st ordinaryTaxable", r["ordinaryTaxable"], 23900)
check("st ordinary tax", r["ordinaryTax"], 12400 * 0.10 + (23900 - 12400) * 0.12)
check("st base ordinary tax", r["baseOrdinaryTax"], 12400 * 0.10 + (13900 - 12400) * 0.12)
check("st shortTermTax", r["shortTermTax"], (23900 - 13900) * 0.12)
check("st zero slice (LT 10000 under 49450-23900=25550)", r["zeroSlice"], 10000)
check("st ltcgTax", r["ltcgTax"], 0)

# 6. NIIT partial: ordinary 180000 + LT 30000 → AGI 210000 → over 200000 by 10000 → NIIT 380
r = comp(year=2026, filing="single", ordinary=180000, lt=30000, st=0)
check("niit partial base", r["niitBase"], 10000)
check("niit partial", r["niit"], 380)

# 7. MFS 2027 15% ceiling 316800
r = comp(year=2027, filing="mfs", ordinary=300000, lt=50000, st=0)
# taxable 350000-16600=333400; ordinaryTaxable 283400; 15% to 316800 -> 33400 at 15%, rest 16600 at 20%
check("mfs 15 slice", r["fifteenSlice"], 316800 - 283400)
check("mfs 20 slice", r["twentySlice"], 50000 - (316800 - 283400))

# 8. HoH 2026 zero ceiling 66200
r = comp(year=2026, filing="hoh", ordinary=70000, lt=10000, st=0)
# ordinaryTaxable 70000-24150=45850; zero room 66200-45850=20350 -> all 10000 at 0%
check("hoh zero slice", r["zeroSlice"], 10000)

# 9. no gain
r = comp(year=2026, filing="single", ordinary=60000, lt=0, st=0)
check("no gain tax", r["gainTax"], 0)
check("no gain eff", r["effectiveRate"], 0)

# 10. state rate applies to gains only
r = comp(year=2026, filing="single", ordinary=60000, lt=20000, st=0, state_pct="3.07")
check("state 3.07%", r["stateTax"], 20000 * 0.0307)

print(f"PASS {len(passed)} / FAIL {len(failed)}")
for name, got, want in failed:
    print("FAIL", name, got, "!=", want)
sys.exit(1 if failed else 0)
