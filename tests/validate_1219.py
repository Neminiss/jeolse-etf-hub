"""2026-12-19 발행분 구조·메타·링크·사이트맵·llms 검증.

검사 대상: 퇴직금(severance-pay), 전세보증금 반환(lease-deposit-return), 영문 드롭시핑(dropshipping-profit).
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
    ("jeolse", JEOLSE / "tools" / "severance-pay" / "index.html",
     "https://neminiss.github.io/jeolse-etf-hub/tools/severance-pay/"),
    ("jeolse", JEOLSE / "tools" / "lease-deposit-return" / "index.html",
     "https://neminiss.github.io/jeolse-etf-hub/tools/lease-deposit-return/"),
]
EN_JOBS = [
    ("en", EN / "en" / "tools" / "dropshipping-profit" / "index.html",
     "https://neminiss.github.io/en/tools/dropshipping-profit/"),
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
    title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
    check(f"{tag}: title 70자 이내", len(title) <= 70, title)
    desc = re.search(r'<meta name="description" content="(.*?)">', html, re.S)
    check(f"{tag}: description 80~260자", desc is not None and 80 <= len(desc.group(1)) <= 260,
          str(len(desc.group(1))) if desc else "none")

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
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-19", str(app.get("dateModified")))
        faq = [n for n in graph if n["@type"] == "FAQPage"][0]
        qs = [q["name"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 5개 이상", len(qs) >= 5, str(len(qs)))
    except Exception as exc:  # noqa: BLE001
        check(f"{tag}: JSON-LD 예외 없음", False, repr(exc))
        qs = []

    details = re.findall(r"<details>\s*<summary>(.*?)</summary>", html, re.S)
    details = [re.sub(r"<[^>]+>", "", d).strip() for d in details]
    check(f"{tag}: 본문 FAQ 5개 이상", len(details) >= 5, str(len(details)))
    check(f"{tag}: FAQ 문항 일치", set(details) == set(qs), f"body={len(details)} jsonld={len(qs)}")

    check(f"{tag}: 인라인 JS", len(re.findall(r"<script>", html)) >= 1)
    check(f"{tag}: noscript 안내", kind == "en" or "<noscript>" in html)
    check(f"{tag}: 개인정보 안내", "privacy" in html and "terms" in html)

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

# 제휴 표기 (한국어 2종 = 금융·법률 도구 → 링크프라이스 CTA)
for slug in ("severance-pay", "lease-deposit-return"):
    page = read(JEOLSE / "tools" / slug / "index.html")
    check(f"{slug}: 링크프라이스 CTA", "click.linkprice.com/click.php?m=signgate&amp;a=A100711830" in page)
    check(f"{slug}: sponsored 표기", 'rel="noopener noreferrer sponsored"' in page)
    check(f"{slug}: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in page)
    check(f"{slug}: .aff-box", 'class="aff-box"' in page and 'class="aff-btn' in page)

ds = read(EN / "en" / "tools" / "dropshipping-profit" / "index.html")
check("dropshipping-profit: Shopify 제휴 링크", "https://shopify.pxf.io/xJ7rWy" in ds)
check("dropshipping-profit: sponsored 표기", 'rel="noopener noreferrer sponsored"' in ds)
check("dropshipping-profit: FTC 고지", "affiliate links" in ds and "may earn a commission" in ds)
check("dropshipping-profit: .partner-card", 'class="partner-card"' in ds)

# 허브 카드
hub = read(JEOLSE / "index.html")
check("허브: severance-pay 카드", 'href="tools/severance-pay/"' in hub)
check("허브: lease-deposit-return 카드", 'href="tools/lease-deposit-return/"' in hub)
check("허브: 열여덟 가지 문구", "열여덟 가지" in hub)
en_hub = read(EN / "en" / "index.html")
check("EN 허브: dropshipping-profit 카드", 'href="/en/tools/dropshipping-profit/"' in en_hub)
check("EN 허브: Eight 문구", "Eight focused tools" in en_hub)

# 사이트맵
ko_sitemap = read(JEOLSE / "sitemap.xml")
for u in ("https://neminiss.github.io/jeolse-etf-hub/tools/severance-pay/",
          "https://neminiss.github.io/jeolse-etf-hub/tools/lease-deposit-return/"):
    check(f"사이트맵: {u.split('/')[-2]}", u in ko_sitemap)
check("사이트맵: lastmod 12-19", "2026-12-19" in ko_sitemap)
en_sitemap = read(EN / "sitemap.xml")
check("EN 사이트맵: dropshipping-profit", "https://neminiss.github.io/en/tools/dropshipping-profit/" in en_sitemap)
check("EN 사이트맵: lastmod 12-19", "2026-12-19" in en_sitemap)

# llms
for p in (JEOLSE / "llms.txt", JEOLSE / "llms-full.txt"):
    txt = read(p)
    check(f"{p.name}: severance-pay", "tools/severance-pay/" in txt)
    check(f"{p.name}: lease-deposit-return", "tools/lease-deposit-return/" in txt)
    check(f"{p.name}: 한국어 18종", "한국어 계산기 18종" in txt)
for p in (EN / "llms.txt", EN / "llms-full.txt"):
    txt = read(p)
    check(f"{p.name}: dropshipping-profit", "tools/dropshipping-profit/" in txt)
    if p.name == "llms-full.txt":
        check(f"{p.name}: English 8종", "English 8종" in txt)
    else:
        check(f"{p.name}: 글로벌 툴 8종", "글로벌 툴 8종" in txt)

print("PASS %d / FAIL %d" % (len(passes), len(fails)))
for name, detail in fails:
    print("FAIL -", name, detail)
sys.exit(1 if fails else 0)
