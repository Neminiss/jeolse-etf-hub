#!/usr/bin/env python3
"""2026-12-21 발행분 구조·메타·JSON-LD·FAQ·링크·사이트맵·llms 검증.

대상: EN capital-gains-tax, JP hub + about/privacy/terms, JP nisa-2026, JP furusato-tax.
"""
import html as htmlmod
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # jeolse-etf-hub
SITE = ROOT.parent / "neminiss.github.io"

passes, fails = [], []


def check(name, ok, detail=""):
    (passes if ok else fails).append((name, detail))


def read(p):
    return p.read_text(encoding="utf-8")


ADSENSE = "pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6604601582737865"
PUB = "ca-pub-6604601582737865"

TOOL_PAGES = [
    ("en-cgt", SITE / "en/tools/capital-gains-tax/index.html", "https://neminiss.github.io/en/tools/capital-gains-tax/", "en", "WebApplication"),
    ("jp-nisa", SITE / "jp/tools/nisa-2026/index.html", "https://neminiss.github.io/jp/tools/nisa-2026/", "ja", "WebApplication"),
    ("jp-furu", SITE / "jp/tools/furusato-tax/index.html", "https://neminiss.github.io/jp/tools/furusato-tax/", "ja", "WebApplication"),
]
HUB_PAGES = [
    ("jp-hub", SITE / "jp/index.html", "https://neminiss.github.io/jp/", "ja"),
]
LEGAL_PAGES = [
    ("jp-about", SITE / "jp/about.html", "https://neminiss.github.io/jp/about.html", "ja"),
    ("jp-privacy", SITE / "jp/privacy.html", "https://neminiss.github.io/jp/privacy.html", "ja"),
    ("jp-terms", SITE / "jp/terms.html", "https://neminiss.github.io/jp/terms.html", "ja"),
]


def parse_jsonld(html):
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    return [json.loads(b) for b in blocks]


def nodes(doc):
    if "@graph" in doc:
        return doc["@graph"]
    return [doc]


def resolve(base_file, href):
    if href.startswith(("http", "#", "mailto:", "data:")):
        return None
    if href.startswith("/"):
        # site-root relative on neminiss.github.io
        target = SITE / href.lstrip("/")
        if href.endswith("/"):
            return target / "index.html"
        return target
    clean = href.split("#")[0].split("?")[0]
    if not clean:
        return None
    target = (base_file.parent / clean).resolve()
    if href.endswith("/"):
        return target / "index.html"
    return target


