#!/usr/bin/env python3
"""2026-12-23 발행분 구조·메타·JSON-LD·FAQ·링크·사이트맵·llms 검증.

대상: KO rent-vs-buy(매수 vs 전세·월세), EN 401k-retirement(미국 401k), JP medical-deduction-2026(일본 의료비공제).
"""
import html as htmlmod
import json
import re
import sys
import xml.dom.minidom as minidom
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
    ("ko-rvb", ROOT / "tools/rent-vs-buy/index.html", "https://neminiss.github.io/jeolse-etf-hub/tools/rent-vs-buy/", "ko", "ko-KR"),
    ("en-401k", SITE / "en/tools/401k-retirement/index.html", "https://neminiss.github.io/en/tools/401k-retirement/", "en", "en"),
    ("jp-medical", SITE / "jp/tools/medical-deduction-2026/index.html", "https://neminiss.github.io/jp/tools/medical-deduction-2026/", "ja", "ja"),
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


def check_common(tag, path, url, lang, inflang):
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
    check(f"{tag}: title 길이", 10 <= len(title) <= 75, f"{len(title)} {title}")
    d = re.search(r'<meta name="description" content="(.*?)"', h, re.S)
    desc = clean_text(d.group(1)) if d else ""
    min_desc = 60 if lang == "en" else 50
    check(f"{tag}: description 길이", min_desc <= len(desc) <= 260, str(len(desc)))
    check(f"{tag}: noscript 안내", "<noscript>" in h)
    bad = []
    for href in re.findall(r'(?:href|src)="([^"]+)"', h):
        t = resolve(path, href)
        if t is None:
            continue
        if not t.exists():
            bad.append(href)
    check(f"{tag}: 내부 링크 전부 존재", not bad, str(bad[:5]))
    check(f"{tag}: placeholder 없음", "__FAQ_JSON__" not in h and "FAQ_PLACEHOLDER" not in h)
    return h


