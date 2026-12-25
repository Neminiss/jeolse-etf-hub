#!/usr/bin/env python3
"""2026-12-26 발행분 구조·메타·JSON-LD·FAQ·링크·사이트맵·llms 검증.

대상:
  KO ria-account (RIA 국내시장복귀계좌 양도세 절세 계산기 2026)
  EN hsa-2026 (US HSA Contribution & Triple Tax Advantage Calculator 2026–2027)
  JP gift-tax-2026 (贈与税 2026 計算機 — 暦年課税 vs 相続時精算課税)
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
    ("ko-ria", ROOT / "tools/ria-account/index.html", "https://neminiss.github.io/jeolse-etf-hub/tools/ria-account/", "ko", "ko-KR", "RIA"),
    ("en-hsa", SITE / "en/tools/hsa-2026/index.html", "https://neminiss.github.io/en/tools/hsa-2026/", "en", "en", "HSA"),
    ("jp-gift", SITE / "jp/tools/gift-tax-2026/index.html", "https://neminiss.github.io/jp/tools/gift-tax-2026/", "ja", "ja", "贈与税"),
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


def check_common(tag, path, url, lang, inflang, keyword):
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
    check(f"{tag}: description 키워드 포함", keyword in desc, desc[:50])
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


for tag, path, url, lang, inflang, keyword in TOOL_PAGES:
    h = check_common(tag, path, url, lang, inflang, keyword)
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
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-26", str(app.get("dateModified")))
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
ko = read(ROOT / "tools/ria-account/index.html")
for needle in ("RIA", "국내시장복귀계좌", "제91조의26", "제93조의12", "2026년 12월 31일", "2026.12.31",
               "100%", "80%", "50%", "5,000만원", "250만원", "22%", "20%", "조정비율", "복귀가중치",
               "추징", "0.022%", "2027년 5월", "확정신고", "2025년 12월 23일", "T+1", "12월 29일",
               "예탁금", "농어촌특별세", "1,500만원", "750만원", "110만원", "165만원", "275만원",
               "1,559,400원", "59,400원", "150만원", "1인 합산", "국외상장주식",
               "기본공제", "지방소득세", "2,500만원", "조정비율 = 1"):
    check(f"ko-ria: 핵심 문구 '{needle}'", needle in ko, "")
check("ko-ria: 2027년 매도 공제 없음 안내", "2027년 1월 1일 이후 결제분은 현행법상 RIA 공제 대상이 아닙니다" in ko)
check("ko-ria: 링크프라이스 올크레딧", "m=allcredit" in ko and "sponsored" in ko)
check("ko-ria: 링크프라이스 NICE지키미", "m=mycredit1" in ko)
check("ko-ria: 링크프라이스 한국정보인증", "m=signgate" in ko)
check("ko-ria: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in ko)
check("ko-ria: .aff-box/.aff-btn", 'class="aff-box"' in ko and 'class="aff-btn' in ko)
check("ko-ria: rel=noopener noreferrer sponsored", 'rel="noopener noreferrer sponsored"' in ko)
for link in ("../housing-capital-gains/", "../dividend-etf-tax/", "../salary-net/", "../health-insurance-fee/"):
    check(f"ko-ria: 내부 링크 {link}", link in ko)
check("ko-ria: 계산기 폼", 'id="ria-form"' in ko and 'id="hero-value"' in ko and 'id="detail-body"' in ko
      and 'id="period-body"' in ko and 'id="gain-body"' in ko and 'id="ria-badges"' in ko)
check("ko-ria: window.RIA 노출", "window.RIA" in ko)
check("ko-ria: 애드센스 1개 이상", ko.count("adsbygoogle.js") >= 1)

# ---------------------------------------------------------------- EN specific
en = read(SITE / "en/tools/hsa-2026/index.html")
for needle in ("$4,400", "$8,750", "$4,500", "$9,000", "$1,000", "$1,700", "$3,400", "$8,500", "$17,000",
               "$1,750", "$3,500", "$8,700", "$17,400", "Rev. Proc. 2025-19", "Rev. Proc. 2026-24", "7.65%",
               "22%", "catch-up", "HDHP", "triple tax", "$150", "$300", "20%", "6%", "Publication 969",
               "Notice 2026-5", "OBBBA", "April 15", "last-month rule", "Medicare", "no required minimum distributions",
               "OBBBA section 71308", "$184,500", "$192,300", "direct primary care"):
    check(f"en-hsa: 핵심 문구 '{needle}'", needle in en)
check("en-hsa: 파트너 카드 없음(제휴 미승인)", "partner-card" not in en)
for link in ("/en/tools/401k-retirement/", "/en/tools/roth-ira/", "/en/tools/paycheck-net/",
             "/en/tools/social-security-2027/", "/en/tools/capital-gains-tax/"):
    check(f"en-hsa: 내부 링크 {link}", link in en)
check("en-hsa: 계산기 폼", 'id="calcForm"' in en and 'id="finalBalance"' in en and 'id="limitValue"' in en
      and 'id="savingsValue"' in en and 'id="hdhpValue"' in en and 'id="roomValue"' in en
      and 'id="growthBody"' in en and 'id="scenarioBody"' in en)
check("en-hsa: window.HSA 노출", "window.HSA" in en)
check("en-hsa: 2026 vs 2027 표", "2026 vs 2027 HSA and HDHP limits" in en)

# ---------------------------------------------------------------- JP specific
jp = read(SITE / "jp/tools/gift-tax-2026/index.html")
for needle in ("贈与税", "暦年課税", "相続時精算課税", "基礎控除", "110万円", "2,500万円", "20%", "18歳", "60歳",
               "特例税率", "一般税率", "10%", "55%", "177万円", "0円", "890万円", "1,000万円", "翌年2月1日",
               "3月15日", "相続時精算課税選択届出書", "7年", "3年", "No.4408", "No.4103", "令和8年",
               "1,000円未満", "100円未満", "住宅取得等資金", "教育資金", "結婚・子育て資金", "178万円",
               "231万円", "48万5,000円", "4,500万円", "640万円", "1,000万円の一括贈与"):
    check(f"jp-gift: 핵심 문구 '{needle}'", needle in jp, "")
check("jp-gift: JP-07 쇼츠 링크 (2곳 이상)", jp.count("youtube.com/shorts/BIzazhtJsAI") >= 2, str(jp.count("youtube.com/shorts/BIzazhtJsAI")))
check("jp-gift: 쇼츠 제목 문구", "暦年課税なら177万円・相続時精算課税なら0円" in jp)
check("jp-gift: Amazon 검색 링크", "amazon.co.jp/s?k=" in jp and "tag=moneysetsuzei-22" in jp)
check("jp-gift: Amazon 검색어 贈与税 相続時精算課税 本", "%E8%B4%88%E4%B8%8E%E7%A8%8E%20%E7%9B%B8%E7%B6%9A%E6%99%82%E7%B2%BE%E7%AE%97%E8%AA%B2%E7%A8%8E%20%E6%9C%AC" in jp)
check("jp-gift: PR 고지", "※ 本ページはプロモーション（PR・広告）を含みます" in jp)
check("jp-gift: Amazon 어소시에이트 고지", "Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。" in jp)
check("jp-gift: 금지어 ポイント還元 없음", "ポイント還元" not in jp)
check("jp-gift: TradingView 카드", "aff_id=1178378" in jp)
check("jp-gift: disclosure-footer", "disclosure-footer" in jp and "アフィリエイトリンク" in jp)
for link in ("/jp/tools/nisa-2026/", "/jp/tools/furusato-tax/", "/jp/tools/ideco-2026/",
             "/jp/tools/medical-deduction-2026/", "/jp/tools/take-home-pay-2026/",
             "/jp/tools/housing-loan-deduction-2026/"):
    check(f"jp-gift: 내부 링크 {link}", link in jp)
check("jp-gift: 계산기 폼", 'id="calcForm"' in jp and 'id="gift"' in jp and 'id="keiTax"' in jp
      and 'id="kpiTaxable"' in jp and 'id="kpiSozoku"' in jp and 'id="kpiAdd"' in jp
      and 'id="giftBody"' in jp and 'id="verdict"' in jp)
check("jp-gift: window.GIFT 노출", "window.GIFT" in jp)

# ---------------------------------------------------------------- Hubs
ko_hub = read(ROOT / "index.html")
check("ko-hub: ria-account 카드", 'href="tools/ria-account/"' in ko_hub)
check("ko-hub: ria-account 링크 2곳 이상(카드+탭)", ko_hub.count('href="tools/ria-account/"') >= 2, str(ko_hub.count('href="tools/ria-account/"')))
check("ko-hub: JSON-LD 항목", "tools/ria-account/#app" in ko_hub)
check("ko-hub: 스물다섯 가지 표기", "스물다섯 가지" in ko_hub)
check("ko-hub: 25종 alt", "계산기 25종" in ko_hub)
check("ko-hub: 스물네 가지 잔존 없음", "스물네 가지" not in ko_hub and "계산기 24종" not in ko_hub)

en_hub = read(SITE / "en/index.html")
check("en-hub: hsa-2026 카드", 'href="/en/tools/hsa-2026/"' in en_hub)
check("en-hub: ListItem 15", '"position": 15' in en_hub and "US HSA Contribution & Triple Tax Advantage Calculator" in en_hub)
check("en-hub: Fifteen 표기", "Fifteen focused tools" in en_hub and "Why these fifteen" in en_hub and "All fifteen are" in en_hub)
check("en-hub: Fourteen 잔존 없음", "Fourteen" not in en_hub and "fourteen" not in en_hub)

jp_hub = read(SITE / "jp/index.html")
check("jp-hub: gift-tax-2026 카드", 'href="/jp/tools/gift-tax-2026/"' in jp_hub)
check("jp-hub: ListItem position 7", '"position": 7' in jp_hub and "贈与税 2026 計算機（暦年課税 vs 相続時精算課税）" in jp_hub)
check("jp-hub: 왜 7つ 표기", "なぜこの7つから始めたのか" in jp_hub and "この6つ" not in jp_hub)
check("jp-hub: JP-07 쇼츠 링크", "youtube.com/shorts/BIzazhtJsAI" in jp_hub)
check("jp-hub: 기존 쇼츠 링크 유지", "youtube.com/shorts/l-lvj53-Hlk" in jp_hub and "youtube.com/shorts/Dk00zhO_ZjQ" in jp_hub
      and "youtube.com/shorts/zU8zfAeIieA" in jp_hub and "youtube.com/shorts/COqqWYz0a7Q" in jp_hub)
check("jp-hub: 贈与税 메타", "贈与税 2026" in jp_hub)

# ---------------------------------------------------------------- Sitemaps
ko_sitemap = read(ROOT / "sitemap.xml")
minidom.parseString(ko_sitemap)
check("ko-sitemap: ria-account", "<loc>https://neminiss.github.io/jeolse-etf-hub/tools/ria-account/</loc>" in ko_sitemap)
check("ko-sitemap: lastmod 12-26", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/tools/ria-account/</loc>\s*<lastmod>2026-12-26</lastmod>", ko_sitemap) is not None)
check("ko-sitemap: 허브 lastmod 12-26", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/</loc>\s*<lastmod>2026-12-26</lastmod>", ko_sitemap) is not None)

root_sitemap = read(SITE / "sitemap.xml")
minidom.parseString(root_sitemap)
for u in ("https://neminiss.github.io/en/tools/hsa-2026/", "https://neminiss.github.io/jp/tools/gift-tax-2026/"):
    check(f"root-sitemap: {u}", f"<loc>{u}</loc>" in root_sitemap)
    check(f"root-sitemap: lastmod 12-26 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-26</lastmod>", root_sitemap) is not None)
for u in ("https://neminiss.github.io/en/", "https://neminiss.github.io/jp/"):
    check(f"root-sitemap: lastmod 12-26 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-26</lastmod>", root_sitemap) is not None)

# ---------------------------------------------------------------- llms
ko_llms = read(ROOT / "llms.txt")
root_llms = read(SITE / "llms.txt")
ko_full = read(ROOT / "llms-full.txt")
root_full = read(SITE / "llms-full.txt")
check("ko-llms: 25종 표기", "한국어 계산기 25종" in ko_llms)
check("ko-llms: ria-account 링크", "https://neminiss.github.io/jeolse-etf-hub/tools/ria-account/" in ko_llms)
check("ko-llms: 日本語 7종", "日本語ツール (7종)" in ko_llms)
check("root-llms: 25종 표기", "한국어 계산기 25종" in root_llms)
check("root-llms: 글로벌 툴 15종", "글로벌 툴 15종" in root_llms)
check("root-llms: 일본어 계산기 7종", "일본어 계산기 7종" in root_llms)
check("root-llms: hsa-2026 링크", "https://neminiss.github.io/en/tools/hsa-2026/" in root_llms)
check("root-llms: gift-tax-2026 링크", "https://neminiss.github.io/jp/tools/gift-tax-2026/" in root_llms)
check("root-llms: 贈与税 표기", "贈与税" in root_llms)
check("ko-full: RIA FAQ 포함", "RIA(국내시장복귀계좌)란 무엇인가요?" in ko_full)
check("root-full: HSA FAQ 포함", "What are the HSA contribution limits for 2026 and 2027?" in root_full)
check("root-full: 贈与税 FAQ 포함", "相続時精算課税とはどんな制度ですか？" in root_full)

gen = read(SITE.parent / "gen_llms_txt.py")
for slug in ("ria-account", "hsa-2026", "gift-tax-2026"):
    check(f"gen_llms_txt: {slug}", slug in gen)

print(f"PASS {len(passes)} / FAIL {len(fails)}")
for name, detail in fails:
    print("FAIL", name, "|", detail)
sys.exit(1 if fails else 0)
