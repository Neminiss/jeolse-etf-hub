"""2026-12-15 발행분 계산 로직 검증 (QuickJS + 가짜 DOM)."""
import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[1]


def load_script(slug):
    html = (ROOT / 'tools' / slug / 'index.html').read_text(encoding='utf-8')
    scripts = re.findall(r'<script(?![^>]*src=)[^>]*>(.*?)</script>', html, re.S)
    inline = [s for s in scripts if 'ld+json' not in s and len(s.strip()) > 200]
    if not inline:
        raise SystemExit('no inline script')
    return inline[-1]


def run(slug, values, checked, probe):
    stub = """
var __values = %s;
var __checked = %s;
var __store = {};
function __el(id) {
  if (!__store[id]) {
    __store[id] = {
      id: id,
      get value() { return __values[id] !== undefined ? String(__values[id]) : ''; },
      set value(v) { __values[id] = v; },
      get checked() { return !!__checked[id]; },
      set checked(v) { __checked[id] = v; },
      textContent: '', innerHTML: '',
      style: {},
      classList: { add: function(){}, remove: function(){}, toggle: function(){}, contains: function(){return false;} },
      addEventListener: function(){},
      setAttribute: function(){},
      getAttribute: function(){ return 'dark'; }
    };
  }
  return __store[id];
}
var document = {
  getElementById: function (id) { return __el(id); },
  querySelectorAll: function () { return []; },
  documentElement: __el('__root'),
  addEventListener: function(){}
};
var window = { print: function(){}, addEventListener: function(){} };
var localStorage = { getItem: function(){ return null; }, setItem: function(){} };
""" % (json.dumps(values), json.dumps(checked))
    ctx = quickjs.Context()
    ctx.eval(stub)
    ctx.eval(load_script(slug))
    return ctx.eval(probe)


def won(v):
    return f'{round(v):,}'


def check_real_estate():
    values = {'deal-type': 'sale', 'price': '70000', 'deposit': '30000', 'rent': '0',
              'houses': '1', 'region': 'yes', 'nego-rate': '', 'vat': 'true'}
    checked = {'small': True, 'temp2': False, 'vat': True}
    probe = """
JSON.stringify([
  window.REF_TOOL.brokerFee(700000000, 'sale', 0, true).total,
  window.REF_TOOL.brokerFee(700000000, 'sale', 0, true).ceiling,
  window.REF_TOOL.brokerFee(899990000, 'sale', 0, false).ceiling,
  window.REF_TOOL.brokerFee(900000000, 'sale', 0, false).ceiling,
  window.REF_TOOL.brokerFee(12000000, 'sale', 0, false).ceiling,
  window.REF_TOOL.brokerFee(190000000, 'sale', 0, false).ceiling,
  window.REF_TOOL.brokerFee(200000000, 'sale', 0, false).ceiling,
  window.REF_TOOL.leaseDealAmount(100000000, 500000),
  window.REF_TOOL.leaseDealAmount(10000000, 300000),
  window.REF_TOOL.acquisition(700000000, 1, true, false, true).rate,
  window.REF_TOOL.acquisition(700000000, 1, true, false, true).total,
  window.REF_TOOL.acquisition(700000000, 2, true, false, true).rate,
  window.REF_TOOL.acquisition(700000000, 2, false, false, true).rate,
  window.REF_TOOL.acquisition(700000000, 2, true, true, true).rate,
  window.REF_TOOL.acquisition(700000000, 3, false, false, true).rate,
  window.REF_TOOL.acquisition(700000000, 4, false, false, true).rate,
  window.REF_TOOL.acquisition(700000000, 2, true, false, false).total,
  document.getElementById('hero-value').textContent,
  document.getElementById('hero-sub').textContent
])
"""
    out = json.loads(run('real-estate-fee', values, checked, probe))
    results = [
        ('매매 7억 복비 합계(10%)', out[0], 3080000),
        ('매매 7억 상한', out[1], 2800000),
        ('8억9999 상한', out[2], 3599960),
        ('9억 상한', out[3], 4500000),
        ('1,200만 상한(한도 25만)', out[4], 72000),
        ('1.9억 상한(한도 80만)', out[5], 800000),
        ('2억 상한', out[6], 800000),
        ('월세 환산 1억+50만', out[7], 150000000),
        ('월세 환산 1천만+30만(<5천만)', out[8], 31000000),
    ]
    ok = True
    for label, got, want in results:
        good = abs(got - want) < 1
        ok = ok and good
        print(('  ✓ ' if good else '  ✗ ') + f'{label}: {won(got)} (기대 {won(want)})')
    approx = [
        ('1주택 7억 세율', out[9], 1 / 60),
        ('2주택 조정 8%', out[11], 0.08),
        ('2주택 비조정=표준', out[12], 1 / 60),
        ('일시적 2주택=표준', out[13], 1 / 60),
        ('3주택 비조정 8%', out[14], 0.08),
        ('4주택 12%', out[15], 0.12),
    ]
    for label, got, want in approx:
        good = abs(got - want) < 1e-9
        ok = ok and good
        print(('  ✓ ' if good else '  ✗ ') + f'{label}: {got:.6f} (기대 {want:.6f})')
    expect_total = 700000000 * (1 / 60)
    print(f'  · 1주택 7억 취득 관련 세금 합계: {won(out[10])}')
    print(f'  · 2주택 조정 농특세 포함 합계: {won(out[16])}')
    print(f'  · 화면 표시: {out[17]} / {out[18]}')
    if not out[17].startswith('15,913'):
        print('  ✗ 화면 총비용이 예상(1,591만원대: 농특세 0원 기준)과 다름')
        ok = False
    return ok


