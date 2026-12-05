#!/usr/bin/env python3
"""도서관 정보나루 인기대출도서 → data/recommended-popular.json

서초구 전체 도서관(dtl_region=11220)에서 초등이 많이 빌린 책을 나이대별로 받아
추천도서의 「🏛 서초구 도서관 인기」 목록으로 저장한다.

- 만화책(학습만화 포함)은 이 목록에서 뺀다.
- 8~10세: 8~9세(age=8) 인기 목록에서 고른다.
- 11~12세: 12~13세(age=12) 인기 목록에는 중학생·어른 책(소설·사피엔스 같은 교양서)이 섞여 들어온다.
  그래서 6~9세 인기 목록에도 오르는 어린이 책 가운데 8~10세 목록에 없는 책만 11~12세로 둔다.
  (그림책·유아서는 11~12세에서 뺀다)
- 인증키는 환경변수 `D4L_KEY`(없으면 `KCISA_LIB_KEY`)에서만 읽는다. 결과 JSON에는 키가 들어가지 않는다.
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

BASE = "https://www.data4library.kr/api/loanItemSrch"
REGION = "11220"          # 서울특별시 서초구
REGION_NAME = "서초구"
PAGE_SIZE = 100
PAGES = 3                 # 나이대별 상위 300권까지 본다
KEEP_MID = 40
KEEP_HIGH = 40
COMIC = re.compile(r"(만화|학습만화|코믹|카툰|Why\?|Who\?|who\?|살아남기|보물찾기|흔한남매|쿠키런|신비아파트|마법천자문|내일은 실험왕|내일은 발명왕|엉덩이 탐정|도티|잠뜰)")
PICTURE = re.compile(r"(그림책|유치원|팬티|알사탕|선녀님)")


def cdata(s):
    s = str(s or "")
    s = re.sub(r"<!\[CDATA\[|\]\]>", "", s)
    s = re.sub(r"<[^>]*>", "", s)
    return re.sub(r"\s+", " ", s).strip()


def pick(raw, tag):
    m = re.search(r"<" + tag + r">(.*?)</" + tag + r">", raw, re.S)
    return cdata(m.group(1)) if m else ""


def fetch(age, page):
    q = urllib.parse.urlencode({
        "authKey": KEY, "dtl_region": REGION, "age": age,
        "pageNo": page, "pageSize": PAGE_SIZE,
    })
    req = urllib.request.Request(f"{BASE}?{q}", headers={"User-Agent": "luka-bookshelf/3.1.0"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                xml = r.read().decode("utf-8", "replace")
            if "<doc>" not in xml:
                raise RuntimeError("빈 응답")
            return re.findall(r"<doc>(.*?)</doc>", xml, re.S)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (attempt + 1))
    raise last


# 같은 책의 여러 권이 목록을 채우지 않게, 괄호·끝 번호를 떼고 한 권만 남긴다
def title_key(t):
    s = re.sub(r"\([^)]*\)", "", str(t or ""))
    s = re.sub(r"[\s:·,.\-–—/]*\d+\s*(권|부)?\s*$", "", s)
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s).lower()


def band(ages, pages):
    """나이 목록(age)들을 합쳐 (키, 제목, 지은이, 출판사, ISBN, 표지, 순위) 목록으로 — 만화는 뺀다."""
    out, seen = [], set()
    for age in ages:
        for page in range(1, pages + 1):
            docs = fetch(age, page)
            print(f"서초구 age={age} page={page} → {len(docs)}권", flush=True)
            if not docs:
                break
            for idx, raw in enumerate(docs):
                title = pick(raw, "bookname")
                authors = pick(raw, "authors")
                if not title or COMIC.search(title + " " + authors):
                    continue
                k = title_key(title)
                if not k or k in seen:
                    continue
                seen.add(k)
                rank = int(pick(raw, "ranking") or ((page - 1) * PAGE_SIZE + idx + 1))
                out.append({
                    "k": k, "t": title[:90], "a": authors[:80],
                    "i": pick(raw, "isbn13"), "p": pick(raw, "publisher")[:40],
                    "c": re.sub(r"^http://", "https://", pick(raw, "bookImageURL")),
                    "rk": rank,
                })
    return out


def make_item(row, lv):
    return {
        "t": row["t"], "a": row["a"], "i": row["i"], "p": row["p"], "c": row["c"],
        "lv": lv, "rk": {REGION_NAME: row["rk"]}, "libs": [],
    }


kid8 = band([8], PAGES)          # 8~9세 인기 — 8~10세 목록의 바탕
kid6 = band([6], 2)              # 6~7세 인기 — 어린이 책인지 가려내는 데 함께 쓴다
kid12 = band([12], PAGES)        # 12~13세 인기 — 어른 책이 섞여 들어온다
kid_keys = {r["k"] for r in kid8} | {r["k"] for r in kid6}

mid = kid8[:KEEP_MID]
mid_keys = {r["k"] for r in mid}
high = [r for r in kid12
        if r["k"] in kid_keys and r["k"] not in mid_keys and not PICTURE.search(r["t"])][:KEEP_HIGH]

items = [make_item(r, "mid") for r in mid] + [make_item(r, "high") for r in high]
items.sort(key=lambda x: (min(x["rk"].values()) if x["rk"] else 9999, x["t"]))

payload = {
    "v": 3,
    "source": "도서관 정보나루 인기대출도서 (서초구 전체 · 8~10세 / 11~12세, 만화 제외)",
    "updatedAt": time.strftime("%Y-%m-%d"),
    "range": f"서초구 전체 · 8~9세·12~13세 인기 목록에서 만화를 뺀 책",
    "total": len(items),
    "items": items,
}

body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
if KEY in body:
    sys.exit("인증키가 결과에 들어갔습니다. 중단합니다.")
dest = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "recommended-popular.json"))
with open(dest, "w", encoding="utf-8") as fh:
    fh.write(body)
lv_count = {}
for it in items:
    lv_count[it["lv"]] = lv_count.get(it["lv"], 0) + 1
print(f"저장: {dest} ({len(items)}권 {lv_count}, {len(body.encode()) / 1024:.0f}KB)")
