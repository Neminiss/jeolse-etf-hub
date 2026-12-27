#!/usr/bin/env python3
"""2026-12-27 AdSense 검토 대비 일괄 정비 + 가이드 계층 검증.

검사 항목:
  - 템플릿 잔재(ca-pub-XXXX, '교체하세요', '대표 계산기 6종') 제거
  - 허브·EN 허브 meta description 축약(160자 이내)
  - 루트·허브·EN·JP about.html 운영 투명성·AI 활용 고지 + 550.0%→5.5% 정정 이력
  - 루트·허브 privacy EEA/GDPR 문구, JP privacy Amazon アソシエイト 고지
  - 개별 계산기 페이지의 잘못된 <link rel="alternate" hreflang> 제거, 언어 대문 hreflang 자기 URL 포함 + x-default
  - 핵심 계산기 15종(한국어 8·일본어 4·영어 3) 공식 문서 링크(rel=noopener noreferrer, target=_blank)
  - LinkPrice 배너는 대출·신용 관련 5종에만 남김
  - 한국어 가이드 2편·허브, 일본어 가이드 1편·허브 (분량·JSON-LD·링크·PR 고지·푸터)
  - 사이트맵·llms.txt 갱신
  - 2차 검토(2026-12-27) 반영: href="#" 0건, 허브 빈 제휴 카드 교체, JP 가이드
    TradingView 카드 제거·PR 고지 정리·실례2 基礎控除67万円, 한국어 가이드 정정 로그 태그,
    meta description 전 페이지 160자 이내, 번역체·한자·index.html·EEA·링크프라이스 정리
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # jeolse-etf-hub
SITE = ROOT.parent / "neminiss.github.io"
HUB = "https://neminiss.github.io/jeolse-etf-hub/"

passes, fails = [], []


def check(name, ok, detail=""):
    (passes if ok else fails).append((name, ok, detail))


def read(p):
    return p.read_text(encoding="utf-8")


def text_only(html):
    import html as H
    s = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", H.unescape(s)).strip()


# 1. 템플릿 잔재
for base in (ROOT, SITE):
    for p in base.rglob("*.html"):
        if ".git" in p.parts:
            continue
        h = read(p)
        rel = str(p.relative_to(base))
        check(f"잔재 없음: {base.name}/{rel}", "ca-pub-XXXXXXXX" not in h and "교체하세요" not in h)
check("허브 about 캡션 정정", "대표 계산기 6종 (전체 26종 중)" in read(ROOT / "about.html") and "대표 계산기 6종</caption>" not in read(ROOT / "about.html"))

# 2. meta description 길이
hub_desc = re.search(r'<meta name="description" content="([^"]*)"', read(ROOT / "index.html")).group(1)
en_desc = re.search(r'<meta name="description" content="([^"]*)"', read(SITE / "en/index.html")).group(1)
check("허브 meta description 160자 이내", 60 <= len(hub_desc) <= 170, f"{len(hub_desc)}자")
check("EN 허브 meta description 160자 이내", 60 <= len(en_desc) <= 170, f"{len(en_desc)}자")

# 3. about 4종 투명성 + 정정 이력
for label, path in [
    ("루트 about", SITE / "about.html"),
    ("허브 about", ROOT / "about.html"),
    ("EN about", SITE / "en/about.html"),
    ("JP about", SITE / "jp/about.html"),
]:
    h = read(path)
    check(f"{label}: AI 보조 고지", "AI" in h and ("보조 수단" in h or "assistant" in h or "補助手段" in h or "補助として" in h))
    check(f"{label}: 정정 이력 550.0%→5.5%", "550.0%" in h and "5.5%" in h)
    check(f"{label}: 운영자 표기(실명 아님)", ("운영자" in h) or ("operator" in h) or ("運営者" in h))
en_about = read(SITE / "en/about.html")
check("EN about: 16 도구 반영", "16 calculators" in en_about and "December 27, 2026" in en_about)
check("EN about: 예전 문구 제거", "a handful of tools" not in en_about and "December 14, 2026" not in en_about)
jp_about = read(SITE / "jp/about.html")
for kw in ("新NISA", "ふるさと納税", "iDeCo", "医療費控除", "手取り計算", "住宅ローン控除", "贈与税", "相続税"):
    check(f"JP about 출처 8종: {kw}", kw in jp_about)
check("JP about: 공식 링크 8개 이상", len(re.findall(r'href="https://[^"]*\.(?:go\.jp|go\.kr)[^"]*"[^>]*target="_blank"', jp_about)) >= 8)

# 4. privacy
for label, path in [("루트 privacy", SITE / "privacy.html"), ("허브 privacy", ROOT / "privacy.html")]:
    h = read(path)
    check(f"{label}: EEA/GDPR 문구", "EEA" in h and "GDPR" in h and "맞춤형 광고" in h)
jp_priv = read(SITE / "jp/privacy.html")
check("JP privacy: Amazon アソシエイト 고지", "Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。" in jp_priv)
check("JP privacy: TradingView 아필리 고지", "TradingView" in jp_priv and "アフィリエイト" in jp_priv)

# 5. hreflang
for base, sub in ((SITE, "en/tools"), (SITE, "jp/tools")):
    for p in (base / sub).glob("*/index.html"):
        h = read(p)
        check(f"개별 도구 hreflang 제거: {p.parent.name}", '<link rel="alternate" hreflang' not in h)
for label, path, lang, self_url in [
    ("루트 홈", SITE / "index.html", "ko", "https://neminiss.github.io/"),
    ("EN 홈", SITE / "en/index.html", "en", "https://neminiss.github.io/en/"),
    ("JP 홈", SITE / "jp/index.html", "ja", "https://neminiss.github.io/jp/"),
]:
    h = read(path)
    for l in ("ko", "en", "ja", "x-default"):
        check(f"{label} hreflang {l}", f'<link rel="alternate" hreflang="{l}"' in h)

# 6. 핵심 계산기 공식 출처 링크
KO_CORE = ["year-end-tax", "pension-saving-irp", "comprehensive-real-estate-tax", "health-insurance-fee",
           "ria-account", "inheritance-tax", "gift-tax", "housing-capital-gains"]
for slug in KO_CORE:
    h = read(ROOT / "tools" / slug / "index.html")
    check(f"KO 공식 출처: {slug}", 'class="source-links"' in h and ("nts.go.kr" in h or "law.go.kr" in h or "nhis.or.kr" in h))
    check(f"KO 공식 출처 새 탭+noopener: {slug}", 'target="_blank" rel="noopener noreferrer"' in h)
JP_CORE = ["nisa-2026", "furusato-tax", "gift-tax-2026", "inheritance-tax-2026"]
for slug in JP_CORE:
    h = read(SITE / "jp/tools" / slug / "index.html")
    check(f"JP 공식 출처: {slug}", "公式情報へのリンク" in h and ".go.jp" in h and 'rel="noopener noreferrer"' in h)
EN_CORE = ["roth-ira", "hsa-2026", "hdhp-vs-ppo"]
for slug in EN_CORE:
    h = read(SITE / "en/tools" / slug / "index.html")
    check(f"EN 공식 출처: {slug}", "Official sources" in h and (".irs.gov" in h) and 'rel="noopener noreferrer"' in h)

# 7. LinkPrice 관련성 정리
KEEP = {"loan-refinance", "early-repay", "youth-policy-loan", "jeonse-vs-wolse", "rent-vs-buy"}
for p in (ROOT / "tools").glob("*/index.html"):
    h = read(p)
    has = "click.linkprice.com" in h
    if p.parent.name in KEEP:
        check(f"LinkPrice 유지: {p.parent.name}", has)
    else:
        check(f"LinkPrice 제거: {p.parent.name}", not has)

# 8-1. 한국어 가이드
KO_GUIDES = ["year-end-tax-checklist-2026", "pension-saving-irp-isa-2026"]
for slug in KO_GUIDES:
    p = ROOT / "guides" / slug / "index.html"
    check(f"KO 가이드 존재: {slug}", p.exists())
    if not p.exists():
        continue
    h = read(p)
    body = h[h.find("<article"):h.find("</article>")]
    chars = len(re.sub(r"\s+", "", text_only(body)))
    check(f"KO 가이드 분량 2,500~4,000자: {slug}", 2500 <= chars <= 4000, f"{chars}자(공백 제외, 본문)")
    check(f"KO 가이드 요약 박스: {slug}", 'class="guide-summary"' in h)
    check(f"KO 가이드 목차: {slug}", 'class="doc-toc"' in h and 'href="#s1"' in h)
    check(f"KO 가이드 비교표: {slug}", 'class="summary-table"' in h)
    check(f"KO 가이드 예시 계산: {slug}", "예시" in h and ("계산기" in h))
    check(f"KO 가이드 함정: {slug}", "함정" in h or "틀리는" in h)
    check(f"KO 가이드 공식 링크: {slug}", 'class="source-links"' in h and ("nts.go.kr" in h or "law.go.kr" in h))
    check(f"KO 가이드 관련 계산기 CTA: {slug}", 'href="../../tools/' in h)
    check(f"KO 가이드 정정 로그: {slug}", "guide-log" in h and "2026-12-27" in h)
    check(f"KO 가이드 정정 로그 태그 구분: {slug}", "[본문 정정]" in h and "[연관 계산기 정정]" in h)
    check(f"KO 가이드 푸터 about/privacy/terms: {slug}", all(f'href="../../{x}"' in h for x in ("about.html", "privacy.html", "terms.html")))
    check(f"KO 가이드 canonical: {slug}", f'<link rel="canonical" href="{HUB}guides/{slug}/">' in h)
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
    types = set()
    for b in blocks:
        d = json.loads(b)
        for node in d.get("@graph", [d]):
            types.add(node.get("@type"))
    check(f"KO 가이드 JSON-LD Article+BreadcrumbList: {slug}", {"Article", "BreadcrumbList"} <= types, str(types))

gi = ROOT / "guides" / "index.html"
check("KO 가이드 허브 존재", gi.exists())
if gi.exists():
    h = read(gi)
    for slug in KO_GUIDES:
        check(f"KO 가이드 허브 링크: {slug}", f'href="{slug}/"' in h)
    check("KO 가이드 허브 JSON-LD", "CollectionPage" in h and "BreadcrumbList" in h)
    check("KO 가이드 허브 푸터", all(f'href="../{x}"' in h for x in ("about.html", "privacy.html", "terms.html")))

hub_index = read(ROOT / "index.html")
check("허브 내비 절세 가이드 링크", 'href="guides/"' in hub_index)
check("허브 가이드 섹션", 'id="guides"' in hub_index and "guides/year-end-tax-checklist-2026/" in hub_index and "guides/pension-saving-irp-isa-2026/" in hub_index)
for slug in ("pension-saving-irp", "year-end-tax", "dividend-etf-tax"):
    check(f"계산기→가이드 카드: {slug}", 'id="guide-link"' in read(ROOT / "tools" / slug / "index.html") and "이 계산기 해설 가이드 읽기" in read(ROOT / "tools" / slug / "index.html"))
root_index = read(SITE / "index.html")
check("루트 홈 대표 가이드 섹션", 'id="guides"' in root_index and "guides/year-end-tax-checklist-2026/" in root_index and "guides/pension-saving-irp-isa-2026/" in root_index)

# 8-2. 일본어 가이드
jg = SITE / "jp/guides/furusato-2026-guide/index.html"
jgi = SITE / "jp/guides/index.html"
check("JP 가이드 존재", jg.exists())
check("JP 가이드 허브 존재", jgi.exists())
if jg.exists():
    h = read(jg)
    art = h[h.find("<article"):h.find("</article>")]
    chars = len(re.sub(r"\s+", "", text_only(art)))
    check("JP 가이드 분량 2,000~4,500자", 2000 <= chars <= 4500, f"{chars}자(공백 제외, 본문)")
    check("JP 가이드 실례2 基礎控除67万円 단계", "基礎控除は104万円ではなく<strong>67万円</strong>" in h and "520 − 105 − 67 − 38 − 38" in h)
    check("JP 가이드 실례1 조정控除 명확화", "23万8,000円から調整控除2,500円を差し引いて23万5,500円" in h)
    check("JP 가이드 실례3 초과 기부 자부담", "約21,118円" in h)
    check("JP 가이드 基礎控除67万円 구간(489万円超)", "489万円を超え655万円以下で67万円" in h)
    check("JP 가이드 원스톱 2027-01-10 일요일 처리", "2027年1月10日（日）" in h and "1月12日（火）" in h)
    check("JP 가이드 요약 박스", 'class="note"' in h and "結論" in h)
    check("JP 가이드 비교표", "<table" in h and "年収500万円" in h)
    check("JP 가이드 계산기 재현 예시", "57,000円" in h and "シミュレーター" in h)
    check("JP 가이드 *.go.jp 공식 링크", len(re.findall(r'href="https://[^"]*\.go\.jp[^"]*"', h)) >= 4 and 'rel="noopener noreferrer"' in h)
    check("JP 가이드 PR 상단 고지", h.find("本ページはプロモーション（PR・広告）を含みます") < h.find("<article"))
    check("JP 가이드 PR 고지 1회(상단)+Amazon 開示", h.count("本ページはプロモーション（PR・広告）を含みます") == 1 and "Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。" in h)
    check("JP 가이드 Amazon associate", "tag=moneysetsuzei-22" in h)
    check("JP 가이드 TradingView 제거", "tradingview" not in h.lower() and "aff_id=1178378" not in h)
    check("JP 가이드 정정 이력 2차 보완", "基礎控除67万円" in h and "2027年1月10日" in h)
    check("JP 가이드 canonical", '<link rel="canonical" href="https://neminiss.github.io/jp/guides/furusato-2026-guide/">' in h)
    check("JP 가이드 푸터 about/privacy/terms", all(f'href="/jp/{x}"' in h for x in ("about.html", "privacy.html", "terms.html")))
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
    types = set()
    for b in blocks:
        d = json.loads(b)
        for node in d.get("@graph", [d]):
            types.add(node.get("@type"))
    check("JP 가이드 JSON-LD Article+BreadcrumbList", {"Article", "BreadcrumbList"} <= types, str(types))
    check("JP 가이드 갱신·정정 이력", "更新・訂正履歴" in h and "2026-12-27" in h)
if jgi.exists():
    h = read(jgi)
    check("JP 가이드 허브 링크", 'href="/jp/guides/furusato-2026-guide/"' in h)
    check("JP 가이드 허브 푸터", all(f'href="/jp/{x}"' in h for x in ("about.html", "privacy.html", "terms.html")))
    check("JP 가이드 허브 JSON-LD", "CollectionPage" in h and "BreadcrumbList" in h)
jp_home = read(SITE / "jp/index.html")
check("JP 홈 내비 가이드 링크", 'href="/jp/guides/"' in jp_home)
check("JP furusato 계산기→가이드 링크", "/jp/guides/furusato-2026-guide/" in read(SITE / "jp/tools/furusato-tax/index.html"))

# 9. 사이트맵·llms
hub_sm = read(ROOT / "sitemap.xml")
for u in ("guides/", "guides/year-end-tax-checklist-2026/", "guides/pension-saving-irp-isa-2026/"):
    check(f"허브 사이트맵: {u}", f"<loc>{HUB}{u}</loc>" in hub_sm)
root_sm = read(SITE / "sitemap.xml")
for u in ("https://neminiss.github.io/jp/guides/", "https://neminiss.github.io/jp/guides/furusato-2026-guide/", "https://neminiss.github.io/jp/about.html"):
    check(f"루트 사이트맵: {u}", f"<loc>{u}</loc>" in root_sm)
check("루트 사이트맵 jp/about lastmod 2026-12-27", re.search(r"<loc>https://neminiss\.github\.io/jp/about\.html</loc>\s*<lastmod>2026-12-27</lastmod>", root_sm) is not None)
check("허브 사이트맵 about lastmod 2026-12-27", re.search(r"<loc>https://neminiss\.github\.io/jeolse-etf-hub/about\.html</loc>\s*<lastmod>2026-12-27</lastmod>", hub_sm) is not None)
hub_llms = read(ROOT / "llms.txt")
check("허브 llms.txt 가이드", "guides/year-end-tax-checklist-2026/" in hub_llms and "guides/pension-saving-irp-isa-2026/" in hub_llms)
root_llms = read(SITE / "llms.txt")
check("루트 llms.txt JP 가이드", "jp/guides/furusato-2026-guide/" in root_llms and "jeolse-etf-hub/guides/" in root_llms)

# 10. 2차 검토(2026-12-27) 잔여 결함 검사
for base in (ROOT, SITE):
    for p2 in base.rglob("*.html"):
        if ".git" in p2.parts:
            continue
        check(f'href="#" 없음: {base.name}/{p2.relative_to(base)}', 'href="#"' not in read(p2))

hub_index = read(ROOT / "index.html")
check("허브 빈 제휴 카드 제거", all(x not in hub_index for x in ('data-affiliate="broker-1"', 'data-affiliate="etf-list"', 'data-affiliate="book-1"', 'affiliate-disclosure')))
check("허브 tools 섹션 가이드·계산기 카드", 'id="tools"' in hub_index and "guides/year-end-tax-checklist-2026/" in hub_index and "guides/pension-saving-irp-isa-2026/" in hub_index and "tools/dividend-etf-tax/" in hub_index)
check("허브 내비 라벨 정리", '제휴·도구' not in hub_index and '가이드·도구' in hub_index)
check("허브 실손 보험다모아 운영 주체", "손해보험협회와 생명보험협회가 공동 운영하는" in read(ROOT / "tools/silson-insurance/index.html") and "보험개발원이 운영하는" not in read(ROOT / "tools/silson-insurance/index.html"))
check("허브 실손 보험다모아 링크", 'href="https://www.e-insmarket.or.kr"' in read(ROOT / "tools/silson-insurance/index.html"))

# meta description: 모든 html 페이지 160자 이내
over = []
for base in (ROOT, SITE):
    for p2 in base.rglob("*.html"):
        if ".git" in p2.parts:
            continue
        m2 = re.search(r'<meta name="description" content="([^"]*)"', read(p2))
        if m2:
            import html as H2
            d2 = H2.unescape(m2.group(1))
            if len(d2) > 160:
                over.append((str(p2.relative_to(base)), len(d2)))
check("meta description 전 페이지 160자 이내", not over, str(over[:5]))
check("meta description 180자 초과 0개", all(n <= 180 for _, n in over))

# 번역체·한자·링크 정리
jp_about = read(SITE / "jp/about.html")
check("JP about 번역체 정리", "生成型AI" not in jp_about and "個人計算機" not in jp_about and "生成AI" in jp_about and "個別計算機" in jp_about)
check("루트 about 일본 국세청 한글 표기", "日本国税庁" not in read(SITE / "about.html") and "일본 국세청" in read(SITE / "about.html"))
hub_about = read(ROOT / "about.html")
check("허브 about 일본 국세청 한글 표기", "日本国税庁" not in hub_about and "일본 국세청" in hub_about)
check("허브 about index.html 링크 제거", 'href="index.html' not in hub_about and hub_about.count('href="./') >= 8)
jp_priv = read(SITE / "jp/privacy.html")
check("JP privacy EU・EEA・英国・スイ스", "EU・EEA・英国・スイス" in jp_priv and "EU・EEA・英国・スイスの方へ" in jp_priv)
check("허브 privacy 링크프라이스 명시", "링크프라이스(LinkPrice)" in read(ROOT / "privacy.html"))
yg = read(ROOT / "guides/year-end-tax-checklist-2026/index.html")
yg_body = yg.split('<ul class="guide-log">')[0]
check("연말정산 가이드 고향사랑 13만 909원", "약 13만 909원" in yg_body and "13만 900원" not in yg_body)
check("연말정산 가이드 월세 국세 기준 명시", "국세 기준 세액공제" in yg and "개인지방소득세 10%(17만원)" in yg)
check("연말정산 계산기 FAQ 13만 909원", "국세 약 13만 909원" in read(ROOT / "tools/year-end-tax/index.html") and "13만 900원" not in read(ROOT / "tools/year-end-tax/index.html"))
pg = read(ROOT / "guides/pension-saving-irp-isa-2026/index.html")
check("연금 가이드 5년 요건 예외 정확 문구", "이연퇴직소득이 계좌에 있는 경우 5년 요건 예외" in pg and "ISA 만기 전환금액은 예외가 아니므로" in pg)

for name, ok, detail in fails:
    print(f"FAIL: {name}  {detail}")
print(f"PASS {len(passes)} / FAIL {len(fails)}")
raise SystemExit(1 if fails else 0)
