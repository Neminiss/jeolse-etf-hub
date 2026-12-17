"""2026-12-17 발행분 계산 로직 검증 (QuickJS + 가짜 DOM).

건강검진 대상 판정 16건, 프리랜서 3.3% vs 장부 세금 16건.
"""
import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[1]

DOM_STUB = """
var __v = {};
function __el(id) {
  if (!__v[id]) {
    __v[id] = { id: id, value: '', textContent: '', innerHTML: '', style: {}, checked: false,
      className: '',
      classList: { add: function(){}, remove: function(){}, toggle: function(){}, contains: function(){ return false; } },
      addEventListener: function(){}, setAttribute: function(){}, getAttribute: function(){ return '0'; } };
  }
  return __v[id];
}
var document = { getElementById: function(i){ return __el(i); }, documentElement: __el('__root'),
  addEventListener: function(){}, querySelectorAll: function(){ return []; } };
var window = {};
var localStorage = { getItem: function(){ return null; }, setItem: function(){} };
"""


def inline_script(path):
    html = path.read_text(encoding='utf-8')
    scripts = re.findall(r'<script(?![^>]*src=)[^>]*>(.*?)</script>', html, re.S)
    return [s for s in scripts if 'ld+json' not in s and len(s.strip()) > 200][-1]


def context(js):
    ctx = quickjs.Context()
    ctx.eval(DOM_STUB)
    ctx.eval(js)
    return ctx


passes = []
fails = []


def check(name, got, want, tol=0.0):
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) and isinstance(got, (int, float)) else got == want
    (passes if ok else fails).append((name, got, want))


