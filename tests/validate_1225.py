#!/usr/bin/env python3
"""2026-12-25 발행분 구조·메타·JSON-LD·FAQ·링크·사이트맵·llms 검증.

대상:
  KO health-insurance-fee (2026·2027 건강보험료·장기요양보험료·피부양자)
  EN social-security-2027 (US Social Security Benefits & 2027 COLA)
  JP housing-loan-deduction-2026 (住宅ローン控除 2026)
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
    ("ko-hi", ROOT / "tools/health-insurance-fee/index.html", "https://neminiss.github.io/jeolse-etf-hub/tools/health-insurance-fee/", "ko", "ko-KR"),
    ("en-ssa", SITE / "en/tools/social-security-2027/index.html", "https://neminiss.github.io/en/tools/social-security-2027/", "en", "en"),
    ("jp-juko", SITE / "jp/tools/housing-loan-deduction-2026/index.html", "https://neminiss.github.io/jp/tools/housing-loan-deduction-2026/", "ja", "ja"),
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
    check(f"{tag}: description Social/健康/住宅 포함", any(w in desc for w in ("건강보험료", "Social Security", "住宅ローン控除")), desc[:40])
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
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-25", str(app.get("dateModified")))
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
ko = read(ROOT / "tools/health-insurance-fee/index.html")
for needle in ("건강보험료", "장기요양보험료", "7.19%", "3.595%", "0.9448%", "0.9994%", "13.14%", "13.90%",
               "211.5원", "20,160원", "4,591,740원", "9,183,480원", "2,000만원", "5.4억원", "1.8억원", "9억원",
               "1,000만원", "36개월", "임의계속가입", "피부양자", "보수 외 소득", "재산등급", "별표 4",
               "제2025-222호", "7.19%로 동결", "5.78%", "1,000만원 이하", "50% 경감", "사업자등록"):
    check(f"ko-hi: 핵심 문구 '{needle}'", needle in ko)
check("ko-hi: 링크프라이스 올크레딧", "m=allcredit" in ko and "sponsored" in ko)
check("ko-hi: 링크프라이스 NICE지키미", "m=mycredit1" in ko)
check("ko-hi: 링크프라이스 한국정보인증", "m=signgate" in ko)
check("ko-hi: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in ko)
check("ko-hi: .aff-box/.aff-btn", 'class="aff-box"' in ko and 'class="aff-btn' in ko)
check("ko-hi: rel=noopener noreferrer sponsored", 'rel="noopener noreferrer sponsored"' in ko)
for link in ("../salary-net/", "../national-pension/", "../dividend-etf-tax/", "../health-checkup/"):
    check(f"ko-hi: 내부 링크 {link}", link in ko)
check("ko-hi: 계산기 폼", 'id="hi-form"' in ko and 'id="hero-value"' in ko and 'id="detail-body"' in ko
      and 'id="salary-body"' in ko and 'id="regional-body"' in ko and 'id="example-body"' in ko)
check("ko-hi: window.HI 노출", "window.HI" in ko)
check("ko-hi: 애드센스 1개 이상", ko.count("adsbygoogle.js") >= 1)

# ---------------------------------------------------------------- EN specific
en = read(SITE / "en/tools/social-security-2027/index.html")
for needle in ("$1,340", "$8,077", "$1,286", "$7,749", "3.6%", "2.8%", "$4,188", "$4,152", "$184,500", "$192,300",
               "$25,560", "$67,920", "$24,480", "$65,160", "$1,970", "$1,890", "$25,000", "$34,000", "$32,000",
               "$44,000", "break-even", "spousal", "full retirement age", "70%", "124%", "78.7", "82.5", "80.4",
               "October 14, 2026", "CPI-W", "PIA", "AIME", "delayed retirement credits", "earnings test",
               "taxable", "Social Security Fairness Act", "my Social Security"):
    check(f"en-ssa: 핵심 문구 '{needle}'", needle in en)
check("en-ssa: 파트너 카드 없음(제휴 미승인)", "partner-card" not in en)
for link in ("/en/tools/401k-retirement/", "/en/tools/roth-ira/", "/en/tools/paycheck-net/", "/en/tools/capital-gains-tax/", "/en/tools/mortgage-payment/"):
    check(f"en-ssa: 내부 링크 {link}", link in en)
check("en-ssa: 계산기 폼", 'id="calcForm"' in en and 'id="finalBalance"' in en and 'id="claimBody"' in en
      and 'id="breakEvenBody"' in en and 'id="taxBody"' in en and 'id="piaValue"' in en)
check("en-ssa: window.SSA 노출", "window.SSA" in en)

# ---------------------------------------------------------------- JP specific
jp = read(SITE / "jp/tools/housing-loan-deduction-2026/index.html")
for needle in ("住宅ローン控除", "0.7%", "13年", "35万円", "5,000万円", "4,500万円", "3,500万円", "2,000万円", "3,000万円",
               "14万円", "21万円", "31.5万円", "24.5万円", "子育て世帯", "若者夫婦世帯", "省エネ基準適合住宅",
               "ZEH水準", "認定長期優良", "低炭素", "10年", "9.75万円", "100円未満", "令和8年度", "2028", "40㎡",
               "50㎡", "2,000万円以下", "1,000万円以下", "年末残高", "住民税", "確定申告", "年末調整"):
    check(f"jp-juko: 핵심 문구 '{needle}'", needle in jp)
check("jp-juko: JP-06 쇼츠 링크 (2곳 이상)", jp.count("youtube.com/shorts/l-lvj53-Hlk") >= 2, str(jp.count("youtube.com/shorts/l-lvj53-Hlk")))
check("jp-juko: 쇼츠 제목 문구", "最大年35万円・13年" in jp)
check("jp-juko: Amazon 검색 링크", "amazon.co.jp/s?k=" in jp and "tag=moneysetsuzei-22" in jp)
check("jp-juko: Amazon 검색어 住宅ローン 控除 本", "%E4%BD%8F%E5%AE%85%E3%83%AD%E3%83%BC%E3%83%B3%20%E6%8E%A7%E9%99%A4%20%E6%9C%AC" in jp)
check("jp-juko: PR 고지", "※ 本ページはプロモーション（PR・広告）を含みます" in jp)
check("jp-juko: Amazon 어소시에이트 고지", "Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。" in jp)
check("jp-juko: 금지어 ポイント還元 없음", "ポイント還元" not in jp)
check("jp-juko: TradingView 카드", "aff_id=1178378" in jp)
for link in ("/jp/tools/nisa-2026/", "/jp/tools/furusato-tax/", "/jp/tools/ideco-2026/", "/jp/tools/medical-deduction-2026/", "/jp/tools/take-home-pay-2026/"):
    check(f"jp-juko: 내부 링크 {link}", link in jp)
check("jp-juko: 계산기 폼", 'id="calcForm"' in jp and 'id="firstDeduction"' in jp and 'id="yearBody"' in jp
      and 'id="loanBody"' in jp and 'id="limitValue"' in jp)
check("jp-juko: window.JUKO 노출", "window.JUKO" in jp)

# ---------------------------------------------------------------- Hubs
ko_hub = read(ROOT / "index.html")
check("ko-hub: health-insurance-fee 카드", 'href="tools/health-insurance-fee/"' in ko_hub)
check("ko-hub: JSON-LD 항목", "tools/health-insurance-fee/#app" in ko_hub)
check("ko-hub: 스물네 가지 표기", "스물네 가지" in ko_hub)
check("ko-hub: 24종 alt", "계산기 24종" in ko_hub)
check("ko-hub: 스물세 가지 잔존 없음", "스물세 가지" not in ko_hub and "계산기 23종" not in ko_hub)

en_hub = read(SITE / "en/index.html")
check("en-hub: social-security-2027 카드", 'href="/en/tools/social-security-2027/"' in en_hub)
check("en-hub: ListItem 14", '"position": 14' in en_hub and "US Social Security Benefits & 2027 COLA Calculator" in en_hub)
check("en-hub: Fourteen 표기", "Fourteen focused tools" in en_hub and "Why these fourteen" in en_hub and "All fourteen are" in en_hub)
check("en-hub: Thirteen 잔존 없음", "Thirteen" not in en_hub and "thirteen" not in en_hub)

jp_hub = read(SITE / "jp/index.html")
check("jp-hub: housing-loan-deduction-2026 카드", 'href="/jp/tools/housing-loan-deduction-2026/"' in jp_hub)
check("jp-hub: ListItem position 6", '"position": 6' in jp_hub and "住宅ローン控除 2026 節税シミュレーター" in jp_hub)
check("jp-hub: 왜 6가지 표기", "なぜこの6つから始めたのか" in jp_hub)
check("jp-hub: JP-06 쇼츠 링크", "youtube.com/shorts/l-lvj53-Hlk" in jp_hub)
check("jp-hub: 기존 쇼츠 링크 유지", "youtube.com/shorts/4q8nWjoSHyA" in jp_hub and "youtube.com/shorts/Dk00zhO_ZjQ" in jp_hub and "youtube.com/shorts/zU8zfAeIieA" in jp_hub and "youtube.com/shorts/COqqWYz0a7Q" in jp_hub)
check("jp-hub: 住宅ローン控除 메타", "住宅ローン控除 2026" in jp_hub)

# ---------------------------------------------------------------- Sitemaps
ko_sitemap = read(ROOT / "sitemap.xml")
minidom.parseString(ko_sitemap)
check("ko-sitemap: health-insurance-fee", "<loc>https://neminiss.github.io/jeolse-etf-hub/tools/health-insurance-fee/</loc>" in ko_sitemap)
check("ko-sitemap: lastmod 12-25", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/tools/health-insurance-fee/</loc>\s*<lastmod>2026-12-25</lastmod>", ko_sitemap) is not None)
check("ko-sitemap: 허브 lastmod 12-25", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/</loc>\s*<lastmod>2026-12-25</lastmod>", ko_sitemap) is not None)

root_sitemap = read(SITE / "sitemap.xml")
minidom.parseString(root_sitemap)
for u in ("https://neminiss.github.io/en/tools/social-security-2027/", "https://neminiss.github.io/jp/tools/housing-loan-deduction-2026/"):
    check(f"root-sitemap: {u}", f"<loc>{u}</loc>" in root_sitemap)
    check(f"root-sitemap: lastmod 12-25 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-25</lastmod>", root_sitemap) is not None)
for u in ("https://neminiss.github.io/en/", "https://neminiss.github.io/jp/"):
    check(f"root-sitemap: lastmod 12-25 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-25</lastmod>", root_sitemap) is not None)

# ---------------------------------------------------------------- llms
ko_llms = read(ROOT / "llms.txt")
root_llms = read(SITE / "llms.txt")
ko_full = read(ROOT / "llms-full.txt")
root_full = read(SITE / "llms-full.txt")
check("ko-llms: 24종 표기", "한국어 계산기 24종" in ko_llms)
check("ko-llms: health-insurance-fee 링크", "https://neminiss.github.io/jeolse-etf-hub/tools/health-insurance-fee/" in ko_llms)
check("ko-llms: 日本語 6종", "日本語ツール (6종)" in ko_llms)
check("root-llms: 24종 표기", "한국어 계산기 24종" in root_llms)
check("root-llms: 글로벌 툴 14종", "글로벌 툴 14종" in root_llms)
check("root-llms: 일본어 계산기 6종", "일본어 계산기 6종" in root_llms)
check("root-llms: social-security-2027 링크", "https://neminiss.github.io/en/tools/social-security-2027/" in root_llms)
check("root-llms: housing-loan-deduction-2026 링크", "https://neminiss.github.io/jp/tools/housing-loan-deduction-2026/" in root_llms)
check("root-llms: 住宅ローン控除 표기", "住宅ローン控除" in root_llms)
check("ko-full: 건강보험 FAQ 포함", "2026년·2027년 건강보험료율은 얼마인가요?" in ko_full)
check("root-full: Social Security FAQ 포함", "What is the 2027 Social Security COLA and how much will benefits rise?" in root_full)
check("root-full: 住宅ローン控除 FAQ 포함", "2026年（令和8年）入居の住宅ローン控除はいくらですか？" in root_full)

gen = read(SITE.parent / "gen_llms_txt.py")
for slug in ("health-insurance-fee", "social-security-2027", "housing-loan-deduction-2026"):
    check(f"gen_llms_txt: {slug}", slug in gen)

print(f"PASS {len(passes)} / FAIL {len(fails)}")
for name, detail in fails:
    print("FAIL", name, "|", detail)
sys.exit(1 if fails else 0)
