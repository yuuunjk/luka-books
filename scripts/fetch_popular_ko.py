#!/usr/bin/env python3
"""도서관 정보나루 인기대출도서 → data/recommended-popular.json

서초구 전체 도서관(dtl_region=11220)에서 아이들이 많이 빌린 책을 나이대별로 받아
추천도서의 「🏛 서초구 도서관 인기」 목록으로 저장한다.

- 만화책(학습만화 포함)은 이 목록에서 뺀다.
- 8~10세(mid): 8~9세(age=8) 인기 목록 상위 40권.
- 11~12세(high): 12~13세(age=12) 인기 목록 500위까지에서 **진짜 초등 고학년 책만** 고른다.
  ① 부가기호(addition_symbol)로 거른다 — 첫째 자리 `7`(아동)·`4`(청소년)만 남기고
     `0`(교양)·`1`(실용)·`5`·`6`(학습참고서)·`9`(전문)는 뺀다. 둘째 자리 `7`(그림책·만화)도 뺀다.
     부가기호가 없는 책은 아동·청소년인지 확인할 수 없으므로 넣지 않는다.
  ② 6~7세(age=6)·영유아(age=0) 인기 목록에 함께 오르는 책은 더 어린 아이들이 읽는 책이라 뺀다.
  ③ 8~9세 상위 40권(mid)에 이미 있는 책은 11~12세에서 겹치지 않게 뺀다.
  ④ 제목의 그림책·유아 키워드(PICTURE), 저학년 전용 브랜드·시리즈(LOWGRADE), 총류(0xx) 교양서도 뺀다.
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
PAGES_YOUNG = 2           # 영유아(0)·6~7세(6) 인기 목록 — 어린 책을 가려내는 데 쓴다
PAGES_MID = 3             # 8~9세 인기 — 8~10세 목록의 바탕 (상위 300권)
PAGES_HIGH = 5            # 12~13세 인기 — 그림책·만화를 걷어내면 뒤쪽에 고학년 책이 많다 (500권)
KEEP_MID = 40
KEEP_HIGH = 40
COMIC = re.compile(r"(만화|학습만화|코믹|카툰|Why\?|Who\?|who\?|살아남기|보물찾기|흔한남매|쿠키런|신비아파트|마법천자문|내일은 실험왕|내일은 발명왕|엉덩이 탐정|도티|잠뜰|설민석|한국사 대모험|세계사 대모험|카카오프렌즈|놓지 마)")
PICTURE = re.compile(r"(그림책|유치원|팝업북|보드북|팬티|알사탕|선녀님|층짜리|100층|수영장|여름휴가|이상한 엄마|슈퍼 거북|정말 마음일까|아기|아장아장)")
LOWGRADE = re.compile(r"(떡집|좋은책어린이|아이좋은사람들|키즈엠|노란돼지|별하나책)")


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
    req = urllib.request.Request(f"{BASE}?{q}", headers={"User-Agent": "luka-bookshelf/3.4.0"})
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
    """나이 목록(age)들을 합쳐 (키, 제목, 지은이, 출판사, ISBN, 표지, 순위, 분류·부가기호) 목록으로 — 만화는 뺀다."""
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
                    "cls": pick(raw, "class_no"),
                    "sym": pick(raw, "addition_symbol"),
                })
    return out


def high_ok(row, young_keys, mid_keys):
    """11~12세(초등 고학년)에 넣어도 되는 책인지 — 부가기호·나이 목록·그림책 키워드로 판단한다."""
    sym = row["sym"]
    if len(sym) < 3:                 # 부가기호가 없으면 아동·청소년 책인지 확인할 수 없다
        return False
    if sym[0] not in "74":           # 7 아동 · 4 청소년만 (0 교양·1 실용·5·6 학습참고서·9 전문 제외)
        return False
    if sym[1] == "7":                # 발행형태 '그림책·만화'
        return False
    if row["cls"].startswith("0"):   # 총류(백과·교양) — 어른 교양서가 아동으로 잘못 실리는 경우가 있다
        return False
    text = f'{row["t"]} {row["a"]} {row["p"]}'
    if COMIC.search(text) or PICTURE.search(row["t"]) or LOWGRADE.search(text):
        return False
    if row["k"] in young_keys or row["k"] in mid_keys:
        return False
    return True


def make_item(row, lv):
    return {
        "t": row["t"], "a": row["a"], "i": row["i"], "p": row["p"], "c": row["c"],
        "lv": lv, "rk": {REGION_NAME: row["rk"]}, "libs": [],
    }


kid0 = band([0], PAGES_YOUNG)      # 영유아 인기 — 그림책을 가려낸다
kid6 = band([6], PAGES_YOUNG)      # 6~7세 인기 — 저학년 책을 가려낸다
kid8 = band([8], PAGES_MID)        # 8~9세 인기 — 8~10세 목록의 바탕
kid12 = band([12], PAGES_HIGH)     # 12~13세 인기 — 어른 책·그림책이 섞여 들어온다
young_keys = {r["k"] for r in kid0} | {r["k"] for r in kid6}

mid = kid8[:KEEP_MID]
mid_keys = {r["k"] for r in mid}
high = [r for r in kid12 if high_ok(r, young_keys, mid_keys)][:KEEP_HIGH]

print(f"모수 — 영유아 {len(kid0)}권 · 6~7세 {len(kid6)}권 · 8~9세 {len(kid8)}권 · 12~13세 {len(kid12)}권", flush=True)
print(f"11~12세로 남은 책 {len(high)}권: " + " / ".join(r["t"] for r in high[:8]) + (" …" if len(high) > 8 else ""), flush=True)

items = [make_item(r, "mid") for r in mid] + [make_item(r, "high") for r in high]
items.sort(key=lambda x: (min(x["rk"].values()) if x["rk"] else 9999, x["t"]))

payload = {
    "v": 4,
    "source": "도서관 정보나루 인기대출도서 (서초구 전체 · 8~10세 / 11~12세, 만화 제외)",
    "updatedAt": time.strftime("%Y-%m-%d"),
    "range": "서초구 전체 · 8~9세 인기 상위 40권 + 12~13세 인기 500권 중 부가기호가 아동·청소년이고 영유아·6~7세·8~9세 인기와 겹치지 않는 책",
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
