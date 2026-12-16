"""2026-12-16 발행분 정적 검증 (validate-new-tools.check 재사용 + 영문 페이지 검사)."""
import json
import re
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path
from html.parser import HTMLParser

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
mod = SourceFileLoader('vnt', str(HERE / 'validate-new-tools.py')).load_module()

SLUGS = sys.argv[1:] or ['national-pension', 'car-insurance']

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
EN_ROOT = ROOT.parent / 'neminiss.github.io'
EN_SLUG = 'etsy-fees'


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []
        self.links = []
        self.ids = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids[a['id']] = self.ids.get(a['id'], 0) + 1
        if tag == 'a' and 'href' in a:
            self.links.append(a['href'])
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        else:
            self.errors.append(f'태그 불일치: </{tag}>')
            if tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.stack.pop()
                if self.stack:
                    self.stack.pop()


def check_en():
    path = EN_ROOT / 'en' / 'tools' / EN_SLUG / 'index.html'
    html = path.read_text(encoding='utf-8')
    ck = P()
    ck.feed(html)
    ck.close()
    problems = list(ck.errors)
    if ck.stack:
        problems.append('닫히지 않은 태그: ' + ', '.join(ck.stack))
    dup = [k for k, v in ck.ids.items() if v > 1]
    if dup:
        problems.append('중복 id: ' + ', '.join(dup))

    url = f'https://neminiss.github.io/en/tools/{EN_SLUG}/'
    if f'<link rel="canonical" href="{url}">' not in html:
        problems.append('canonical 불일치')
    if f'<meta property="og:url" content="{url}">' not in html:
        problems.append('og:url 불일치')
    if 'pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6604601582737865' not in html:
        problems.append('애드센스 스크립트 없음')
    for need in ['/en/about.html', '/en/privacy.html', '/en/terms.html']:
        if f'href="{need}"' not in html:
            problems.append(f'공통 푸터 링크 없음: {need}')
    if f'src="calc.js"' not in html:
        problems.append('calc.js 로드 없음')

    faq_count = 0
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            data = json.loads(block)
        except json.JSONDecodeError as e:
            problems.append(f'JSON-LD 파싱 실패: {e}')
            continue
        graph = data.get('@graph', [])
        types = [g.get('@type') for g in graph]
        if 'WebApplication' not in types:
            problems.append('JSON-LD WebApplication 없음')
        if 'FAQPage' in types:
            faq = [g for g in graph if g.get('@type') == 'FAQPage'][0]
            faq_count = len(faq.get('mainEntity', []))
    if faq_count < 5:
        problems.append(f'JSON-LD FAQ {faq_count}개 (5개 이상 필요)')
    if html.count('<details>') < 5:
        problems.append('본문 FAQ 5개 미만')

    for href in ck.links:
        if href.startswith(('http', 'mailto:', '#', 'tel:')):
            continue
        clean = href.split('#')[0]
        if not clean:
            continue
        target = (EN_ROOT / clean.lstrip('/')).resolve()
        if target.is_dir():
            target = target / 'index.html'
        if not target.exists():
            problems.append(f'깨진 내부 링크: {href}')

    for href in ck.links:
        if href.startswith('#') and len(href) > 1 and href[1:] not in ck.ids:
            problems.append(f'없는 앵커: {href}')

    return {
        'slug': EN_SLUG,
        'bytes': len(html.encode()),
        'title': re.search(r'<title>(.*?)</title>', html, re.S).group(1).strip(),
        'faq_jsonld': faq_count,
        'faq_html': html.count('<details>'),
        'ids': len(ck.ids),
        'problems': problems,
    }


out = [mod.check(s) for s in SLUGS] + [check_en()]
for r in out:
    print(f"[{r['slug']}] {r['bytes']}bytes · FAQ {r['faq_html']} · id {r['ids']}")
    print('   ', r['title'])
    if r['problems']:
        for p in r['problems']:
            print('   ✗', p)
    else:
        print('    ✓ 문제 없음')
sys.exit(1 if any(r['problems'] for r in out) else 0)
