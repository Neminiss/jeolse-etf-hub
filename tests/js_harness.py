"""JS 계산 로직 검증 하네스 (QuickJS + 가짜 DOM)."""
import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[1]

VALUES = {
    'myIncome': '5500', 'spouseIncome': '0', 'netAsset': '25000',
    'housePrice': '45000', 'jeonseDeposit': '25000',
    'termYears': '30', 'rentYears': '2', 'preferRate': '0',
}

DOM_STUB = """
var __values = %s;
var __store = {};
function __el(id) {
  if (!__store[id]) {
    __store[id] = {
      id: id,
      get value() { return __values[id] !== undefined ? String(__values[id]) : ''; },
      set value(v) { __values[id] = v; },
      textContent: '',
      innerHTML: '',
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
  documentElement: __el('__root'),
  addEventListener: function(){}
};
var window = { print: function(){}, addEventListener: function(){} };
var localStorage = { getItem: function(){ return null; }, setItem: function(){} };
""" % json.dumps(VALUES)


def load(page_slug):
    html = (ROOT / 'tools' / page_slug / 'index.html').read_text(encoding='utf-8')
    scripts = re.findall(r'<script(?![^>]*src=)[^>]*>(.*?)</script>', html, re.S)
    inline = [s for s in scripts if 'ld+json' not in s and len(s.strip()) > 200]
    if not inline:
        raise SystemExit('no inline script found')
    return inline[-1]


def run(page_slug, probe):
    ctx = quickjs.Context()
    ctx.eval(DOM_STUB)
    ctx.eval(load(page_slug))
    return ctx.eval(probe)


if __name__ == '__main__':
    print(run(sys.argv[1], sys.argv[2]))
