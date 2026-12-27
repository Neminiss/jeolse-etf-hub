"""새 도구 페이지 3종 정적 검증 (구조·메타·링크·JSON-LD·필수 요소)."""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUGS = ['youth-policy-loan', 'dividend-etf-tax', 'early-repay']
NO_AFFILIATE_SLUGS = {
    'real-estate-fee', 'gift-tax', 'national-pension', 'car-insurance', 'freelancer-tax',
    'dividend-etf-tax', 'severance-pay', 'lease-deposit-return', 'unemployment-benefit',
    'housing-capital-gains', 'comprehensive-real-estate-tax', 'health-insurance-fee',
    'ria-account', 'pension-saving-irp', 'year-end-tax', 'salary-net',
}
BASE = 'https://neminiss.github.io/jeolse-etf-hub/tools/'

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class Checker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []
        self.ids = {}
        self.links = []
        self.metas = {}
        self.title = ''
        self.in_title = False
        self.scripts = []
        self.in_script = None
        self.jsonld = []
        self.aff_links = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.setdefault(a['id'], []).append(tag)
        if tag == 'a' and 'href' in a:
            rel = a.get('rel', '')
            if 'sponsored' in rel:
                self.aff_links.append(a)
            self.links.append(a['href'])
        if tag == 'meta':
            key = a.get('name') or a.get('property')
            if key:
                self.metas[key] = a.get('content', '')
        if tag == 'title':
            self.in_title = True
        if tag == 'script':
            self.in_script = {'type': a.get('type', ''), 'src': a.get('src', ''), 'body': ''}
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag == 'title':
            self.in_title = False
        if tag == 'script' and self.in_script is not None:
            if self.in_script['type'] == 'application/ld+json':
                self.jsonld.append(self.in_script['body'])
            self.scripts.append(self.in_script)
            self.in_script = None
        if not self.stack:
            self.errors.append(f'닫는 태그 초과: </{tag}>')
            return
        if self.stack[-1] == tag:
            self.stack.pop()
        else:
            self.errors.append(f'태그 불일치: 열림 {self.stack[-1]} / 닫힘 {tag}')
            if tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.stack.pop()
                if self.stack:
                    self.stack.pop()

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.in_script is not None:
            self.in_script['body'] += data
        else:
            self.text.append(data)


def check(slug):
    path = ROOT / 'tools' / slug / 'index.html'
    html = path.read_text(encoding='utf-8')
    ck = Checker()
    ck.feed(html)
    ck.close()
    problems = list(ck.errors)
    if ck.stack:
        problems.append('닫히지 않은 태그: ' + ', '.join(ck.stack))

    for i, tags in ck.ids.items():
        if len(tags) > 1:
            problems.append(f'중복 id: {i}')
    for i in re.findall(r'getElementById\(\'([^\']+)\'\)', html):
        if i not in ck.ids:
            problems.append(f'스크립트가 찾는 id 없음: {i}')

    # 필수 메타
    if ck.metas.get('google-site-verification') != 'XfvHaJxNZcREldI3PkQn62riEyf6R8m-e4HqP0IkO_E':
        problems.append('구글 인증 메타 오류')
    if ck.metas.get('naver-site-verification') != '15b913ea343f12f6e1e8546480979067b84833e9':
        problems.append('네이버 인증 메타 오류')
    canonical = re.search(r'<link rel="canonical" href="([^"]+)"', html)
    if not canonical or canonical.group(1) != BASE + slug + '/':
        problems.append('canonical 불일치')
    if ck.metas.get('og:url') != BASE + slug + '/':
        problems.append('og:url 불일치')
    if 'pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6604601582737865' not in html:
        problems.append('애드센스 스크립트 없음')
    if 'data-ad-slot="top"' not in html or 'data-ad-slot="bottom"' not in html:
        problems.append('광고 슬롯 누락')
    if slug in NO_AFFILIATE_SLUGS:
        # 2026-12-27 애드센스 정비: 대출·신용·본인인증과 무관한 계산기에서는 링크프라이스 배너를 제거했다.
        if 'click.linkprice.com' in html:
            problems.append('관련성 낮은 제휴 링크가 남아 있음')
        if '이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다.' in html:
            problems.append('제휴 고지 문구가 남아 있음')
    else:
        if '이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다.' not in html:
            problems.append('제휴 대가성 문구 누락')
        if len(ck.aff_links) < 1:
            problems.append('제휴 링크 없음')
        for l in ck.aff_links:
            if l.get('target') != '_blank' or 'noopener' not in l.get('rel', '') or 'sponsored' not in l.get('rel', ''):
                problems.append('제휴 링크 rel/target 오류')
        for l in ck.aff_links:
            if 'click.linkprice.com' not in l.get('href', ''):
                problems.append('링크프라이스 링크 형식 오류')
            if 'a=A100711830' not in l.get('href', ''):
                problems.append('어필리에이트 코드 누락')
    for need in ['../../about.html', '../../privacy.html', '../../terms.html']:
        if f'href="{need}"' not in html:
            problems.append(f'약관 링크 없음: {need}')

    # JSON-LD
    if not ck.jsonld:
        problems.append('JSON-LD 없음')
    faq_count = 0
    for block in ck.jsonld:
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

    # 내부 링크 실제 존재
    for href in ck.links:
        if href.startswith(('http', 'mailto:', '#', 'tel:')):
            continue
        clean = href.split('#')[0]
        if not clean:
            continue
        target = (path.parent / clean).resolve()
        if target.is_dir():
            target = target / 'index.html'
        if not target.exists():
            problems.append(f'깨진 내부 링크: {href}')

    # 앵커 링크
    for href in ck.links:
        if href.startswith('#') and len(href) > 1:
            if href[1:] not in ck.ids:
                problems.append(f'없는 앵커: {href}')

    return {
        'slug': slug,
        'bytes': len(html.encode()),
        'title': ck.title.strip(),
        'faq_jsonld': faq_count,
        'faq_html': html.count('<details>'),
        'ids': len(ck.ids),
        'aff_links': len(ck.aff_links),
        'problems': problems,
    }


if __name__ == '__main__':
    out = [check(s) for s in SLUGS]
    for r in out:
        print(f"[{r['slug']}] {r['bytes']}bytes · FAQ {r['faq_html']} · id {r['ids']} · aff {r['aff_links']}")
        print('   ', r['title'])
        if r['problems']:
            for p in r['problems']:
                print('   ✗', p)
        else:
            print('    ✓ 문제 없음')
    sys.exit(1 if any(r['problems'] for r in out) else 0)
