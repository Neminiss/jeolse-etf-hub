# 절세ETF허브 — 2026·2027 절세 계산기 허브

RIA(국내시장복귀계좌) 양도세 감면, ISA vs 일반계좌 세후 수익, 배당·이자 금융소득과
건강보험료 기준선을 계산하는 **순수 정적 웹앱**입니다. 빌드 도구·서버·DB가 없어
Cloudflare Pages, Vercel, GitHub Pages 어디든 **서버비 0원**으로 배포할 수 있습니다.

- 모든 계산은 브라우저에서만 실행되며 입력값을 전송·저장하지 않습니다.
- 광고 슬롯 3곳(상단·중단·하단)과 제휴 링크 영역이 준비되어 있습니다.
- 다크/라이트 테마, 모바일·PC 반응형, 키보드 접근성을 지원합니다.

### 제작된 계산기 (2026-12-13 기준)

| URL | 내용 |
| --- | --- |
| `/` | 허브 — RIA 양도세, ISA vs 일반계좌, 금융소득·건보료 계산기 3종 |
| `/tools/year-end-tax/` | 2026년 귀속 연말정산 환급액 미리보기·12월 막차 절세 |
| `/tools/loan-refinance/` | 대환대출 손익분기·스트레스 DSR 한도 |
| `/tools/silson-insurance/` | 실손보험 1~3세대 유지 vs 4·5세대 전환 손익 (5년·10년 누적) |
| `/tools/salary-net/` | 2026·2027 연봉 실수령액·4대보험·퇴직금 |
| `/tools/jeonse-vs-wolse/` | 전세 vs 월세 주거비·월세 세액공제·손익분기 전환율 |
| `/tools/youth-policy-loan/` | 정책대출(신생아특례·디딤돌·버팀목) 자격·한도·금리 판독 (2026.12 기준) |
| `/tools/dividend-etf-tax/` | 월배당·고배당 ETF 세후 수령액·금융소득종합과세·건보료 피부양자 판정 |
| `/tools/early-repay/` | 중도상환수수료 vs 예금·CMA 세후 이자 손익·손익분기 |

---

## 1. 파일 구성

| 파일 | 역할 |
| --- | --- |
| `index.html` | 전체 화면(히어로·계산기 3종·가이드·제휴·FAQ·개인정보·바닥글), SEO 메타, JSON-LD |
| `styles.css` | 디자인 시스템(다크/라이트 변수), 레이아웃, 반응형, 광고 슬롯 |
| `app.js` | 허브 계산 로직 3종 + UI(탭, 즉시 계산, 표·바 렌더, 테마, 초기화) |
| `tools/*/index.html` | 하위 계산기 5종(각 페이지에 자체 스타일·계산 스크립트 포함) |
| `favicon.svg` | 아이콘 |
| `robots.txt` | 크롤링 허용 + sitemap 위치 |
| `sitemap.xml` | 단일 페이지 사이트맵 (도메인 치환 필요) |
| `ads.txt` | AdSense 승인 후 게시자 ID 입력 (주석 해제) |
| `tests/calc.test.js` | 계산 로직 26개 케이스 (Node 또는 QuickJS) |
| `tests/js_harness.py` | QuickJS + 가짜 DOM으로 새 도구 3종 계산·렌더 스모크 테스트 |
| `tests/validate-new-tools.py` | 새 도구 3종 구조·메타·링크·JSON-LD·필수 요소 검증 |
| `tests/run-js-tests.py` | Node가 없을 때 QuickJS로 계산 테스트 실행 |
| `tests/run-ui-smoke.py` | 가짜 DOM으로 초기 렌더·입력·탭·초기화 14개 케이스 검증 |
| `tests/validate-static.py` | HTML 구조·id 참조·메타·JSON-LD·robots/sitemap·CSS 검증 |
| `README.md` | 이 문서 |

배포에 필요한 파일은 `index.html`, `styles.css`, `app.js`, `favicon.svg`,
`robots.txt`, `sitemap.xml`, `ads.txt` 7개입니다(`tests/`는 배포하지 않아도 됩니다).

