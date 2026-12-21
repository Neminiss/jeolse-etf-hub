#!/usr/bin/env python3
"""2026-12-22 발행분 구조·메타·JSON-LD·FAQ·링크·사이트맵·llms 검증.

대상: KO housing-capital-gains(양도소득세), EN mortgage-payment(미국 모기지), JP ideco-2026(iDeCo).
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
    ("ko-hcg", ROOT / "tools/housing-capital-gains/index.html", "https://neminiss.github.io/jeolse-etf-hub/tools/housing-capital-gains/", "ko", "ko-KR", "ko"),
    ("en-mortgage", SITE / "en/tools/mortgage-payment/index.html", "https://neminiss.github.io/en/tools/mortgage-payment/", "en", "en", "en"),
    ("jp-ideco", SITE / "jp/tools/ideco-2026/index.html", "https://neminiss.github.io/jp/tools/ideco-2026/", "ja", "ja", "ja"),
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


def check_common(tag, path, url, lang, inflang, locale_kind):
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


for tag, path, url, lang, inflang, kind in TOOL_PAGES:
    h = check_common(tag, path, url, lang, inflang, kind)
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
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-22", str(app.get("dateModified")))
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

# Korean-specific checks
ko = read(ROOT / "tools/housing-capital-gains/index.html")
for needle in ("다주택자 양도세 중과", "2,500만원", "조정대상지역", "장기보유특별공제", "12억", "2026년 5월 10일", "법률 제22151호", "예정신고", "지방소득세"):
    check(f"ko-hcg: 핵심 문구 '{needle}'", needle in ko)
check("ko-hcg: 링크프라이스 올크레딧", "m=allcredit" in ko and "sponsored" in ko)
check("ko-hcg: 링크프라이스 NICE지키미", "m=mycredit1" in ko)
check("ko-hcg: 링크프라이스 한국정보인증", "m=signgate" in ko)
check("ko-hcg: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in ko)
check("ko-hcg: .aff-box/.aff-btn", 'class="aff-box"' in ko and 'class="aff-btn' in ko)
check("ko-hcg: 계산기 폼", 'id="hcg-form"' in ko and 'id="hero-value"' in ko and 'id="compare-body"' in ko)
check("ko-hcg: window.HCG 노출", "window.HCG" in ko)

# EN-specific checks
en = read(SITE / "en/tools/mortgage-payment/index.html")
for needle in ("$855,400", "$832,750", "$1,283,100", "7.15%", "6.55%", "PMI", "78%", "amortization", "PITI", "Freddie Mac", "FHFA"):
    check(f"en-mortgage: 핵심 문구 '{needle}'", needle in en)
check("en-mortgage: 파트너 카드 없음(FreshBooks/Stripe 미승인)", "partner-card" not in en)
check("en-mortgage: 계산기 폼", 'id="calcForm"' in en and 'id="monthly"' in en and 'id="amortBody"' in en)
check("en-mortgage: window.MORTGAGE 노출", "window.MORTGAGE" in en)

# JP-specific checks
jp = read(SITE / "jp/tools/ideco-2026/index.html")
for needle in ("6万2,000円", "7万5,000円", "2万3,000円", "2026年12月1日", "令和7年政令第442号", "70歳未満", "加入区分", "小規模企業共済等掛金控除", "20.315%", "iDeCo"):
    check(f"jp-ideco: 핵심 문구 '{needle}'", needle in jp)
check("jp-ideco: 쇼츠 JP-03 링크", "youtube.com/shorts/zU8zfAeIieA" in jp)
check("jp-ideco: 계산기 폼", 'id="calcForm"' in jp and 'id="taxSaving"' in jp and 'id="incomeBody"' in jp)
check("jp-ideco: window.IDECO_TOOL 노출", "window.IDECO_TOOL" in jp)

# Hubs
ko_hub = read(ROOT / "index.html")
check("ko-hub: housing-capital-gains 카드", 'href="tools/housing-capital-gains/"' in ko_hub)
check("ko-hub: JSON-LD 항목", "tools/housing-capital-gains/#app" in ko_hub)
check("ko-hub: 스물한 가지 표기", "스물한 가지" in ko_hub)
check("ko-hub: 21종 alt", "계산기 21종" in ko_hub)
check("ko-hub: 양도세 키워드", "양도소득세 계산기" in ko_hub)

en_hub = read(SITE / "en/index.html")
check("en-hub: mortgage-payment 카드", 'href="/en/tools/mortgage-payment/"' in en_hub)
check("en-hub: ListItem 11", '"position": 11' in en_hub and "US Mortgage Payment Calculator" in en_hub)
check("en-hub: Eleven 표기", "Eleven focused tools" in en_hub and "Why these eleven" in en_hub)
check("en-hub: Ten 잔존 없음", "Why these ten" not in en_hub and "All ten are" not in en_hub)

jp_hub = read(SITE / "jp/index.html")
check("jp-hub: ideco-2026 카드", 'href="/jp/tools/ideco-2026/"' in jp_hub)
check("jp-hub: ListItem position 3", '"position": 3' in jp_hub and "iDeCo 2026 掛金上限・節税シミュレーター" in jp_hub)
check("jp-hub: 준비중 문구 제거", "準備中です" not in jp_hub)
check("jp-hub: iDeCo 쇼츠 링크 유지", "youtube.com/shorts/zU8zfAeIieA" in jp_hub)
check("jp-hub: 왜 3가지", "なぜこの3つから始めたのか" in jp_hub)

# Sitemaps
ko_sitemap = read(ROOT / "sitemap.xml")
minidom.parseString(ko_sitemap)
check("ko-sitemap: housing-capital-gains", "<loc>https://neminiss.github.io/jeolse-etf-hub/tools/housing-capital-gains/</loc>" in ko_sitemap)
check("ko-sitemap: lastmod 12-22", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/tools/housing-capital-gains/</loc>\s*<lastmod>2026-12-22</lastmod>", ko_sitemap) is not None)
check("ko-sitemap: 허브 lastmod 12-22", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/</loc>\s*<lastmod>2026-12-22</lastmod>", ko_sitemap) is not None)

root_sitemap = read(SITE / "sitemap.xml")
minidom.parseString(root_sitemap)
for u in ("https://neminiss.github.io/en/tools/mortgage-payment/", "https://neminiss.github.io/jp/tools/ideco-2026/"):
    check(f"root-sitemap: {u}", f"<loc>{u}</loc>" in root_sitemap)
    check(f"root-sitemap: lastmod 12-22 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-22</lastmod>", root_sitemap) is not None)
check("root-sitemap: /jp/ lastmod 12-22", re.search(r"<loc>https://neminiss.github.io/jp/</loc>\s*<lastmod>2026-12-22</lastmod>", root_sitemap) is not None)
check("root-sitemap: /en/ lastmod 12-22", re.search(r"<loc>https://neminiss.github.io/en/</loc>\s*<lastmod>2026-12-22</lastmod>", root_sitemap) is not None)

# llms
ko_llms = read(ROOT / "llms.txt")
root_llms = read(SITE / "llms.txt")
ko_full = read(ROOT / "llms-full.txt")
root_full = read(SITE / "llms-full.txt")
check("ko-llms: 21종 표기", "한국어 계산기 21종" in ko_llms)
check("ko-llms: housing-capital-gains 링크", "https://neminiss.github.io/jeolse-etf-hub/tools/housing-capital-gains/" in ko_llms)
check("root-llms: 21종 표기", "한국어 계산기 21종" in root_llms)
check("root-llms: 글로벌 툴 11종", "글로벌 툴 11종" in root_llms)
check("root-llms: 日本語 3종", "일본어 계산기 3종" in root_llms)
check("root-llms: mortgage 링크", "https://neminiss.github.io/en/tools/mortgage-payment/" in root_llms)
check("root-llms: ideco 링크", "https://neminiss.github.io/jp/tools/ideco-2026/" in root_llms)
check("ko-full: 양도소득세 FAQ 포함", "2027년 양도소득세는 어떻게 달라지나요?" in ko_full)
check("root-full: mortgage FAQ 포함", "How is a monthly mortgage payment calculated?" in root_full)
check("root-full: ideco FAQ 포함", "2026年12月のiDeCo改正で何が変わりましたか？" in root_full)

# gen_llms_txt.py updated in deploy/
gen = read(SITE.parent / "gen_llms_txt.py")
for slug in ("housing-capital-gains", "mortgage-payment", "ideco-2026"):
    check(f"gen_llms_txt: {slug}", slug in gen)

print(f"PASS {len(passes)} / FAIL {len(fails)}")
for name, detail in fails:
    print("FAIL", name, "|", detail)
sys.exit(1 if fails else 0)
