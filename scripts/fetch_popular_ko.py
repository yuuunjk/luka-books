#!/usr/bin/env python3
"""도서관 정보나루 인기대출도서 → data/recommended-popular.json

반포도서관(111377)·잠원도서관(111140)에서 초등 저·중학년(8~10세)과 고학년(11~12세)이
많이 빌린 책을 나이대별로 받아 추천도서의 「반포·잠원 인기」 목록으로 저장한다.

- 만화책(학습만화 포함)은 이 목록에서 뺀다.
- 인증키는 환경변수 `D4L_KEY`(없으면 `KCISA_LIB_KEY`)에서만 읽는다. 결과 JSON에는 키가 들어가지 않는다.
- 정보나루 참여 대상은 공공도서관·공공 작은도서관뿐이라 학교도서관(신동초)은 이 API로 받을 수 없다.
  신동초 목록은 `fetch_sindong_ko.py` 참고.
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
BANDS = [("a8", "mid"), ("a10", "mid"), ("a12", "high")]  # 8~9세·10~11세 → 8~10 / 12~13세 → 11~12
PAGE_SIZE = 30
COMIC = re.compile(r"(만화|학습만화|코믹|카툰|Why\?|Who\?|who\?|살아남기|보물찾기|흔한남매|쿠키런|신비아파트|마법천자문|내일은 실험왕|내일은 발명왕|엉덩이 탐정|도티|잠뜰)")


def cdata(s):
    s = str(s or "")
    s = re.sub(r"<!\[CDATA\[|\]\]>", "", s)
    s = re.sub(r"<[^>]*>", "", s)
    return re.sub(r"\s+", " ", s).strip()


def pick(raw, tag):
    m = re.search(r"<" + tag + r">(.*?)</" + tag + r">", raw, re.S)
    return cdata(m.group(1)) if m else ""


def fetch(lib_code, age):
    q = urllib.parse.urlencode({
        "authKey": KEY, "libCode": lib_code, "age": age,
        "pageNo": 1, "pageSize": PAGE_SIZE,
    })
    req = urllib.request.Request(f"{BASE}?{q}", headers={"User-Agent": "luka-bookshelf/3.1.0"})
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


merged = {}
for code, name in LIBS:
    for age, lv in BANDS:
        docs = fetch(code, age)
        print(f"{name}({code}) {age} → {len(docs)}권", flush=True)
        for idx, raw in enumerate(docs, start=1):
            title = pick(raw, "bookname")
            if not title or COMIC.search(title + " " + pick(raw, "authors")):
                continue
            isbn = pick(raw, "isbn13")
            key = isbn or re.sub(r"\s+", "", title)
            item = merged.get(key)
            if not item:
                item = merged[key] = {
                    "t": title[:90], "a": pick(raw, "authors")[:80], "i": isbn,
                    "p": pick(raw, "publisher")[:40],
                    "c": re.sub(r"^http://", "https://", pick(raw, "bookImageURL")),
                    "lv": lv, "rk": {}, "src": "pop",
                }
            elif lv == "high":
                item["lv"] = "high"
            rank = int(pick(raw, "ranking") or idx)
            rk_key = name + age
            if rk_key not in item["rk"] or rank < item["rk"][rk_key]:
                item["rk"][rk_key] = rank

items = list(merged.values())
for it in items:
    by_lib = {}
    for k, v in it["rk"].items():
        lib = re.sub(r"a(8|10|12)$", "", k)
        by_lib[lib] = min(by_lib.get(lib, 9999), v)
    it["rk"] = by_lib
    it["libs"] = [n for n in ("반포", "잠원") if n in by_lib]
items.sort(key=lambda x: (min(x["rk"].values()) if x["rk"] else 999, x["t"]))

payload = {
    "v": 2,
    "source": "도서관 정보나루 인기대출도서 (반포·잠원 · 8~10세 / 11~12세, 만화 제외)",
    "updatedAt": time.strftime("%Y-%m-%d"),
    "range": f"8~12세 · 도서관별 나이대 상위 {PAGE_SIZE}권",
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
