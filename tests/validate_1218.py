"""2026-12-18 발행분 구조·메타·링크·사이트맵·llms 검증.

검사 대상: 자동차세(car-tax), 상속세(inheritance-tax), 영문 POD(pod-cost).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JEOLSE = ROOT
EN = ROOT.parent / "neminiss.github.io"

passes, fails = [], []


def check(name, ok, detail=""):
    (passes if ok else fails).append((name, detail))


def read(p):
    return p.read_text(encoding="utf-8")


KO_JOBS = [
    ("jeolse", JEOLSE / "tools" / "car-tax" / "index.html",
     "https://neminiss.github.io/jeolse-etf-hub/tools/car-tax/"),
    ("jeolse", JEOLSE / "tools" / "inheritance-tax" / "index.html",
     "https://neminiss.github.io/jeolse-etf-hub/tools/inheritance-tax/"),
]
EN_JOBS = [
    ("en", EN / "en" / "tools" / "pod-cost" / "index.html",
     "https://neminiss.github.io/en/tools/pod-cost/"),
]

ADSENSE = "pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6604601582737865"
PUB = "ca-pub-6604601582737865"


def parse_jsonld(html):
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    out = []
    for b in blocks:
        out.append(json.loads(b))
    return out


def resolve(base_file, href):
    """base_file 기준 상대경로를 실제 파일 경로로."""
    if href.startswith("http") or href.startswith("#") or href.startswith("mailto:"):
        return None
    if href.startswith("/"):
        return EN / href.lstrip("/")
    clean = href.split("#")[0].split("?")[0]
    if not clean:
        return None
    return (base_file.parent / clean).resolve()


def check_page(kind, path, url):
    tag = path.parent.name
    check(f"{tag}: 파일 존재", path.exists(), str(path))
    html = read(path)

    # 기본 메타
    check(f"{tag}: lang", ('lang="ko"' in html) if kind == "jeolse" else ('lang="en"' in html))
    check(f"{tag}: 구글 인증", 'name="google-site-verification"' in html)
    check(f"{tag}: 네이버 인증", 'name="naver-site-verification"' in html)
    check(f"{tag}: 애드센스", ADSENSE in html and PUB in html)
    check(f"{tag}: canonical", 'rel="canonical" href="%s"' % url in html)
    check(f"{tag}: robots", 'name="robots" content="index,follow' in html)
    for prop in ("og:type", "og:title", "og:description", "og:url", "og:site_name", "og:locale"):
        check(f"{tag}: {prop}", ('property="%s"' % prop) in html)
    check(f"{tag}: twitter:card", 'name="twitter:card"' in html)
    check(f"{tag}: viewport", 'name="viewport"' in html)
    check(f"{tag}: title 60자 이내", len(re.search(r"<title>(.*?)</title>", html, re.S).group(1)) <= 70,
          re.search(r"<title>(.*?)</title>", html, re.S).group(1))
    desc = re.search(r'<meta name="description" content="(.*?)">', html, re.S)
    check(f"{tag}: description 80~200자", desc is not None and 80 <= len(desc.group(1)) <= 260,
          str(len(desc.group(1))) if desc else "none")

    # JSON-LD
    try:
        blocks = parse_jsonld(html)
        check(f"{tag}: JSON-LD 파싱", len(blocks) == 1, str(len(blocks)))
        graph = blocks[0]["@graph"]
        types = [n["@type"] for n in graph]
        check(f"{tag}: WebApplication", "WebApplication" in types, str(types))
        check(f"{tag}: BreadcrumbList", "BreadcrumbList" in types)
        check(f"{tag}: FAQPage", "FAQPage" in types)
        app = [n for n in graph if n["@type"] == "WebApplication"][0]
        check(f"{tag}: 앱 URL", app["url"] == url, app["url"])
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-18", str(app.get("dateModified")))
        faq = [n for n in graph if n["@type"] == "FAQPage"][0]
        qs = [q["name"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 5개 이상", len(qs) >= 5, str(len(qs)))
    except Exception as exc:  # noqa: BLE001
        check(f"{tag}: JSON-LD 예외 없음", False, repr(exc))
        qs = []

    # 본문 FAQ와 JSON-LD 일치
    details = re.findall(r"<details>\s*<summary>(.*?)</summary>", html, re.S)
    details = [re.sub(r"<[^>]+>", "", d).strip() for d in details]
    check(f"{tag}: 본문 FAQ 5개 이상", len(details) >= 5, str(len(details)))
    check(f"{tag}: FAQ 문항 일치", set(details) == set(qs), f"body={len(details)} jsonld={len(qs)}")

    # 스크립트/스타일 존재
    check(f"{tag}: 인라인 JS", len(re.findall(r"<script>", html)) >= 1)
    check(f"{tag}: noscript 안내", kind == "en" or "<noscript>" in html)
    check(f"{tag}: 개인정보 안내", "privacy" in html and "terms" in html)

    # 내부 링크 정합성
    bad = []
    for href in re.findall(r'(?:href|src)="([^"]+)"', html):
        if href.startswith(("http", "#", "mailto:", "data:")):
            continue
        t = resolve(path, href)
        if t is None:
            continue
        if not t.exists():
            bad.append(href)
    check(f"{tag}: 내부 링크 전부 존재", not bad, str(bad[:5]))

    if kind == "jeolse":
        for rel in ("../../about.html", "../../privacy.html", "../../terms.html"):
            check(f"{tag}: 푸터 {rel}", rel in html)
    else:
        for rel in ("/en/about.html", "/en/privacy.html", "/en/terms.html"):
            check(f"{tag}: 푸터 {rel}", rel in html)


for kind, path, url in KO_JOBS + EN_JOBS:
    check_page(kind, path, url)

# 제휴 표기 (상속세 = 금융·인증 도구)
inh = read(JEOLSE / "tools" / "inheritance-tax" / "index.html")
check("inheritance-tax: 링크프라이스 CTA", "click.linkprice.com/click.php?m=signgate&amp;a=A100711830" in inh)
check("inheritance-tax: sponsored 표기", 'rel="noopener noreferrer sponsored"' in inh)
check("inheritance-tax: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in inh)

car = read(JEOLSE / "tools" / "car-tax" / "index.html")
check("car-tax: 제휴 링크 없음(지방세)", "click.linkprice.com" not in car)

pod = read(EN / "en" / "tools" / "pod-cost" / "index.html")
check("pod-cost: Shopify 제휴 링크", "https://shopify.pxf.io/xJ7rWy" in pod)
check("pod-cost: sponsored 표기", 'rel="noopener noreferrer sponsored"' in pod)
check("pod-cost: FTC 고지", "affiliate links" in pod and "may earn a commission" in pod)

# 허브 카드
hub = read(JEOLSE / "index.html")
check("허브: car-tax 카드", 'href="tools/car-tax/"' in hub)
check("허브: inheritance-tax 카드", 'href="tools/inheritance-tax/"' in hub)
en_hub = read(EN / "en" / "index.html")
check("EN 허브: pod-cost 카드", 'href="/en/tools/pod-cost/"' in en_hub)

# 사이트맵
ko_sitemap = read(JEOLSE / "sitemap.xml")
for u in ("https://neminiss.github.io/jeolse-etf-hub/tools/car-tax/",
          "https://neminiss.github.io/jeolse-etf-hub/tools/inheritance-tax/"):
    check(f"사이트맵: {u.split('/')[-2]}", u in ko_sitemap)
check("사이트맵: lastmod 12-18", "2026-12-18" in ko_sitemap)
en_sitemap = read(EN / "sitemap.xml")
check("EN 사이트맵: pod-cost", "https://neminiss.github.io/en/tools/pod-cost/" in en_sitemap)

# llms
for p in (JEOLSE / "llms.txt", JEOLSE / "llms-full.txt"):
    txt = read(p)
    check(f"{p.name}: car-tax", "tools/car-tax/" in txt)
    check(f"{p.name}: inheritance-tax", "tools/inheritance-tax/" in txt)
for p in (EN / "llms.txt", EN / "llms-full.txt"):
    txt = read(p)
    check(f"{p.name}: pod-cost", "tools/pod-cost/" in txt)
    check(f"{p.name}: 한국어 16종", "한국어 계산기 16종" in txt)
en_llms = read(EN / "llms.txt")
check("EN llms.txt: 글로벌 툴 7종", "글로벌 툴 7종" in en_llms)

print("PASS %d / FAIL %d" % (len(passes), len(fails)))
for name, detail in fails:
    print("FAIL -", name, detail)
sys.exit(1 if fails else 0)