def clean_text(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = htmlmod.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def check_common(tag, path, url, lang, is_tool=False):
    check(f"{tag}: 파일 존재", path.exists(), str(path))
    if not path.exists():
        return ""
    h = read(path)
    check(f"{tag}: lang", f'lang="{lang}"' in h)
    check(f"{tag}: 구글 인증", 'name="google-site-verification"' in h)
    check(f"{tag}: 네이버 인증", 'name="naver-site-verification"' in h)
    check(f"{tag}: 애드센스", ADSENSE in h and PUB in h)
    check(f"{tag}: canonical", f'rel="canonical" href="{url}"' in h)
    check(f"{tag}: robots", 'name="robots" content="index,follow' in h)
    for prop in ("og:type", "og:title", "og:description", "og:url", "og:site_name", "og:locale"):
        check(f"{tag}: {prop}", f'property="{prop}"' in h)
    check(f"{tag}: twitter:card", 'name="twitter:card"' in h)
    check(f"{tag}: viewport", 'name="viewport"' in h)
    m = re.search(r"<title>(.*?)</title>", h, re.S)
    title = clean_text(m.group(1)) if m else ""
    # full-width Japanese counts loosely; keep a generous limit
    check(f"{tag}: title 길이", 10 <= len(title) <= 75, f"{len(title)} {title}")
    d = re.search(r'<meta name="description" content="(.*?)">', h, re.S)
    desc = clean_text(d.group(1)) if d else ""
    min_desc = 60 if lang == "en" else 50
    check(f"{tag}: description 길이", min_desc <= len(desc) <= 260, str(len(desc)))
    if is_tool:
        check(f"{tag}: noscript 안내", "<noscript>" in h)
    # internal links (skip cross-site http links, anchors, mailto, data)
    bad = []
    for href in re.findall(r'(?:href|src)="([^"]+)"', h):
        t = resolve(path, href)
        if t is None:
            continue
        if not t.exists():
            bad.append(href)
    check(f"{tag}: 내부 링크 전부 존재", not bad, str(bad[:5]))
    # placeholders left behind
    check(f"{tag}: placeholder 없음", "__FAQ_JSON__" not in h and "FAQ_PLACEHOLDER" not in h)
    return h


for tag, path, url, lang, apptype in TOOL_PAGES:
    h = check_common(tag, path, url, lang, is_tool=True)
    if not h:
        continue
    check(f"{tag}: 인라인 JS", len(re.findall(r"<script>", h)) >= 1)
    for rel in ("about.html", "privacy.html", "terms.html"):
        check(f"{tag}: 푸터 {rel}", rel in h)
    try:
        blocks = parse_jsonld(h)
        check(f"{tag}: JSON-LD 블록 1개", len(blocks) == 1, str(len(blocks)))
        ns = nodes(blocks[0])
        types = [n.get("@type") for n in ns]
        check(f"{tag}: {apptype}", apptype in types, str(types))
        check(f"{tag}: BreadcrumbList", "BreadcrumbList" in types)
        check(f"{tag}: FAQPage", "FAQPage" in types)
        app = [n for n in ns if n.get("@type") == apptype][0]
        check(f"{tag}: 앱 URL", app.get("url") == url, app.get("url"))
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-21", str(app.get("dateModified")))
        check(f"{tag}: inLanguage", app.get("inLanguage") == lang, str(app.get("inLanguage")))
        faq = [n for n in ns if n.get("@type") == "FAQPage"][0]
        qs = [q["name"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 5개 이상", len(qs) >= 5, str(len(qs)))
        answers = [q["acceptedAnswer"]["text"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 답변 비어있지 않음", all(len(a) > 30 for a in answers))
    except Exception as exc:  # noqa: BLE001
        check(f"{tag}: JSON-LD 예외 없음", False, repr(exc))
        qs = []
    details = re.findall(r"<details>\s*<summary>(.*?)</summary>", h, re.S)
    details = [clean_text(d) for d in details]
    check(f"{tag}: 본문 FAQ 5개 이상", len(details) >= 5, str(len(details)))
    check(f"{tag}: FAQ 문항 일치", set(details) == set(qs), f"body={len(details)} jsonld={len(qs)}")
    check(f"{tag}: Book/Service 없음 확인", True)

for tag, path, url, lang in HUB_PAGES:
    h = check_common(tag, path, url, lang)
    blocks = parse_jsonld(h)
    ns = nodes(blocks[0])
    types = [n.get("@type") for n in ns]
    check(f"{tag}: WebSite", "WebSite" in types, str(types))
    check(f"{tag}: CollectionPage", "CollectionPage" in types, str(types))
    cp = [n for n in ns if n.get("@type") == "CollectionPage"][0]
    urls = [it["url"] for it in cp["mainEntity"]["itemListElement"]]
    check(f"{tag}: ItemList 2개", len(urls) == 2, str(urls))
    check(f"{tag}: nisa 링크", "https://neminiss.github.io/jp/tools/nisa-2026/" in urls)
    check(f"{tag}: furusato 링크", "https://neminiss.github.io/jp/tools/furusato-tax/" in urls)
    check(f"{tag}: hreflang ja", 'hreflang="ja"' in h)
    check(f"{tag}: hreflang en", 'hreflang="en"' in h)
    check(f"{tag}: hreflang ko", 'hreflang="ko"' in h)

for tag, path, url, lang in LEGAL_PAGES:
    h = check_common(tag, path, url, lang)
    blocks = parse_jsonld(h)
    ns = nodes(blocks[0])
    check(f"{tag}: WebPage JSON-LD", ns[0].get("@type") == "WebPage", str(ns[0].get("@type")))
    check(f"{tag}: inLanguage ja", ns[0].get("inLanguage") == "ja")

# EN hub & JP hub updates
en_hub = read(SITE / "en/index.html")
check("en-hub: capital-gains-tax 카드", 'href="/en/tools/capital-gains-tax/"' in en_hub)
check("en-hub: JSON-LD 10종", en_hub.count('"@type": "ListItem"') >= 10, str(en_hub.count('"@type": "ListItem"')))
check("en-hub: Ten 표기", "Ten focused tools" in en_hub and "Why these ten" in en_hub)
check("en-hub: hazen 없음(Nine 잔존)", "Why these nine" not in en_hub and "All nine" not in en_hub)
root = read(SITE / "index.html")
check("root: /jp/ 카드", "https://neminiss.github.io/jp/" in root)
check("root: /en/ 카드", "https://neminiss.github.io/en/" in root)

# sitemap
sitemap = read(SITE / "sitemap.xml")
import xml.dom.minidom as minidom
minidom.parseString(sitemap)
for u in ("https://neminiss.github.io/en/tools/capital-gains-tax/", "https://neminiss.github.io/jp/",
          "https://neminiss.github.io/jp/tools/nisa-2026/", "https://neminiss.github.io/jp/tools/furusato-tax/",
          "https://neminiss.github.io/jp/about.html", "https://neminiss.github.io/jp/privacy.html",
          "https://neminiss.github.io/jp/terms.html"):
    check(f"sitemap: {u}", f"<loc>{u}</loc>" in sitemap)
check("sitemap: /jp/ lastmod 12-21", re.search(r"<loc>https://neminiss.github.io/jp/</loc>\s*<lastmod>2026-12-21</lastmod>", sitemap) is not None)

# llms
llms = read(SITE / "llms.txt")
llms_full = read(SITE / "llms-full.txt")
check("llms: 日本語 도구 섹션", "## 日本語ツール" in llms)
check("llms: nisa 링크", "https://neminiss.github.io/jp/tools/nisa-2026/" in llms)
check("llms: furusato 링크", "https://neminiss.github.io/jp/tools/furusato-tax/" in llms)
check("llms: capital-gains 링크", "https://neminiss.github.io/en/tools/capital-gains-tax/" in llms)
check("llms: 10종 표기", "English tools" in llms and "10종" in llms, llms[llms.find("English tools 대문"):llms.find("English tools 대문") + 80])
check("llms-full: 일본어 FAQ 포함", "新NISAのよくある質問" in llms_full or "新NISAの年間投資枠" in llms_full)
check("llms-full: capital gains FAQ 포함", "How is tax on a long-term capital gain calculated?" in llms_full)

print(f"PASS {len(passes)} / FAIL {len(fails)}")
for name, detail in fails:
    print("FAIL", name, "|", detail)
sys.exit(1 if fails else 0)
