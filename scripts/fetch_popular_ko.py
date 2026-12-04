#!/usr/bin/env python3
"""도서관 정보나루 인기대출도서 → data/recommended-popular.json

반포도서관(111377)·잠원도서관(111140)에서 초등(6~13세)이 많이 빌린 책을 받아
추천도서 한글 탭의 「반포·잠원 인기」 목록으로 저장한다.

- 인증키는 환경변수 `D4L_KEY`(없으면 `KCISA_LIB_KEY`)에서만 읽는다. 결과 JSON에는 키가 들어가지 않는다.
- index.html은 이 JSON만 불러오므로 키가 웹에 노출되지 않는다.
- 실행: D4L_KEY=... python3 scripts/fetch_popular_ko.py
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

KEY = (os.environ.get("D4L_KEY") or os.environ.get("KCISA_LIB_KEY") or "").strip()
if not KEY:
    sys.exit("D4L_KEY 환경변수가 없습니다. (로컬 실행 시 환경변수, Actions에서는 Secret)")

BASE = "https://www.data4library.kr/api/loanItemSrchByLib"
LIBS = [("111377", "반포"), ("111140", "잠원")]
FROM_AGE, TO_AGE = 6, 13      # 유아~초등 (6~13세)
PAGE_SIZE = 30                # 도서관별 상위 30권


def cdata(s):
    s = str(s or "")
    s = re.sub(r"<!\[CDATA\[|\]\]>", "", s)
    s = re.sub(r"<[^>]*>", "", s)
    return re.sub(r"\s+", " ", s).strip()


def pick(raw, tag):
    m = re.search(r"<" + tag + r">(.*?)</" + tag + r">", raw, re.S)
    return cdata(m.group(1)) if m else ""


def fetch(lib_code):
    q = urllib.parse.urlencode({
        "authKey": KEY, "libCode": lib_code,
        "from_age": FROM_AGE, "to_age": TO_AGE,
        "pageNo": 1, "pageSize": PAGE_SIZE,
    })
    req = urllib.request.Request(f"{BASE}?{q}", headers={"User-Agent": "luka-bookshelf/3.0.0"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                xml = r.read().decode("utf-8", "replace")
            if "<doc>" not in xml:
                raise RuntimeError("빈 응답")
            return re.findall(r"<doc>(.*?)</doc>", xml, re.S)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (attempt + 1))
    raise last


def level(title, authors):
    t = title + " " + authors
    if re.search(r"(그림책|유아|보드북|사운드북|플랩북)", t):
        return "low"
    if re.search(r"(초등 ?고학년|[56]학년|중학|청소년)", t):
        return "high"
    return "mid"


merged = {}
for code, name in LIBS:
    docs = fetch(code)
    print(f"{name}({code}) → {len(docs)}권", flush=True)
    for idx, raw in enumerate(docs, start=1):
        title = pick(raw, "bookname")
        if not title:
            continue
        isbn = pick(raw, "isbn13")
        key = isbn or re.sub(r"\s+", "", title)
        item = merged.get(key)
        if not item:
            item = merged[key] = {
                "t": title[:90],
                "a": pick(raw, "authors")[:80],
                "i": isbn,
                "p": pick(raw, "publisher")[:40],
                "c": re.sub(r"^http://", "https://", pick(raw, "bookImageURL")),
                "lv": level(title, pick(raw, "authors")),
                "rk": {},
            }
        rank = int(pick(raw, "ranking") or idx)
        if name not in item["rk"] or rank < item["rk"][name]:
            item["rk"][name] = rank

items = sorted(merged.values(), key=lambda x: (min(x["rk"].values()), x["t"]))
for it in items:
    it["libs"] = [name for name in ("반포", "잠원") if name in it["rk"]]

payload = {
    "v": 1,
    "source": "도서관 정보나루 인기대출도서 (반포·잠원 · 초등 6~13세)",
    "updatedAt": time.strftime("%Y-%m-%d"),
    "range": f"만 {FROM_AGE}~{TO_AGE}세 · 도서관별 상위 {PAGE_SIZE}권",
    "total": len(items),
    "items": items,
}

body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
if KEY in body:
    sys.exit("인증키가 결과에 들어갔습니다. 중단합니다.")
dest = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "recommended-popular.json"))
with open(dest, "w", encoding="utf-8") as fh:
    fh.write(body)
print(f"저장: {dest} ({len(items)}권, {len(body.encode()) / 1024:.0f}KB)")
