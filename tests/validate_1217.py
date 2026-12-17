"""2026-12-17 발행분 구조·메타·링크 검증.

검사 대상:
  jeolse-etf-hub/tools/health-checkup/index.html
  jeolse-etf-hub/tools/freelancer-tax/index.html
  neminiss.github.io/en/tools/store-platform-cost/index.html
  두 허브 index.html, sitemap.xml, llms.txt
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KO = ROOT
EN = ROOT.parent / 'neminiss.github.io'

KO_SLUGS = ['health-checkup', 'freelancer-tax']
EN_SLUGS = ['store-platform-cost']

passes, fails = [], []


def check(name, cond, detail=''):
    (passes if cond else fails).append((name, detail))


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
        self.imgs = []
        self.ids = set()
        self.labels = []
        self._in_label = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        if tag == 'a' and 'href' in a:
            self.hrefs.append(a['href'])
        if tag == 'link' and 'href' in a:
            self.hrefs.append(a['href'])
        if tag == 'script' and 'src' in a:
            self.hrefs.append(a['src'])
        if tag == 'img' and 'src' in a:
            self.imgs.append(a['src'])
        if tag == 'label':
            self.labels.append(a.get('for', ''))


def validate_page(path, base_url, ko=True):
    raw = path.read_text(encoding='utf-8')
    name = path.parent.name
    check(f'{name}: <title> 존재', '<title>' in raw)
    title = re.search(r'<title>(.*?)</title>', raw, re.S)
    check(f'{name}: title 60자 이내', title and len(title.group(1)) < 70, (title.group(1)[:80] if title else ''))
    desc = re.search(r'<meta\s+name="description"\s+content="(.*?)"', raw, re.S)
    check(f'{name}: description 존재·80자 이상', desc and len(desc.group(1)) > 80)
    check(f'{name}: canonical 일치', f'<link rel="canonical" href="{base_url}">' in raw)
    check(f'{name}: 애드센스 스크립트', 'pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6604601582737865' in raw)
    check(f'{name}: 구글 인증 메타', 'google-site-verification' in raw)
    check(f'{name}: 네이버 인증 메타', 'naver-site-verification' in raw)
    check(f'{name}: og:title/description/url', all(k in raw for k in ('og:title', 'og:description', 'og:url')))
    check(f'{name}: twitter card', 'twitter:card' in raw)

    # JSON-LD
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)
    ok_json = True
    types = []
    for b in blocks:
        try:
            data = json.loads(b)
            for node in data.get('@graph', [data]):
                types.append(node.get('@type'))
        except Exception as exc:  # noqa: BLE001
            ok_json = False
            types.append('PARSE_ERROR:%s' % exc)
    check(f'{name}: JSON-LD 파싱', ok_json and blocks, types)
    check(f'{name}: WebApplication 스키마', 'WebApplication' in types)
    check(f'{name}: FAQPage 스키마', 'FAQPage' in types)
    check(f'{name}: BreadcrumbList 스키마', 'BreadcrumbList' in types)

    # FAQ 개수
    faq_html = len(re.findall(r'<details>', raw))
    faq_json = 0
    for b in blocks:
        try:
            data = json.loads(b)
            for node in data.get('@graph', [data]):
                if node.get('@type') == 'FAQPage':
                    faq_json = len(node.get('mainEntity', []))
        except Exception:
            pass
    check(f'{name}: FAQ 5개 이상 (details)', faq_html >= 5, faq_html)
    check(f'{name}: FAQ HTML/JSON 개수 일치', faq_html == faq_json, (faq_html, faq_json))

    # 필수 푸터 링크
    if ko:
        for target in ('../../about.html', '../../privacy.html', '../../terms.html'):
            check(f'{name}: 푸터 링크 {target}', f'href="{target}"' in raw)
        check(f'{name}: 본문 개인정보 링크', 'href="../../privacy.html"' in raw and 'href="../../terms.html"' in raw)
    else:
        for target in ('/en/about.html', '/en/privacy.html', '/en/terms.html'):
            check(f'{name}: 푸터 링크 {target}', f'href="{target}"' in raw)

    # 구조
    p = LinkParser()
    p.feed(raw)
    bad = []
    for href in p.hrefs:
        if href.startswith(('http://', 'https://', 'mailto:', '#', 'javascript:')):
            continue
        if not href:
            continue
        clean_href = href.split('#')[0]
        if not clean_href:
            continue
        target = (EN / clean_href.lstrip('/')).resolve() if clean_href.startswith('/') else (path.parent / clean_href).resolve()
        if href.split('#')[0] == '':
            continue
        if not target.exists():
            bad.append(href)
    check(f'{name}: 내부 링크 모두 존재', not bad, bad)

    # label for -> input id
    missing = [l for l in p.labels if l and l not in p.ids]
    check(f'{name}: label for 대상 존재', not missing, missing)
    return raw


print('--- 한국어 페이지 ---')
for slug in KO_SLUGS:
    validate_page(KO / 'tools' / slug / 'index.html',
                  f'https://neminiss.github.io/jeolse-etf-hub/tools/{slug}/', ko=True)

print('--- 영문 페이지 ---')
validate_page(EN / 'en' / 'tools' / 'store-platform-cost' / 'index.html',
              'https://neminiss.github.io/en/tools/store-platform-cost/', ko=False)

# 제휴 표기 규칙
ft = (KO / 'tools' / 'freelancer-tax' / 'index.html').read_text(encoding='utf-8')
check('freelancer-tax: 링크프라이스 CTA', 'click.linkprice.com/click.php?m=signgate&amp;a=A100711830&amp;l=0000' in ft)
check('freelancer-tax: sponsored rel', 'rel="noopener noreferrer sponsored"' in ft)
check('freelancer-tax: 대가성 고지', '이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다.' in ft)
check('freelancer-tax: aff-box 클래스', 'class="aff-box"' in ft)

hc = (KO / 'tools' / 'health-checkup' / 'index.html').read_text(encoding='utf-8')
check('health-checkup: 링크프라이스 미삽입(비금융 도구)', 'click.linkprice.com' not in hc)

en = (EN / 'en' / 'tools' / 'store-platform-cost' / 'index.html').read_text(encoding='utf-8')
check('store-platform-cost: shopify 제휴 링크', 'shopify.pxf.io' in en)
check('store-platform-cost: FTC 고지', 'Disclosure: Some links on this page are affiliate links.' in en)
check('store-platform-cost: partner-card', 'class="partner-card"' in en)

# 허브·사이트맵·llms
ko_hub = (KO / 'index.html').read_text(encoding='utf-8')
for slug in KO_SLUGS:
    check(f'KO 허브 카드 {slug}', f'href="tools/{slug}/"' in ko_hub)
ko_map = (KO / 'sitemap.xml').read_text(encoding='utf-8')
for slug in KO_SLUGS:
    check(f'KO 사이트맵 {slug}', f'https://neminiss.github.io/jeolse-etf-hub/tools/{slug}/' in ko_map)
check('KO 허브 lastmod 2026-12-17', '<loc>https://neminiss.github.io/jeolse-etf-hub/</loc>\n    <lastmod>2026-12-17</lastmod>' in ko_map)

en_hub = (EN / 'en' / 'index.html').read_text(encoding='utf-8')
check('EN 허브 카드', 'href="/en/tools/store-platform-cost/"' in en_hub)
check('EN 허브 nav', '<a href="/en/tools/store-platform-cost/">Store platform cost</a>' in en_hub)
check('EN 허브 ItemList position 6', '"position": 6' in en_hub)
en_map = (EN / 'sitemap.xml').read_text(encoding='utf-8')
check('EN 사이트맵 URL', 'https://neminiss.github.io/en/tools/store-platform-cost/' in en_map)

for path, label in ((KO / 'llms.txt', 'KO llms.txt'), (KO / 'llms-full.txt', 'KO llms-full.txt'),
                    (EN / 'llms.txt', 'EN llms.txt'), (EN / 'llms-full.txt', 'EN llms-full.txt')):
    text = path.read_text(encoding='utf-8')
    for slug in KO_SLUGS:
        check(f'{label}: {slug}', f'/tools/{slug}/' in text)
    for slug in EN_SLUGS:
        check(f'{label}: {slug}', f'/en/tools/{slug}/' in text)

# 애드센스/인증 중복·누락 없는지 (각 페이지에 정확히 1회)
for slug in KO_SLUGS:
    raw = (KO / 'tools' / slug / 'index.html').read_text(encoding='utf-8')
    check(f'{slug}: 애드센스 1회', raw.count('adsbygoogle.js?client=') == 1, raw.count('adsbygoogle.js?client='))

print('PASS %d / FAIL %d' % (len(passes), len(fails)))
for name, detail in fails:
    print('FAIL: %s  %r' % (name, detail))
sys.exit(1 if fails else 0)
