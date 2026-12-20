"""2026-12-20 발행분 구조·메타·링크·사이트맵·llms 검증.

검사 대상: 실업급여(unemployment-benefit), 전기요금(electricity-bill), 영문 Paycheck(paycheck-net).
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
    ("jeolse", JEOLSE / "tools" / "unemployment-benefit" / "index.html",
     "https://neminiss.github.io/jeolse-etf-hub/tools/unemployment-benefit/"),
    ("jeolse", JEOLSE / "tools" / "electricity-bill" / "index.html",
     "https://neminiss.github.io/jeolse-etf-hub/tools/electricity-bill/"),
]
EN_JOBS = [
    ("en", EN / "en" / "tools" / "paycheck-net" / "index.html",
     "https://neminiss.github.io/en/tools/paycheck-net/"),
]

ADSENSE = "pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6604601582737865"
PUB = "ca-pub-6604601582737865"


def parse_jsonld(html):
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    return [json.loads(b) for b in blocks]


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
    check(f"{tag}: title 70자 이내", len(title) <= 70, f"{len(title)} {title}")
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
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-20", str(app.get("dateModified")))
        faq = [n for n in graph if n["@type"] == "FAQPage"][0]
        qs = [q["name"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 5개 이상", len(qs) >= 5, str(len(qs)))
        check(f"{tag}: JSON-LD FAQ 8개", len(qs) == 8, str(len(qs)))
    except Exception as exc:  # noqa: BLE001
        check(f"{tag}: JSON-LD 예외 없음", False, repr(exc))
        qs = []

    details = re.findall(r"<details>\s*<summary>(.*?)</summary>", html, re.S)
    details = [re.sub(r"<[^>]+>", "", d).strip() for d in details]
    check(f"{tag}: 본문 FAQ 5개 이상", len(details) >= 5, str(len(details)))
    check(f"{tag}: FAQ 문항 일치", set(details) == set(qs), f"body={len(details)} jsonld={len(qs)}")

    check(f"{tag}: 인라인 JS", len(re.findall(r"<script>", html)) >= 1)
    check(f"{tag}: noscript 안내", "<noscript>" in html)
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
    return html


pages = {}
for kind, path, url in KO_JOBS + EN_JOBS:
    pages[path.parent.name] = check_page(kind, path, url)

# 실업급여 = 금융·소득 도구 → 링크프라이스 CTA
ub = pages["unemployment-benefit"]
check("unemployment-benefit: 링크프라이스 CTA", "click.linkprice.com/click.php?m=signgate&amp;a=A100711830" in ub)
check("unemployment-benefit: sponsored 표기", 'rel="noopener noreferrer sponsored"' in ub)
check("unemployment-benefit: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in ub)
check("unemployment-benefit: .aff-box", 'class="aff-box"' in ub and 'class="aff-btn' in ub)
check("unemployment-benefit: 68,100원 기준", "68,100" in ub and "66,048" in ub)
check("unemployment-benefit: 2027 하한 68,480", "68,480" in ub)
check("unemployment-benefit: 공식 2026 상한 언급", "113,500" in ub)

# 전기요금 = 생활 요금 도구 → 링크프라이스 CTA 없이 내부 링크
eb = pages["electricity-bill"]
check("electricity-bill: 링크프라이스 CTA 없음", "click.linkprice.com" not in eb)
check("electricity-bill: 350kWh 예시 70,640원", "70,640" in eb)
check("electricity-bill: 슈퍼유저 736.2원", "736.2" in eb)
check("electricity-bill: 전력기금 2.7%", "2.7%" in eb and "3.7%" in eb)
check("electricity-bill: 2026년 4분기 연료비조정 5원", "9월 21일" in eb and "+5.0원" in eb)

# 영문 paycheck-net = 승인된 제휴 없음(FreshBooks·Stripe 미승인) → partner-card 없음
pc = pages["paycheck-net"]
check("paycheck-net: partner-card 없음", 'class="partner-card"' not in pc)
check("paycheck-net: 2026 표준공제 16,100", "16,100" in pc)
check("paycheck-net: 2027 표준공제 16,600", "16,600" in pc)
check("paycheck-net: SS 상한 184,500 / 192,300", "184,500" in pc and "192,300" in pc)
check("paycheck-net: CTC 2,200 / 2,300", "2,200" in pc and "2,300" in pc)
check("paycheck-net: 401k 24,500 / 25,500", "24,500" in pc and "25,500" in pc)
check("paycheck-net: freelance-tax 내부 링크", "/en/tools/freelance-tax/" in pc)

# 허브 카드
hub = read(JEOLSE / "index.html")
check("허브: unemployment-benefit 카드", 'href="tools/unemployment-benefit/"' in hub)
check("허브: electricity-bill 카드", 'href="tools/electricity-bill/"' in hub)
check("허브: 스무 가지 문구", "스무 가지" in hub)
en_hub = read(EN / "en" / "index.html")
check("EN 허브: paycheck-net 카드", 'href="/en/tools/paycheck-net/"' in en_hub)
check("EN 허브: Nine focused tools 문구", "Nine focused tools" in en_hub)
check("EN 허브: ItemList 9번", '"position": 9' in en_hub and "paycheck-net" in en_hub)
check("EN 허브: Eight 잔존 없음", "Eight focused" not in en_hub and "eight calculators" not in en_hub.lower())

# 사이트맵
ko_sitemap = read(JEOLSE / "sitemap.xml")
for u in ("https://neminiss.github.io/jeolse-etf-hub/tools/unemployment-benefit/",
          "https://neminiss.github.io/jeolse-etf-hub/tools/electricity-bill/"):
    check(f"사이트맵: {u.split('/')[-2]}", u in ko_sitemap)
check("사이트맵: lastmod 2026-12-20", "<lastmod>2026-12-20</lastmod>" in ko_sitemap)
en_sitemap = read(EN / "sitemap.xml")
check("EN 사이트맵: paycheck-net", "https://neminiss.github.io/en/tools/paycheck-net/" in en_sitemap)
check("EN 사이트맵: lastmod 2026-12-20", "<lastmod>2026-12-20</lastmod>" in en_sitemap)

# llms
for p in (JEOLSE / "llms.txt", JEOLSE / "llms-full.txt"):
    txt = read(p)
    check(f"{p.name}: unemployment-benefit", "tools/unemployment-benefit/" in txt)
    check(f"{p.name}: electricity-bill", "tools/electricity-bill/" in txt)
    check(f"{p.name}: 한국어 20종", "한국어 계산기 20종" in txt)
for p in (EN / "llms.txt", EN / "llms-full.txt"):
    txt = read(p)
    check(f"{p.name}: paycheck-net", "tools/paycheck-net/" in txt)
    if p.name == "llms-full.txt":
        check(f"{p.name}: English 9종", "English 9종" in txt)
    else:
        check(f"{p.name}: 글로벌 툴 9종", "글로벌 툴 9종" in txt)

print("PASS %d / FAIL %d" % (len(passes), len(fails)))
for name, detail in fails:
    print("FAIL -", name, detail)
sys.exit(1 if fails else 0)