---

## 2. 로컬에서 확인

```bash
cd micro-web/ria-tax-etf-hub
python3 -m http.server 8080
# 브라우저에서 http://localhost:8080
```

`index.html`을 더블클릭해도 동작합니다(모든 경로가 상대 경로).

### 검증

배포 전 확인 항목은 (1) HTMLParser 태그 균형, (2) canonical·OG·JSON-LD 파싱과 FAQ 6문항, (3) 광고 슬롯 3개, (4) 중복 id와 내부 링크·앵커, (5) QuickJS에 가짜 DOM을 붙여 각 계산 스크립트를 실행한 뒤 NaN·undefined 0건과 기본·경계값(0, 음수, 상한 초과) 결과 확인입니다. 검증 스크립트는 저장소에 포함하지 않았고, 계산 로직은 각 `tools/*/index.html` 하단 스크립트에 있습니다.

---

## 3. 배포 (서버비 0원)

### 3-1. Cloudflare Pages (권장)

1. Cloudflare 대시보드 → **Workers & Pages → Create → Pages → Upload assets**.
2. 이 폴더의 배포 파일 7개를 업로드하거나, GitHub 저장소를 연결합니다.
3. Build command는 비우고, Build output directory는 파일을 올린 루트로 지정합니다.
4. 배포 후 **Custom domains**에서 도메인을 연결합니다(무료 SSL).

### 3-2. Vercel

```bash
npx vercel --prod
# Framework Preset: Other, Build Command: 없음, Output Directory: .
```

또는 대시보드 → Add New Project → 저장소 선택 → Framework Preset **Other**.

### 3-3. GitHub Pages

1. 저장소에 파일을 push합니다.
2. **Settings → Pages → Source: Deploy from a branch → main / (root)**.
3. `https://<아이디>.github.io/<저장소>/` 로 열립니다.
   하위 경로 배포 시 canonical·sitemap URL도 그 경로에 맞춰야 합니다.
4. 커스텀 도메인은 **Custom domain**에 입력하고 `CNAME` 파일을 추가합니다.

### 3-4. 배포 직후 해야 할 3가지

1. **도메인 치환** — 완료. GitHub Pages 기본 주소 `https://neminiss.github.io/jeolse-etf-hub/`
   기준으로 이미 치환되어 있습니다(`index.html` 9곳: canonical, og:url, og:image 주석, JSON-LD
   `@id`·`url` / `sitemap.xml` 1곳 / `robots.txt` 1곳). 커스텀 도메인으로 옮길 때는 폴더에서:

   ```bash
   grep -rl "neminiss.github.io/jeolse-etf-hub" . | xargs sed -i 's|https://neminiss.github.io/jeolse-etf-hub|https://내도메인|g'
   # macOS는 sed -i '' 's|...|...|g'
   ```

   바꾼 뒤 `python3 tests/validate-static.py`로 canonical과 sitemap이 일치하는지 확인하세요.
2. **검색 등록** — Google Search Console과 네이버 서치어드바이저에 사이트를 추가하고
   `sitemap.xml`을 제출합니다. 색인 요청은 배포 후 1회.
3. **성과 측정** — Cloudflare Web Analytics(무료·쿠키리스) 또는 GA4를 붙입니다.
   애드센스 승인 전에는 광고 코드를 넣지 않는 편이 깔끔합니다.

---

## 4. Google AdSense 연결

1. <https://adsense.google.com> → **사이트** → `https://내도메인` 추가.
2. **소유 확인** 방식 선택:
   - `ads.txt` 방식: `ads.txt`의 주석을 풀고 `pub-XXXXXXXXXXXXXXXX`을 본인 ID로 교체
     (파일 전체가 `google.com, pub-..., DIRECT, f08c47fec0942fa0` 한 줄이 되어야 합니다).
   - meta 태그 방식: `index.html`의 `<head>`에 AdSense가 준 meta 태그를 추가.
