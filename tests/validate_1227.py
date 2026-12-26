#!/usr/bin/env python3
"""2026-12-27 발행분 구조·메타·JSON-LD·FAQ·링크·사이트맵·llms 검증.

대상:
  KO pension-saving-irp (연금저축·IRP 세액공제 계산기 2026 — 900만원 한도·연금소득세 vs 중도해지 16.5%)
  EN hdhp-vs-ppo (US HDHP vs PPO & HSA/FSA Total Healthcare Cost Calculator 2026–2027)
  JP inheritance-tax-2026 (相続税 2026 計算機 — 基礎控除·配偶者の税額軽減·法定相続人別早見表)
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
    ("ko-pension", ROOT / "tools/pension-saving-irp/index.html", "https://neminiss.github.io/jeolse-etf-hub/tools/pension-saving-irp/", "ko", "ko-KR", "연금저축"),
    ("en-hdhp", SITE / "en/tools/hdhp-vs-ppo/index.html", "https://neminiss.github.io/en/tools/hdhp-vs-ppo/", "en", "en", "HDHP vs PPO"),
    ("jp-inherit", SITE / "jp/tools/inheritance-tax-2026/index.html", "https://neminiss.github.io/jp/tools/inheritance-tax-2026/", "ja", "ja", "相続税"),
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
    check(f"{tag}: description 키워드 포함", keyword in desc, desc[:60])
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
        check(f"{tag}: dateModified", app.get("dateModified") == "2026-12-27", str(app.get("dateModified")))
        check(f"{tag}: inLanguage", app.get("inLanguage") == inflang, str(app.get("inLanguage")))
        check(f"{tag}: featureList 5+", len(app.get("featureList", [])) >= 5, str(len(app.get("featureList", []))))
        faq = [n for n in ns if n.get("@type") == "FAQPage"][0]
        qs = [q["name"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 5개 이상", len(qs) >= 5, str(len(qs)))
        answers = [q["acceptedAnswer"]["text"] for q in faq["mainEntity"]]
        check(f"{tag}: JSON-LD FAQ 답변 비어있지 않음", all(len(a) > 30 for a in answers))
        bc = [n for n in ns if n.get("@type") == "BreadcrumbList"][0]
        check(f"{tag}: Breadcrumb 2단계", len(bc["itemListElement"]) == 2, str(len(bc["itemListElement"])))
        # FAQ 본문 텍스트와 JSON-LD 답변 일치
        body_blocks = re.findall(r"<details>\s*<summary>(.*?)</summary>(.*?)</details>", h, re.S)
        body_pairs = {clean_text(q): clean_text(a) for q, a in body_blocks}
        same_ans = all(body_pairs.get(q["name"], "").replace(" ", "") == clean_text(q["acceptedAnswer"]["text"]).replace(" ", "") for q in faq["mainEntity"])
        check(f"{tag}: FAQ 답변 본문 일치", same_ans)
    except Exception as exc:  # noqa: BLE001
        check(f"{tag}: JSON-LD 예외 없음", False, repr(exc))
        qs = []
    details = re.findall(r"<details>\s*<summary>(.*?)</summary>", h, re.S)
    details = [clean_text(d) for d in details]
    check(f"{tag}: 본문 FAQ 5개 이상", len(details) >= 5, str(len(details)))
    check(f"{tag}: FAQ 문항 일치", set(details) == set(qs), f"body={len(details)} jsonld={len(qs)}")

# ---------------------------------------------------------------- KO specific
ko = read(ROOT / "tools/pension-saving-irp/index.html")
for needle in ("연금저축", "IRP", "900만원", "600만원", "16.5%", "13.2%",
               "5,500만원", "4,500만원", "ISA", "300만원", "60일", "1,200만원", "3.3%", "4.4%", "5.5%",
               "연금소득세", "중도해지", "12월 31일", "1,500만원", "1,800만원", "2027", "청년", "15%",
               "소득세법 제59조의3", "시행령 제40조의2", "종신형", "120%", "산출세액", "기타소득세",
               "과세제외금액", "부득이한 사유", "D-4", "2026년 12월 27일", "198만원",
               "158만 4,000원", "148만 5,000원", "118만 8,000원", "29만 7,000원", "128만 7,000원"):
    check(f"ko-pension: 핵심 문구 '{needle}'", needle in ko, "")
check("ko-pension: 링크프라이스 올크레딧", "m=allcredit" in ko and "sponsored" in ko)
check("ko-pension: 링크프라이스 NICE지키미", "m=mycredit1" in ko)
check("ko-pension: 링크프라이스 한국정보인증", "m=signgate" in ko)
check("ko-pension: 대가성 문구", "이 페이지의 제휴 링크를 통해 이용 시 일정 수수료를 지급받을 수 있습니다." in ko)
check("ko-pension: .aff-box/.aff-btn", 'class="aff-box"' in ko and 'class="aff-btn' in ko)
check("ko-pension: rel=noopener noreferrer sponsored", 'rel="noopener noreferrer sponsored"' in ko)
for link in ("../year-end-tax/", "../salary-net/", "../dividend-etf-tax/", "../health-insurance-fee/"):
    check(f"ko-pension: 내부 링크 {link}", link in ko)
check("ko-pension: 계산기 폼", 'id="pension-form"' in ko and 'id="hero-value"' in ko and 'id="detail-body"' in ko
      and 'id="contrib-body"' in ko and 'id="salary-body"' in ko and 'id="compare-body"' in ko and 'id="pension-badges"' in ko)
check("ko-pension: window.PENSION 노출", "window.PENSION" in ko)
check("ko-pension: 애드센스 1개 이상", ko.count("adsbygoogle.js") >= 1)
check("ko-pension: 연금수령한도 공식", "11 − 연금수령연차" in ko)

# ---------------------------------------------------------------- EN specific
en = read(SITE / "en/tools/hdhp-vs-ppo/index.html")
for needle in ("HDHP", "PPO", "HSA", "FSA", "$4,500", "$9,000", "$4,400", "$8,750", "$3,500", "$3,400",
               "$1,750", "$3,500", "$8,700", "$17,400", "$1,700", "$3,400", "$8,500", "$17,000",
               "$680", "$700", "$12,000", "$24,000", "$10,600", "$21,200", "$1,000",
               "Rev. Proc. 2025-19", "Rev. Proc. 2026-24", "Rev. Proc. 2025-32", "Rev. Proc. 2026-35",
               "7.65%", "coinsurance", "out-of-pocket maximum", "break-even", "employer HSA", "carryover",
               "coverage", "2026 vs 2027 HSA, HDHP, FSA and out-of-pocket limits", "$6,100", "$1,386",
               "$2,814", "$3,237", "$423", "Open enrollment", "CMS", "Publication 969", "December 27, 2026"):
    check(f"en-hdhp: 핵심 문구 '{needle}'", needle in en, "")
check("en-hdhp: 파트너 카드 없음(제휴 미승인)", "partner-card" not in en)
for link in ("/en/tools/hsa-2026/", "/en/tools/paycheck-net/", "/en/tools/freelance-tax/",
             "/en/tools/401k-retirement/", "/en/tools/roth-ira/", "/en/tools/capital-gains-tax/"):
    check(f"en-hdhp: 내부 링크 {link}", link in en)
check("en-hdhp: 계산기 폼", 'id="calcForm"' in en and 'id="finalBalance"' in en and 'id="hdhpCost"' in en
      and 'id="ppoCost"' in en and 'id="breakEven"' in en and 'id="hdhpValue"' in en
      and 'id="breakdown"' in en and 'id="scenarioBody"' in en and 'id="scenarioTable"' in en and 'id="verdict"' in en)
check("en-hdhp: window.HDHPPPO 노출", "window.HDHPPPO" in en)
check("en-hdhp: 2026 vs 2027 표 있음", "<caption>IRS inflation-adjusted amounts for health plans — 2026 and 2027</caption>" in en)
check("en-hdhp: impact verification", 'name="impact-site-verification"' in en)

# ---------------------------------------------------------------- JP specific
jp = read(SITE / "jp/tools/inheritance-tax-2026/index.html")
for needle in ("相続税", "基礎控除", "3,000万円", "600万円", "法定相続人", "10%", "55%", "配偶者の税額軽減",
               "1億6,000万円", "法定相続分", "315万円", "770万円", "4,800万円", "4,200万円", "申告期限",
               "10か月", "生命保険金", "500万円", "2割加算", "No.4152", "No.4155", "No.4158", "No.4205",
               "令和8年", "速算表", "早見表", "7,200万円", "1,700万円", "2,700万円", "4,200万円", "455万円",
               "2026年12月27日", "国税庁", "相続放棄", "養子", "1,500万円", "1億6,000万円または法定相続分", "157万5,000円", "630万円"):
    check(f"jp-inherit: 핵심 문구 '{needle}'", needle in jp, "")
check("jp-inherit: JP-08 쇼츠 링크 (2곳 이상)", jp.count("youtube.com/shorts/OvByK4sdhJU") >= 2, str(jp.count("youtube.com/shorts/OvByK4sdhJU")))
check("jp-inherit: 쇼츠 제목 문구", "遺産1億円・子2人、配偶者ありなら315万円・なしなら770万円" in jp)
check("jp-inherit: Amazon 검색 링크", "amazon.co.jp/s?k=" in jp and "tag=moneysetsuzei-22" in jp)
check("jp-inherit: Amazon 검색어 相続税 基礎控除 配偶者の税額軽減 本",
      "%E7%9B%B8%E7%B6%9A%E7%A8%8E%20%E5%9F%BA%E7%A4%8E%E6%8E%A7%E9%99%A4%20%E9%85%8D%E5%81%B6%E8%80%85%E3%81%AE%E7%A8%8E%E9%A1%8D%E8%BB%BD%E6%B8%9B%20%E6%9C%AC" in jp)
check("jp-inherit: PR 고지 2곳 이상(상·하단 이중)", jp.count("※ 本ページはプロモーション（PR・広告）を含みます") >= 2,
      str(jp.count("※ 本ページはプロモーション（PR・広告）を含みます")))
check("jp-inherit: Amazon 어소시에이트 고지", "Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。" in jp)
check("jp-inherit: 금지어 ポイント還元 없음", "ポイント還元" not in jp)
check("jp-inherit: TradingView 카드", "aff_id=1178378" in jp)
check("jp-inherit: disclosure-footer", "disclosure-footer" in jp and "アフィリエイトリンク" in jp)
for link in ("/jp/tools/nisa-2026/", "/jp/tools/furusato-tax/", "/jp/tools/ideco-2026/",
             "/jp/tools/medical-deduction-2026/", "/jp/tools/take-home-pay-2026/",
             "/jp/tools/housing-loan-deduction-2026/", "/jp/tools/gift-tax-2026/"):
    check(f"jp-inherit: 내부 링크 {link}", link in jp)
check("jp-inherit: 계산기 폼", 'id="calcForm"' in jp and 'id="estate"' in jp and 'id="totalTax"' in jp
      and 'id="kpiBase"' in jp and 'id="kpiTaxableEstate"' in jp and 'id="kpiTotalTax"' in jp
      and 'id="kpiCredit"' in jp and 'id="heirBody"' in jp and 'id="estateBody"' in jp and 'id="verdict"' in jp)
check("jp-inherit: window.INHERIT 노출", "window.INHERIT" in jp)
check("jp-inherit: 令和9年度言及 없음/令和8 기준", "令和8年4月1日現在法令等" in jp)

# ---------------------------------------------------------------- Hubs
ko_hub = read(ROOT / "index.html")
check("ko-hub: pension-saving-irp 카드", 'href="tools/pension-saving-irp/"' in ko_hub)
check("ko-hub: pension-saving-irp JSON-LD", "tools/pension-saving-irp/#app" in ko_hub)
check("ko-hub: 스물여섯 가지 표기", "스물여섯 가지" in ko_hub)
check("ko-hub: 26종 alt", "계산기 26종" in ko_hub)
check("ko-hub: 스물다섯 잔존 없음", "스물다섯 가지" not in ko_hub and "계산기 25종" not in ko_hub)

en_hub = read(SITE / "en/index.html")
check("en-hub: hdhp-vs-ppo 카드", 'href="/en/tools/hdhp-vs-ppo/"' in en_hub)
check("en-hub: ListItem 16", '"position": 16' in en_hub and "US HDHP vs PPO & HSA/FSA Total Healthcare Cost Calculator" in en_hub)
check("en-hub: Sixteen 표기", "Sixteen focused tools" in en_hub and "Why these sixteen" in en_hub and "All sixteen are" in en_hub)
check("en-hub: Fifteen 잔존 없음", "Fifteen" not in en_hub and "fifteen" not in en_hub)

jp_hub = read(SITE / "jp/index.html")
check("jp-hub: inheritance-tax-2026 카드", 'href="/jp/tools/inheritance-tax-2026/"' in jp_hub)
check("jp-hub: ListItem position 8", '"position": 8' in jp_hub and "相続税 2026 計算機（基礎控除・配偶者の税額軽減・法定相続人別早見表）" in jp_hub)
check("jp-hub: 왜 8つ 표기", "なぜこの8つから始めたのか" in jp_hub and "この7つ" not in jp_hub)
check("jp-hub: JP-08 쇼츠 링크", "youtube.com/shorts/OvByK4sdhJU" in jp_hub)
check("jp-hub: 기존 쇼츠 링크 유지", "youtube.com/shorts/BIzazhtJsAI" in jp_hub and "youtube.com/shorts/l-lvj53-Hlk" in jp_hub
      and "youtube.com/shorts/Dk00zhO_ZjQ" in jp_hub and "youtube.com/shorts/zU8zfAeIieA" in jp_hub
      and "youtube.com/shorts/COqqWYz0a7Q" in jp_hub)
check("jp-hub: 相続税 메타", "相続税" in jp_hub)

# ---------------------------------------------------------------- Sitemaps
ko_sitemap = read(ROOT / "sitemap.xml")
minidom.parseString(ko_sitemap)
check("ko-sitemap: pension-saving-irp", "<loc>https://neminiss.github.io/jeolse-etf-hub/tools/pension-saving-irp/</loc>" in ko_sitemap)
check("ko-sitemap: lastmod 12-27", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/tools/pension-saving-irp/</loc>\s*<lastmod>2026-12-27</lastmod>", ko_sitemap) is not None)
check("ko-sitemap: 허브 lastmod 12-27", re.search(r"<loc>https://neminiss.github.io/jeolse-etf-hub/</loc>\s*<lastmod>2026-12-27</lastmod>", ko_sitemap) is not None)

root_sitemap = read(SITE / "sitemap.xml")
minidom.parseString(root_sitemap)
for u in ("https://neminiss.github.io/en/tools/hdhp-vs-ppo/", "https://neminiss.github.io/jp/tools/inheritance-tax-2026/"):
    check(f"root-sitemap: {u}", f"<loc>{u}</loc>" in root_sitemap)
    check(f"root-sitemap: lastmod 12-27 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-27</lastmod>", root_sitemap) is not None)
for u in ("https://neminiss.github.io/en/", "https://neminiss.github.io/jp/"):
    check(f"root-sitemap: lastmod 12-27 {u}", re.search(r"<loc>" + re.escape(u) + r"</loc>\s*<lastmod>2026-12-27</lastmod>", root_sitemap) is not None)

# ---------------------------------------------------------------- llms
ko_llms = read(ROOT / "llms.txt")
root_llms = read(SITE / "llms.txt")
ko_full = read(ROOT / "llms-full.txt")
root_full = read(SITE / "llms-full.txt")
check("ko-llms: 26종 표기", "한국어 계산기 26종" in ko_llms)
check("ko-llms: pension-saving-irp 링크", "https://neminiss.github.io/jeolse-etf-hub/tools/pension-saving-irp/" in ko_llms)
check("ko-llms: 日本語 8종", "日本語ツール (8종)" in ko_llms)
check("root-llms: 26종 표기", "한국어 계산기 26종" in root_llms)
check("root-llms: 글로벌 툴 16종", "글로벌 툴 16종" in root_llms)
check("root-llms: 일본어 계산기 8종", "일본어 계산기 8종" in root_llms)
check("root-llms: hdhp-vs-ppo 링크", "https://neminiss.github.io/en/tools/hdhp-vs-ppo/" in root_llms)
check("root-llms: inheritance-tax-2026 링크", "https://neminiss.github.io/jp/tools/inheritance-tax-2026/" in root_llms)
check("root-llms: 相続税 표기", "相続税" in root_llms)
check("ko-full: 연금저축 FAQ 포함", "연금저축·IRP 세액공제 한도는 얼마인가요?" in ko_full)
check("root-full: HDHP FAQ 포함", "What is the difference between an HDHP and a PPO?" in root_full)
check("root-full: 相続税 FAQ 포함", "相続税はいくらからかかりますか？（基礎控除はいくらですか）" in root_full)

gen = read(SITE.parent / "gen_llms_txt.py")
for slug in ("pension-saving-irp", "hdhp-vs-ppo", "inheritance-tax-2026"):
    check(f"gen_llms_txt: {slug}", slug in gen)

print(f"PASS {len(passes)} / FAIL {len(fails)}")
for name, detail in fails:
    print("FAIL", name, "|", detail)
sys.exit(1 if fails else 0)
