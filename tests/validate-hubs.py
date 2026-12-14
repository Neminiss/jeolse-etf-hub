"""허브·루트 허브 링크·구조 검증."""
import sys
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
SLUGS = ['youth-policy-loan', 'dividend-etf-tax', 'early-repay']


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.errors, self.links, self.ids = [], [], [], {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.setdefault(a['id'], 0)
            self.ids[a['id']] += 1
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
            self.errors.append(f'태그 불일치 </{tag}>')
            if tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.stack.pop()
                self.stack.pop()


def check_html(path, base):
    ck = P()
    ck.feed(path.read_text(encoding='utf-8'))
    ck.close()
    problems = list(ck.errors)
    if ck.stack:
        problems.append('닫히지 않은 태그: ' + ', '.join(ck.stack))
    dup = [i for i, n in ck.ids.items() if n > 1]
    if dup:
        problems.append('중복 id: ' + ', '.join(dup))
    for href in ck.links:
        if href.startswith(('http', 'mailto:', '#', 'tel:')):
            continue
        clean = href.split('#')[0]
        if not clean:
            continue
        t = (path.parent / clean).resolve()
        if t.is_dir():
            t = t / 'index.html'
        if not t.exists():
            problems.append(f'깨진 링크: {href}')
    return problems


def main():
    problems = []
    hub = ROOT / 'index.html'
    problems += [f'hub: {p}' for p in check_html(hub, hub.parent)]
    hub_html = hub.read_text(encoding='utf-8')
    for s in SLUGS:
        if f'tools/{s}/' not in hub_html:
            problems.append(f'hub에 카드/링크 없음: {s}')

    root = ROOT.parent / 'neminiss.github.io' / 'index.html'
    problems += [f'root: {p}' for p in check_html(root, root.parent)]
    root_html = root.read_text(encoding='utf-8')
    for s in SLUGS:
        if f'https://neminiss.github.io/jeolse-etf-hub/tools/{s}/' not in root_html:
            problems.append(f'루트 허브 링크 없음: {s}')

    tree = ElementTree.parse(ROOT / 'sitemap.xml')
    ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    locs = [e.text.strip() for e in tree.findall('.//s:loc', ns)]
    for s in SLUGS:
        want = f'https://neminiss.github.io/jeolse-etf-hub/tools/{s}/'
        if want not in locs:
            problems.append(f'사이트맵 누락: {s}')
    if len(locs) != len(set(locs)):
        problems.append('사이트맵 중복 URL')

    print(f'사이트맵 URL {len(locs)}개')
    for p in problems:
        print(' ✗', p)
    if not problems:
        print(' ✓ 허브·루트 허브·사이트맵 문제 없음')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