for tag, path, url, lang, inflang in TOOL_PAGES:
    h = check_common(tag, path, url, lang, inflang)
    if not h:
        continue
    check(f"{tag}: 인라인 JS", len(re.findall(r"<script>", h)) >= 1)
    for rel in ("about.html", "privacy.html", "terms.html"):
        check(f"{tag}: 푸터 {rel}", rel in h)
    check(f"{tag}: 본문 개인정보 privacy 링크", re.search(r'href="[^"]*privacy\.html"', h) is not None)
    check(f"{tag}: 본문 개인정보 terms 링크", re.search(r'href="[^"]*terms\.html"', h) is not None)
    try:
        blocks = parse_jsonld(h)
        check(f"{tag}: JSON-LD 블록 1개", len(blocks) == 1, str(len(blocks)))
        ns = nodes(blocks[0])
        types = [n.get("@type") for n in ns]
        check(f"{tag}: WebApplication", "WebApplication" in types, str(types))
        check(f"{tag}: BreadcrumbList", "BreadcrumbList" in types)
        check(f"{tag}: FAQPage", "FAQPage" in types)
        app = [n for n in ns if n.get("@type") == "WebApplication"][0]
        check(f"{tag}: 앱 URL", app.get("url") == url, app.get("url"))
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-23", str(app.get("dateModified")))
        check(f"{tag}: inLanguage", app.get("inLanguage") == inflang, str(app.get("inLanguage")))
        check(f"{tag}: featureList 5+", len(app.get("featureList", [])) >= 5, str(len(app.get("featureList", []))))
        faq = [n for n in ns if n.get("@type") == "FAQPage"][0]
        qs = [q["name"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 5개 이상", len(qs) >= 5, str(len(qs)))
        answers = [q["acceptedAnswer"]["text"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 답변 비어있지 않음", all(len(a) > 30 for a in answers))
        bc = [n for n in ns if n.get("@type") == "BreadcrumbList"][0]
        check(f"{tag}: Breadcrumb 2단계", len(bc["itemListElement"]) == 2, str(len(bc["itemListElement"])))
    except Exception as exc:  # noqa: BLE001
        check(f"{tag}: JSON-LD 예외 없음", False, repr(exc))
        qs = []
    details = re.findall(r"<details>\s*<summary>(.*?)</summary>", h, re.S)
    details = [clean_text(d) for d in details]
    check(f"{tag}: 본문 FAQ 5개 이상", len(details) >= 5, str(len(details)))
    check(f"{tag}: FAQ 문항 일치", set(details) == set(qs), f"body={len(details)} jsonld={len(qs)}")

# ---------------------------------------------------------------- KO specific
ko = read(ROOT / "tools/rent-vs-buy/index.html")
for needle in ("매수", "전세", "월세", "취득세", "중개수수료", "주담대", "월세 세액공제", "17%", "15%", "기회수익률", "손익분기", "4.45~6.75%", "4.20~6.18%", "3.74%", "3.25%", "조정대상지역", "8%", "12%", "1,000만원"):
    check(f"ko-rvb: 핵심 문구 '{needle}'", needle in ko)
check("ko-rvb: 링크프라이스 올크레딧", "m=allcredit" in ko and "sponsored" in ko)
check("ko-rvb: 링크프라이스 NICE지키미", "m=mycredit1" in ko)
check("ko-rvb: 링크프라이스 한국정보인증", "m=signgate" in ko)
check("ko-rvb: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in ko)
check("ko-rvb: .aff-box/.aff-btn", 'class="aff-box"' in ko and 'class="aff-btn' in ko)
check("ko-rvb: rel=noopener noreferrer sponsored", 'rel="noopener noreferrer sponsored"' in ko)
for link in ("../housing-capital-gains/", "../jeonse-vs-wolse/", "../loan-refinance/"):
    check(f"ko-rvb: 내부 링크 {link}", link in ko)
check("ko-rvb: 계산기 폼", 'id="rvb-form"' in ko and 'id="hero-value"' in ko and 'id="period-body"' in ko and 'id="sens-body"' in ko)
check("ko-rvb: window.RVB 노출", "window.RVB" in ko)
check("ko-rvb: 애드센스 1개 이상", ko.count("adsbygoogle.js") >= 1)

# ---------------------------------------------------------------- EN specific
en = read(SITE / "en/tools/401k-retirement/index.html")
for needle in ("$24,500", "$25,500", "$8,000", "$8,500", "$11,250", "$11,750", "$72,000", "$75,000", "$360,000", "$375,000", "$150,000", "$155,000", "Notice 2025-67", "Notice 2026-66", "Traditional", "Roth", "expense ratio", "employer match", "SECURE 2.0"):
    check(f"en-401k: 핵심 문구 '{needle}'", needle in en)
check("en-401k: 파트너 카드 없음(FreshBooks/Stripe 미승인)", "partner-card" not in en)
for link in ("/en/tools/paycheck-net/", "/en/tools/capital-gains-tax/", "/en/tools/mortgage-payment/"):
    check(f"en-401k: 내부 링크 {link}", link in en)
check("en-401k: 계산기 폼", 'id="calcForm"' in en and 'id="finalBalance"' in en and 'id="yearBody"' in en and 'id="sensBody"' in en and 'id="rothBody"' in en)
check("en-401k: window.K401 노출", "window.K401" in en)

# ---------------------------------------------------------------- JP specific
jp = read(SITE / "jp/tools/medical-deduction-2026/index.html")
for needle in ("医療費控除", "10万円", "200万円", "5%", "セルフメディケーション税制", "12,000円", "88,000円", "復興特別所得税", "1.021", "住民税", "基礎控除", "104万円", "74万円", "令和8年", "No.1120", "No.1129", "確定申告"):
    check(f"jp-medical: 핵심 문구 '{needle}'", needle in jp)
check("jp-medical: JP-04 쇼츠 링크 (2곳 이상)", jp.count("youtube.com/shorts/Dk00zhO_ZjQ") >= 2, str(jp.count("youtube.com/shorts/Dk00zhO_ZjQ")))
for link in ("/jp/tools/nisa-2026/", "/jp/tools/furusato-tax/", "/jp/tools/ideco-2026/"):
    check(f"jp-medical: 내부 링크 {link}", link in jp)
check("jp-medical: 계산기 폼", 'id="calcForm"' in jp and 'id="refund"' in jp and 'id="breakdownBody"' in jp and 'id="incomeBody"' in jp)
check("jp-medical: window.MEDICAL 노출", "window.MEDICAL" in jp)

# ---------------------------------------------------------------- Hubs
ko_hub = read(ROOT / "index.html")
check("ko-hub: rent-vs-buy 카드", 'href="tools/rent-vs-buy/"' in ko_hub)
check("ko-hub: JSON-LD 항목", "tools/rent-vs-buy/#app" in ko_hub)
check("ko-hub: 스물두 가지 표기", "스물두 가지" in ko_hub)
check("ko-hub: 22종 alt", "계산기 22종" in ko_hub)

en_hub = read(SITE / "en/index.html")
check("en-hub: 401k-retirement 카드", 'href="/en/tools/401k-retirement/"' in en_hub)
check("en-hub: ListItem 12", '"position": 12' in en_hub and "US 401(k) Growth & Employer Match Calculator" in en_hub)
check("en-hub: Twelve 표기", "Twelve focused tools" in en_hub and "Why these twelve" in en_hub and "All twelve are" in en_hub)
check("en-hub: Eleven 잔존 없음", "Eleven focused" not in en_hub and "Why these eleven" not in en_hub and "All eleven" not in en_hub)

jp_hub = read(SITE / "jp/index.html")
check("jp-hub: medical-deduction-2026 카드", 'href="/jp/tools/medical-deduction-2026/"' in jp_hub)
check("jp-hub: ListItem position 4", '"position": 4' in jp_hub and "医療費控除 2026 還付金シミュレーター" in jp_hub)
check("jp-hub: 왜 4가지", "なぜこの4つから始めたのか" in jp_hub)
check("jp-hub: JP-04 쇼츠 링크", "youtube.com/shorts/Dk00zhO_ZjQ" in jp_hub)
check("jp-hub: 기존 쇼츠 링크 유지", "youtube.com/shorts/zU8zfAeIieA" in jp_hub and "youtube.com/shorts/COqqWYz0a7Q" in jp_hub)

# ---------------------------------------------------------------- Sitemaps
ko_sitemap = read(ROOT / "sitemap.xml")
minidom.parseString(ko_sitemap)
check("ko-sitemap: rent-vs-buy", "<loc>https://neminiss.github.io/jeolse-etf-hub/tools/rent-vs-buy/</loc>" in ko_sitemap)
check("ko-sitemap: lastmod 12-23", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/tools/rent-vs-buy/</loc>\s*<lastmod>2026-12-23</lastmod>", ko_sitemap) is not None)
check("ko-sitemap: 허브 lastmod 12-23", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/</loc>\s*<lastmod>2026-12-23</lastmod>", ko_sitemap) is not None)

root_sitemap = read(SITE / "sitemap.xml")
minidom.parseString(root_sitemap)
for u in ("https://neminiss.github.io/en/tools/401k-retirement/", "https://neminiss.github.io/jp/tools/medical-deduction-2026/"):
    check(f"root-sitemap: {u}", f"<loc>{u}</loc>" in root_sitemap)
    check(f"root-sitemap: lastmod 12-23 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-23</lastmod>", root_sitemap) is not None)
for u in ("https://neminiss.github.io/", "https://neminiss.github.io/en/", "https://neminiss.github.io/jp/"):
    check(f"root-sitemap: lastmod 12-23 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-23</lastmod>", root_sitemap) is not None)

# ---------------------------------------------------------------- llms
ko_llms = read(ROOT / "llms.txt")
root_llms = read(SITE / "llms.txt")
ko_full = read(ROOT / "llms-full.txt")
root_full = read(SITE / "llms-full.txt")
check("ko-llms: 22종 표기", "한국어 계산기 22종" in ko_llms)
check("ko-llms: rent-vs-buy 링크", "https://neminiss.github.io/jeolse-etf-hub/tools/rent-vs-buy/" in ko_llms)
check("root-llms: 22종 표기", "한국어 계산기 22종" in root_llms)
check("root-llms: 글로벌 툴 12종", "글로벌 툴 12종" in root_llms)
check("root-llms: 日本語 4종", "일본어 계산기 4종" in root_llms)
check("root-llms: 401k 링크", "https://neminiss.github.io/en/tools/401k-retirement/" in root_llms)
check("root-llms: medical 링크", "https://neminiss.github.io/jp/tools/medical-deduction-2026/" in root_llms)
check("ko-full: 매수 vs 전세 FAQ 포함", "매수와 전세·월세 중 무엇이 유리한지는 어떻게 계산하나요?" in ko_full)
check("root-full: 401k FAQ 포함", "How much can I contribute to a 401(k) in 2026 and 2027?" in root_full)
check("root-full: medical FAQ 포함", "医療費控除はいくら戻りますか？計算式を教えてください。" in root_full)

gen = read(SITE.parent / "gen_llms_txt.py")
for slug in ("rent-vs-buy", "401k-retirement", "medical-deduction-2026"):
    check(f"gen_llms_txt: {slug}", slug in gen)

print(f"PASS {len(passes)} / FAIL {len(fails)}")
for name, detail in fails:
    print("FAIL", name, "|", detail)
sys.exit(1 if fails else 0)