3. 승인 후 `index.html` `<head>`의 AdSense 스크립트 주석을 해제하고
   `ca-pub-XXXXXXXXXXXXXXXX`을 게시자 ID로 교체합니다.
4. 광고 슬롯 3곳의 안내 문구(`<p>광고 영역 …</p>`)를 지우고, 주석 위치에
   **반응형 광고 단위** 코드를 넣습니다.

```html
<!-- 예: 상단 슬롯 -->
<ins class="adsbygoogle"
     style="display:block"
     data-ad-client="ca-pub-XXXXXXXXXXXXXXXX"
     data-ad-slot="0000000000"
     data-ad-format="auto"
     data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({});</script>
```

5. **승인 전 체크리스트**
   - 개인정보·쿠키 고지: `#privacy` 섹션에 있음(AdSense 쿠키 안내 포함).
   - 제휴 고지: `#tools` 하단에 있음.
   - 금융 콘텐츠 고지: 히어로·바닥글에 "참고용, 투자 권유 아님" 명시.
   - 콘텐츠 분량: 가이드 4개 주제 + 계산기별 FAQ 6개씩.
   - 빈 페이지·복사 콘텐츠 없음. 계산기는 실제로 동작해야 합니다.

> 광고 단위를 넣은 뒤에는 모바일에서 광고가 화면을 덮지 않는지,
> 계산 결과 위에 광고가 끼어 클릭을 방해하지 않는지 확인하세요.

---

## 5. 계산 로직과 가정

모든 기준값은 `app.js` 상단 `CONST` 객체에 모여 있습니다. 세법이 바뀌면 이 값과
FAQ·가이드 문구만 고치면 됩니다.

### ① RIA 양도세 (`calcRIA`)

```
기간별 가중치 w = [1.0, 0.8, 0.5]           // 2026년 1~5월 / 6~7월 / 8~12월 (매도 결제일)
조정 전 공제액 = Σ(양도소득금액_i × w_i)
조정비율 = 1 − Σ(타 계좌 해외상품 순매수_i × w_i) ÷ Σ(RIA 매도금액_i × w_i)   // 0~1로 제한
최종 공제액 = 조정 전 공제액 × 조정비율
과세표준 = max(0, 연간 양도소득금액 − 250만원 − 최종 공제액)
세액 = 과세표준 × 22%                       // 소득세 20% + 지방소득세 2%
```

- RIA 공제액은 **기본공제 전** 양도소득금액 기준으로 계산한 뒤 마지막에 차감합니다.
- 1인 합산 매도(납입) 한도 5,000만원 초과 시 경고를 표시합니다(초과분은 혜택 대상 아님).
- 타 계좌 순매수는 연금계좌·ISA 포함, 국내상장 해외 ETF·ETN·해외주식형 펀드까지 포함합니다.

### ② ISA vs 일반계좌 (`calcISA`)

```
세전 평가액 = 원금 × (1 + 연수익률)^기간          // 연 복리
세전 순이익 = 평가액 − 원금
과세대상 수익 = 순이익 × 과세대상 비중            // 국내주식 매매차익은 비과세
ISA 세금 = max(0, 과세대상 수익 − 비과세 한도 200/400만원) × 9.9%
일반계좌 세금 = 과세대상 수익 × 15.4%
세후 연수익률 = (세후 평가액 ÷ 원금)^(1/기간) − 1
```

- 일반계좌는 매년 과세·재투자되는 구조를 **만기 일괄 과세**로 단순화했습니다.
- 납입한도(연 2,000만원·총 1억원) 초과, 3년 미만 해지, 금융소득 2,000만원 초과 가능성을
  배지·안내문으로 경고합니다.

### ③ 금융소득·건보료 (`calcHealth`)

