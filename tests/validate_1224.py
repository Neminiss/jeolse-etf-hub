#!/usr/bin/env python3
"""2026-12-24 발행분 구조·메타·JSON-LD·FAQ·링크·사이트맵·llms 검증.

대상:
  KO comprehensive-real-estate-tax (2026·2027 종합부동산세)
  EN roth-ira (US Roth IRA Growth & Income Limit 2026–2027)
  JP take-home-pay-2026 (手取り計算 2026 令和8年分)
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
    ("ko-cret", ROOT / "tools/comprehensive-real-estate-tax/index.html", "https://neminiss.github.io/jeolse-etf-hub/tools/comprehensive-real-estate-tax/", "ko", "ko-KR"),
    ("en-roth", SITE / "en/tools/roth-ira/index.html", "https://neminiss.github.io/en/tools/roth-ira/", "en", "en"),
    ("jp-tedori", SITE / "jp/tools/take-home-pay-2026/index.html", "https://neminiss.github.io/jp/tools/take-home-pay-2026/", "ja", "ja"),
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
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-24", str(app.get("dateModified")))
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
ko = read(ROOT / "tools/comprehensive-real-estate-tax/index.html")
for needle in ("종합부동산세", "종부세", "공정시장가액비율", "60%", "12억", "9억", "14억", "재산세 중복분",
               "고령자", "장기보유", "거주기간", "80%", "세부담 상한", "150%", "농어촌특별세", "20%",
               "부부 공동명의", "단독명의", "0.5%", "2.7%", "5.0%", "800만원", "법률 제22153호", "70%",
               "3주택", "1세대 1주택", "조정대상지역", "12월 15일", "250만원"):
    check(f"ko-cret: 핵심 문구 '{needle}'", needle in ko)
check("ko-cret: 링크프라이스 올크레딧", "m=allcredit" in ko and "sponsored" in ko)
check("ko-cret: 링크프라이스 NICE지키미", "m=mycredit1" in ko)
check("ko-cret: 링크프라이스 한국정보인증", "m=signgate" in ko)
check("ko-cret: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in ko)
check("ko-cret: .aff-box/.aff-btn", 'class="aff-box"' in ko and 'class="aff-btn' in ko)
check("ko-cret: rel=noopener noreferrer sponsored", 'rel="noopener noreferrer sponsored"' in ko)
for link in ("../housing-capital-gains/", "../rent-vs-buy/", "../inheritance-tax/", "../real-estate-fee/"):
    check(f"ko-cret: 내부 링크 {link}", link in ko)
check("ko-cret: 계산기 폼", 'id="cret-form"' in ko and 'id="hero-value"' in ko and 'id="detail-body"' in ko
      and 'id="title-body"' in ko and 'id="year-body"' in ko and 'id="price-body"' in ko)
check("ko-cret: window.CRET 노출", "window.CRET" in ko)
check("ko-cret: 애드센스 1개 이상", ko.count("adsbygoogle.js") >= 1)

# ---------------------------------------------------------------- EN specific
en = read(SITE / "en/tools/roth-ira/index.html")
for needle in ("$7,500", "$1,100", "$8,600", "$153,000", "$168,000", "$158,000", "$173,000",
               "$242,000", "$252,000", "$250,000", "$260,000", "Notice 2025-67", "Notice 2026-66",
               "backdoor Roth", "pro-rata", "Form 8606", "Traditional IRA", "taxable brokerage",
               "phase-out", "modified AGI", "MAGI", "59½", "five-year", "earned income"):
    check(f"en-roth: 핵심 문구 '{needle}'", needle in en)
check("en-roth: 파트너 카드 없음(제휴 미승인)", "partner-card" not in en)
for link in ("/en/tools/401k-retirement/", "/en/tools/paycheck-net/", "/en/tools/capital-gains-tax/", "/en/tools/mortgage-payment/"):
    check(f"en-roth: 내부 링크 {link}", link in en)
check("en-roth: 계산기 폼", 'id="calcForm"' in en and 'id="finalBalance"' in en and 'id="yearBody"' in en
      and 'id="compareBody"' in en and 'id="phaseBody"' in en and 'id="allowed"' in en)
check("en-roth: window.ROTH 노출", "window.ROTH" in en)

# ---------------------------------------------------------------- JP specific
jp = read(SITE / "jp/tools/take-home-pay-2026/index.html")
for needle in ("手取り", "年収500万円", "394万円", "392万", "74万円", "104万円", "67万円", "62万円", "43万円",
               "9.85%", "0.23%", "1.62%", "18.3%", "0.5%", "復興特別所得税", "1.021", "調整控除", "均等割",
               "子ども・子育て支援金", "協会けんぽ", "厚生年金", "雇用保険", "介護保険", "標準報酬月額",
               "特定扶養", "配偶者控除", "令和8年", "給与所得控除", "基礎控除"):
    check(f"jp-tedori: 핵심 문구 '{needle}'", needle in jp)
check("jp-tedori: JP-05 쇼츠 링크 (2곳 이상)", jp.count("youtube.com/shorts/4q8nWjoSHyA") >= 2, str(jp.count("youtube.com/shorts/4q8nWjoSHyA")))
check("jp-tedori: 쇼츠 제목", "年収500万円の手取りは392万円" in jp)
for link in ("/jp/tools/nisa-2026/", "/jp/tools/furusato-tax/", "/jp/tools/ideco-2026/", "/jp/tools/medical-deduction-2026/"):
    check(f"jp-tedori: 내부 링크 {link}", link in jp)
check("jp-tedori: 계산기 폼", 'id="calcForm"' in jp and 'id="takeHome"' in jp and 'id="breakdownBody"' in jp
      and 'id="incomeBody"' in jp and 'id="pref"' in jp)
check("jp-tedori: window.TEDORI 노출", "window.TEDORI" in jp)
check("jp-tedori: 47도도부현 목록", jp.count('["') >= 47)

# ---------------------------------------------------------------- Hubs
ko_hub = read(ROOT / "index.html")
check("ko-hub: comprehensive-real-estate-tax 카드", 'href="tools/comprehensive-real-estate-tax/"' in ko_hub)
check("ko-hub: JSON-LD 항목", "tools/comprehensive-real-estate-tax/#app" in ko_hub)
check("ko-hub: 스물세 가지 표기", "스물세 가지" in ko_hub)
check("ko-hub: 23종 alt", "계산기 23종" in ko_hub)
check("ko-hub: 스물두 가지 잔존 없음", "스물두 가지" not in ko_hub and "계산기 22종" not in ko_hub)

en_hub = read(SITE / "en/index.html")
check("en-hub: roth-ira 카드", 'href="/en/tools/roth-ira/"' in en_hub)
check("en-hub: ListItem 13", '"position": 13' in en_hub and "Roth IRA Growth & Income Limit Calculator" in en_hub)
check("en-hub: Thirteen 표기", "Thirteen focused tools" in en_hub and "Why these thirteen" in en_hub and "All thirteen are" in en_hub)
check("en-hub: Twelve 잔존 없음", "Twelve focused" not in en_hub and "Why these twelve" not in en_hub and "All twelve" not in en_hub and "Twelve calculators" not in en_hub and "Twelve free" not in en_hub)

jp_hub = read(SITE / "jp/index.html")
check("jp-hub: take-home-pay-2026 카드", 'href="/jp/tools/take-home-pay-2026/"' in jp_hub)
check("jp-hub: ListItem position 5", '"position": 5' in jp_hub and "手取り計算 2026 シミュレーター" in jp_hub)
check("jp-hub: 왜 5가지 표기", "なぜこの5つから始めたのか" in jp_hub)
check("jp-hub: JP-05 쇼츠 링크", "youtube.com/shorts/4q8nWjoSHyA" in jp_hub)
check("jp-hub: 기존 쇼츠 링크 유지", "youtube.com/shorts/Dk00zhO_ZjQ" in jp_hub and "youtube.com/shorts/zU8zfAeIieA" in jp_hub and "youtube.com/shorts/COqqWYz0a7Q" in jp_hub)

# ---------------------------------------------------------------- Sitemaps
ko_sitemap = read(ROOT / "sitemap.xml")
minidom.parseString(ko_sitemap)
check("ko-sitemap: comprehensive-real-estate-tax", "<loc>https://neminiss.github.io/jeolse-etf-hub/tools/comprehensive-real-estate-tax/</loc>" in ko_sitemap)
check("ko-sitemap: lastmod 12-24", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/tools/comprehensive-real-estate-tax/</loc>\s*<lastmod>2026-12-24</lastmod>", ko_sitemap) is not None)
check("ko-sitemap: 허브 lastmod 12-24", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/</loc>\s*<lastmod>2026-12-24</lastmod>", ko_sitemap) is not None)

root_sitemap = read(SITE / "sitemap.xml")
minidom.parseString(root_sitemap)
for u in ("https://neminiss.github.io/en/tools/roth-ira/", "https://neminiss.github.io/jp/tools/take-home-pay-2026/"):
    check(f"root-sitemap: {u}", f"<loc>{u}</loc>" in root_sitemap)
    check(f"root-sitemap: lastmod 12-24 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-24</lastmod>", root_sitemap) is not None)
for u in ("https://neminiss.github.io/", "https://neminiss.github.io/en/", "https://neminiss.github.io/jp/"):
    check(f"root-sitemap: lastmod 12-24 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-24</lastmod>", root_sitemap) is not None)

# ---------------------------------------------------------------- llms
ko_llms = read(ROOT / "llms.txt")
root_llms = read(SITE / "llms.txt")
ko_full = read(ROOT / "llms-full.txt")
root_full = read(SITE / "llms-full.txt")
check("ko-llms: 23종 표기", "한국어 계산기 23종" in ko_llms)
check("ko-llms: comprehensive-real-estate-tax 링크", "https://neminiss.github.io/jeolse-etf-hub/tools/comprehensive-real-estate-tax/" in ko_llms)
check("ko-llms: 日本語 5종", "日本語ツール (5종)" in ko_llms)
check("root-llms: 23종 표기", "한국어 계산기 23종" in root_llms)
check("root-llms: 글로벌 툴 13종", "글로벌 툴 13종" in root_llms)
check("root-llms: 일본어 계산기 5종", "일본어 계산기 5종" in root_llms)
check("root-llms: roth-ira 링크", "https://neminiss.github.io/en/tools/roth-ira/" in root_llms)
check("root-llms: take-home-pay-2026 링크", "https://neminiss.github.io/jp/tools/take-home-pay-2026/" in root_llms)
check("root-llms: 손세정 5종 표기", "手取り計算" in root_llms)
check("ko-full: 종부세 FAQ 포함", "종합부동산세는 누가 내나요?" in ko_full)
check("root-full: roth FAQ 포함", "What is the Roth IRA contribution limit for 2026 and 2027?" in root_full)
check("root-full: tedori FAQ 포함", "年収500万円の手取りはいくらですか？" in root_full)

gen = read(SITE.parent / "gen_llms_txt.py")
for slug in ("comprehensive-real-estate-tax", "roth-ira", "take-home-pay-2026"):
    check(f"gen_llms_txt: {slug}", slug in gen)

print(f"PASS {len(passes)} / FAIL {len(fails)}")
for name, detail in fails:
    print("FAIL", name, "|", detail)
sys.exit(1 if fails else 0)
