"""2026-12-15 발행분 정적 검증 (기존 validate-new-tools의 check() 재사용)."""
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

HERE = Path(__file__).resolve().parent
mod = SourceFileLoader('vnt', str(HERE / 'validate-new-tools.py')).load_module()

SLUGS = sys.argv[1:] or ['real-estate-fee', 'gift-tax']
out = [mod.check(s) for s in SLUGS]
for r in out:
    print(f"[{r['slug']}] {r['bytes']}bytes · FAQ {r['faq_html']} · id {r['ids']} · aff {r['aff_links']}")
    print('   ', r['title'])
    if r['problems']:
        for p in r['problems']:
            print('   ✗', p)
    else:
        print('    ✓ 문제 없음')
sys.exit(1 if any(r['problems'] for r in out) else 0)