def check_gift():
    values = {'relation': 'ancestor', 'minor': 'no', 'gift': '50000', 'debt': '0',
              'marriage': '0', 'prior-gift': '0', 'prior-ded': '0',
              'prior-base': '0', 'prior-tax': '0'}
    checked = {'generation': False, 'file': True}
    probe = """
JSON.stringify([
  window.GIFT_TOOL.compute({relation:'ancestor',minor:false,generation:false,gift:500000000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).payable,
  window.GIFT_TOOL.compute({relation:'ancestor',minor:false,generation:false,gift:500000000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).calculated,
  window.GIFT_TOOL.compute({relation:'ancestor',minor:false,generation:false,gift:50000000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).payable,
  window.GIFT_TOOL.compute({relation:'ancestor',minor:false,generation:false,gift:50490000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).payable,
  window.GIFT_TOOL.compute({relation:'spouse',minor:false,generation:false,gift:700000000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).payable,
  window.GIFT_TOOL.compute({relation:'ancestor',minor:false,generation:true,gift:500000000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).payable,
  window.GIFT_TOOL.compute({relation:'ancestor',minor:true,generation:true,gift:2500000000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).skipRate,
  window.GIFT_TOOL.compute({relation:'spouse',minor:false,generation:false,gift:1000000000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).payable,
  window.GIFT_TOOL.compute({relation:'ancestor',minor:false,generation:false,gift:500000000,debt:0,marriageUsed:100000000,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:true}).payable,
  window.GIFT_TOOL.compute({relation:'ancestor',minor:false,generation:false,gift:500000000,debt:0,marriageUsed:0,priorGift:100000000,priorDeduction:50000000,priorTaxBase:50000000,priorTax:5000000,file:true}).payable,
  window.GIFT_TOOL.compute({relation:'ancestor',minor:false,generation:false,gift:500000000,debt:0,marriageUsed:0,priorGift:0,priorDeduction:0,priorTaxBase:0,priorTax:0,file:false}).payable,
  document.getElementById('hero-value').textContent,
  document.getElementById('hero-sub').textContent
])
"""
    out = json.loads(run('gift-tax', values, checked, probe))
    cases = [
        ('부모→성년자녀 5억 납부세액', out[0], 77600000),
        ('부모→성년자녀 5억 산출세액', out[1], 80000000),
        ('5천만원(공제 한도) 0원', out[2], 0),
        ('5,049만원 과세최저한 0원', out[3], 0),
        ('배우자 7억 납부세액', out[4], 9700000),
        ('세대생략 30% 5억', out[5], 100880000),
        ('배우자 10억 납부세액', out[7], 67900000),
        ('혼인공제 1억 적용 5억', out[8], 58200000),
        ('10년 합산(1억) 5억', out[9], 111550000),
        ('미신고 5억', out[10], 80000000),
    ]
    ok = True
    for label, got, want in cases:
        good = abs(got - want) < 1
        ok = ok and good
        print(('  ✓ ' if good else '  ✗ ') + f'{label}: {won(got)} (기대 {won(want)})')
    print(f'  · 미성년 25억 세대생략 할증률: {out[6]:.2f} (기대 0.40)')
    if abs(out[6] - 0.4) > 1e-9:
        print('  ✗ 미성년 20억 초과 세대생략 할증률이 40%가 아님')
        ok = False
    print(f'  · 화면 표시: {out[11]} / {out[12]}')
    if not out[11].startswith('77,600'):
        print('  ✗ 화면 납부세액이 7,760만원과 다름')
        ok = False
    return ok


if __name__ == '__main__':
    print('[real-estate-fee]')
    a = check_real_estate()
    print('[gift-tax]')
    b = check_gift()
    sys.exit(0 if (a and b) else 1)