def ev(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


# ---------- 건강검진 ----------
hc = context(inline_script(ROOT / 'tools' / 'health-checkup' / 'index.html'))
H = "window.HC_TOOL"

e1 = ev(hc, "%s.eligibility(1980,'sal')" % H)
check('HC 1980 사무직 = 대상', e1['target'], True)
check('HC 1980 만 나이', e1['age'], 46)

e2 = ev(hc, "%s.eligibility(1981,'sal')" % H)
check('HC 1981 사무직 = 미대상', e2['target'], False)
check('HC 1981 다음 대상 연도', e2['next'], 2027)

e3 = ev(hc, "%s.eligibility(1981,'nonsal')" % H)
check('HC 1981 비사무직 = 매년 대상', e3['target'], True)

e4 = ev(hc, "%s.eligibility(2010,'sal')" % H)
check('HC 2010년생 = 만 20세 미만 미대상', e4['target'], False)

e5 = ev(hc, "%s.eligibility(1980,'med')" % H)
check('HC 1980 의료급여 = 대상', e5['target'], True)

e6 = ev(hc, "%s.eligibility(1954,'med')" % H)
check('HC 1954 의료급여 = 생애전환기 안내', '생애전환기' in e6['reason'], True)

# 항목
names = lambda age, gender, kind: [r['name'] for r in ev(hc, "%s.itemsFor(%d,'%s','%s')" % (H, age, gender, kind)) if r['applies']]
i40m = ' '.join(names(40, 'm', 'sal'))
check('HC 40세 남 B형간염', 'B형간염' in i40m, True)
check('HC 40세 남 이상지질혈증', '이상지질혈증' in i40m, True)
check('HC 40세 남 치면세균막', '치면세균막' in i40m, True)
check('HC 40세 남 생활습관평가', '생활습관평가' in i40m, True)
check('HC 40세 남 폐기능 없음', '폐기능' in i40m, False)

i56m = ' '.join(names(56, 'm', 'sal'))
check('HC 56세 남 폐기능(2026 신설)', '폐기능' in i56m, True)
check('HC 56세 남 C형간염', 'C형간염' in i56m, True)

i54f = ' '.join(names(54, 'f', 'sal'))
check('HC 54세 여 골밀도', '골밀도' in i54f, True)
check('HC 54세 여 자궁경부암 아님(항목표)', '자궁경부암' in i54f, False)

i70 = ' '.join(names(70, 'f', 'sal'))
check('HC 70세 인지기능', '인지기능' in i70, True)
check('HC 70세 노인신체기능', '노인신체기능' in i70, True)
check('HC 70세 생활습관평가', '생활습관평가' in i70, True)

# 암검진
c45f = ev(hc, "%s.cancersFor(45,'f',true,false,false,false)" % H)
applied = [c['name'] for c in c45f if c['applies']]
check('HC 45세 여 암검진 종수', len(applied), 3)
check('HC 45세 여 위암 포함', '위암' in applied, True)
check('HC 45세 여 유방암 포함', '유방암' in applied, True)
check('HC 45세 여 대장암 미해당(50세 미만)', '대장암' in applied, False)
check('HC 위암 본인부담 10% = 6,000원', [c['est'] for c in c45f if c['name'] == '위암'][0], 6000)

c60m = ev(hc, "%s.cancersFor(60,'m',true,true,false,false)" % H)
applied60 = [c['name'] for c in c60m if c['applies']]
check('HC 60세 흡연남 암검진 종수', len(applied60), 3)
check('HC 60세 흡연남 폐암 포함', '폐암' in applied60, True)
check('HC 60세 흡연남 폐암 본인부담', [c['est'] for c in c60m if c['name'] == '폐암'][0], 10000)

c60low = ev(hc, "%s.cancersFor(60,'m',true,true,false,true)" % H)
check('HC 하위50% 폐암 본인부담 0원', [c['est'] for c in c60low if c['name'] == '폐암'][0], 0)

c56f = ev(hc, "%s.cancersFor(56,'f',false,false,false,false)" % H)
check('HC 홀수년생 격년 암검진 미해당', len([c for c in c56f if c['applies']]), 1)  # 대장암(매년)만

# ---------- 프리랜서 ----------
ft = context(inline_script(ROOT / 'tools' / 'freelancer-tax' / 'index.html'))
F = "window.FT_TOOL"

check('FT 단순경비율 대상 (직전 0원)', ev(ft, "%s.simpleEligible(30000000,0,false)" % F), True)
check('FT 단순경비율 배제 (직전 4,000만)', ev(ft, "%s.simpleEligible(30000000,40000000,false)" % F), False)
check('FT 단순경비율 배제 (수입 8,000만 신규)', ev(ft, "%s.simpleEligible(80000000,0,true)" % F), False)
check('FT 신규 단순 대상 (수입 5,000만)', ev(ft, "%s.simpleEligible(50000000,0,true)" % F), True)

check('FT 단순경비 4,000만까지 기본율', ev(ft, "%s.simpleExpense(30000000,64.1,49.7)" % F), 19230000, 1)
check('FT 단순경비 초과율 (5,000만)', ev(ft, "%s.simpleExpense(50000000,64.1,49.7)" % F), 30610000, 1)

check('FT 세율 6% 구간', ev(ft, "%s.taxRate(9270000)" % F), 556200, 1)
check('FT 세율 15% 구간', ev(ft, "%s.taxRate(19500000)" % F), 1665000, 1)
check('FT 세율 24% 구간', ev(ft, "%s.taxRate(60000000)" % F), 60000000 * 0.24 - 5760000, 1)
check('FT 세율 45% 구간', ev(ft, "%s.taxRate(1200000000)" % F), 1200000000 * 0.45 - 65940000, 1)

r = ev(ft, "%s.compute({income:30000000,job:'940909',prevIncome:0,isNew:false,expense:9000000,family:1,yellow:0,hasWage:false,bookkeeping:false,doubleEntry:false})" % F)
check('FT 경비율 소득금액 1,077만', r['a']['bizIncome'], 10770000, 1)
check('FT 경비율 결정세액 486,200', r['a']['decided'], 486200, 1)
check('FT 경비율 지방세 48,620', r['a']['local'], 48620, 1)
check('FT 장부 소득금액 2,100만', r['b']['bizIncome'], 21000000, 1)
check('FT 장부 결정세액 1,595,000', r['b']['decided'], 1595000, 1)
check('FT 3.3% 기납부 990,000', r['withheld'], 990000, 1)
check('FT 5월 환급 455,180', r['refundA'], 455180, 1)
check('FT 장부 5월 추납 764,500', r['refundB'], -764500, 1)

r2 = ev(ft, "%s.compute({income:60000000,job:'940909',prevIncome:50000000,isNew:false,expense:20000000,family:1,yellow:0,hasWage:false,bookkeeping:false,doubleEntry:false})" % F)
check('FT 기준경비율 적용', r2['simpleOk'], False)
check('FT 기준경비율 소득금액 49,560,000', r2['a']['bizIncome'], 49560000, 1)
check('FT 무기장가산세 발생', r2['noBookPenaltyBase'], True)
check('FT 장부가 유리 (60백만)', r2['refundB'] > r2['refundA'], True)

r3 = ev(ft, "%s.compute({income:30000000,job:'940909',prevIncome:0,isNew:true,expense:9000000,family:1,yellow:5000000,hasWage:false,bookkeeping:true,doubleEntry:true})" % F)
check('FT 노란우산 500만 소득공제 반영', r3['a']['deduction'], 1500000 + 5000000, 1)
check('FT 기장세액공제 반영 (B안)', r3['b']['credit'] > 70000, True)

print("PASS %d / FAIL %d" % (len(passes), len(fails)))
for name, got, want in fails:
    print("FAIL: %s  got=%r want=%r" % (name, got, want))
sys.exit(1 if fails else 0)