```
금융소득 = 이자 + 배당
건보료 반영액 = 금융소득 > 1,000만원 ? 금융소득 전액 : 0
지역가입자 월 보험료 증가 = (반영액 ÷ 12) × 7.19%
장기요양 = 건강보험료 × (0.9448 ÷ 7.19)
피부양자 합산소득 = 금융소득 외 소득 + 반영액
  → 2,000만원 초과 시 자격 상실
  → 재산 과세표준 5.4억 초과~9억 이하 + 소득 1,000만원 초과 시 상실
  → 9억 초과 시 소득과 무관하게 상실
직장가입자 소득월액보험료 = max(0, 보수 외 소득 − 2,000만원) ÷ 12 × 7.19%
```

- 2026년 건강보험료율 7.19%, 장기요양보험료율 0.9448% 적용.
- 지역가입자 금액은 **금융소득으로 늘어나는 증가분만** 표시하며, 재산·기존 소득분은 포함하지 않습니다.
- 보험료는 다음 해 11월분부터 반영됩니다(2026년 소득 → 2027년 11월 고지).

### 알려진 한계 (의도적 단순화)

- 해외주식 양도세는 22% 단일세율로 계산합니다(실제는 소득세법상 기본세율 6~45% 누진).
- 배당세액공제, 외국납부세액공제, 필요경비 세부 항목은 반영하지 않습니다.
- ISA 손익통산은 순이익 기준으로만 반영하며, 중도해지 추징액은 계산하지 않습니다.
- 건보료 재산 부과점수, 자동차, 세대 단위 합산은 포함하지 않습니다.
- 고배당기업 배당 분리과세(14~30%)는 세액 계산에 넣지 않고 FAQ로만 안내합니다.
- 기준 시점: **2026년 12월 13일**. 2027년 세법 개정 시 갱신이 필요합니다.

### 참고 자료

- 조세특례제한법 제91조의26(국내시장복귀계좌), 제91조의18(ISA), 제104조의27(고배당 배당)
  — <https://www.law.go.kr>
- 소득세법 제94조·제103조·제104조 (해외주식 양도세 22%, 기본공제 250만원)
- 국민건강보험공단 2026년 보험료율 안내 — <https://www.nhis.or.kr>
- 증권사 RIA 설명서(공제율·조정비율 계산 예시) — 미래에셋증권, SK증권, 한화자산운용 공시

---

## 6. 수익화·SEO 메모

- **광고**: 금융·절세 키워드는 CPC가 높은 편입니다. 계산기 화면은 체류시간이 길어
  광고 노출 대비 수익이 좋습니다. 상단은 1개만, 결과 화면을 가리지 않게 배치하세요.
- **제휴**: 증권사 계좌 개설(ISA·RIA), 배당형 ETF 정보, 재테크 도서. 링크에
  `rel="sponsored nofollow noopener"`를 유지하고, 제휴 고지를 지우지 마세요.
- **롱테일 확장**: 계산기를 개별 페이지로 분리하면 검색 유입이 커집니다.
  - `/ria-tax/` — "RIA 양도세 계산", "국내시장복귀계좌 5000만원"
  - `/isa-vs-account/` — "ISA 일반계좌 차이", "ISA 400만원 비과세"
  - `/health-insurance-income/` — "금융소득 1000만원 건보료", "피부양자 탈락"
  - 각 페이지에 이 허브로 돌아오는 내부 링크와 동일한 JSON-LD를 넣습니다.
- **연도 갱신**: 2027년 1월에 RIA 연장 여부, ISA 한도, 보험료율을 확인해
  `CONST`, FAQ, 가이드, `lastmod`를 갱신하고 제목의 연도를 바꿉니다.
- **성과 확인**: Search Console에서 "RIA", "ISA 계산기", "건보료 1000만원" 쿼리의
  노출·클릭을 보고, 유입이 큰 계산기부터 별도 페이지로 승격하세요.

---

## 7. 라이선스·고지

계산 결과는 참고용이며 세무·법률·투자 자문이 아닙니다. 실제 세액·보험료는 개인 상황에
따라 달라질 수 있으므로 국세청, 국민건강보험공단, 금융회사 또는 세무 전문가에게
확인해야 합니다.
