#!/usr/bin/env python3
"""2026-12-27에 새로 부착한 공식 문서 링크의 HTTP 200을 확인한다.

대상: 한국어 핵심 계산기 8종 + 한국어 가이드 2편 + 일본어 핵심 계산기 4종 + 일본어 가이드 1편
      + 영어 핵심 계산기 3종의 source-links / note 블록 안 공식 링크.
"""
import html as H
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # jeolse-etf-hub
SITE = ROOT.parent / "neminiss.github.io"

FILES = [ROOT / "tools" / s / "index.html" for s in
         ["year-end-tax", "pension-saving-irp", "comprehensive-real-estate-tax", "health-insurance-fee",
          "ria-account", "inheritance-tax", "gift-tax", "housing-capital-gains"]] + [
    ROOT / "guides" / "year-end-tax-checklist-2026" / "index.html",
    ROOT / "guides" / "pension-saving-irp-isa-2026" / "index.html",
    SITE / "jp/tools/nisa-2026/index.html", SITE / "jp/tools/furusato-tax/index.html",
    SITE / "jp/tools/gift-tax-2026/index.html", SITE / "jp/tools/inheritance-tax-2026/index.html",
    SITE / "jp/guides/furusato-2026-guide/index.html",
    SITE / "en/tools/roth-ira/index.html", SITE / "en/tools/hsa-2026/index.html",
    SITE / "en/tools/hdhp-vs-ppo/index.html",
]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"

urls = []
seen = set()
for p in FILES:
    s = p.read_text(encoding="utf-8")
    # source-links / note 블록 안의 공식 링크만
    blocks = re.findall(r'<div class="(?:source-links|note)">(.*?)</div>', s, re.S)
    for b in blocks:
        for m in re.finditer(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', b):
            u = H.unescape(m.group(1))
            if u.startswith("http") and u not in seen:
                seen.add(u)
                urls.append((u, m.group(2).strip(), p.name))

bad = []
for u, label, _ in urls:
    out = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-L", "--max-time", "30",
                          "-A", UA, u], capture_output=True, text=True).stdout.strip()
    ok = out == "200"
    print(("OK  " if ok else "FAIL"), out, u)
    if not ok:
        bad.append((u, label))

print(f"\nchecked {len(urls)} unique official links / failures {len(bad)}")
sys.exit(1 if bad else 0)
