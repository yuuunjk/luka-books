#!/usr/bin/env python3
"""신동초 또래 목록 갱신 (선택) → data/recommended-sindong.json

확인한 한계
- 도서관 정보나루 참여 대상: 전국 공공도서관·공공 작은도서관. **학교도서관은 참여 불가**
  (정보나루 공지 2026-01 '도서관 빅데이터 분석·활용 시스템' 참여 대상 안내).
- 신동초등학교 도서관은 학교도서관(독서로 DLS)이라 학교별 대출 순위를 공개 API로 받을 수 없다.
  독서로의 검색 API는 2026-12 기준 개방되지 않았고(문의 접수만 확인), '우리학교 도서검색'은
  로그인 없이 조회되지만 인기 순위·대출 통계는 제공하지 않는다.

그래서 이 스크립트는 D4L_KEY가 있을 때 **전국 초등(8~10세·11~12세) 인기대출**을 받아
신동초 또래의 대체 목록으로 저장한다. 화면에는 '신동초 또래'로 표시하고, 학교 자체 순위가
아니라는 안내를 함께 보여 준다. 실제 학교 순위 자료가 생기면 이 파일만 바꾸면 된다.

- 실행: D4L_KEY=... python3 scripts/fetch_sindong_ko.py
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
    sys.exit("D4L_KEY 환경변수가 없습니다.")

BASE = "https://www.data4library.kr/api/loanItemSrch"
REGION = "11"          # 서울
DTL = "11650"          # 서초구
BANDS = [("a8", "mid"), ("a10", "mid"), ("a12", "high")]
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


def fetch(age):
    q = urllib.parse.urlencode({
        "authKey": KEY, "age": age, "region": REGION, "dtl_region": DTL,
        "pageNo": 1, "pageSize": PAGE_SIZE,
    })
    req = urllib.request.Request(f"{BASE}?{q}", headers={"User-Agent": "luka-bookshelf/3.1.0"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                xml = r.read().decode("utf-8", "replace")
            return re.findall(r"<doc>(.*?)</doc>", xml, re.S)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (attempt + 1))
    raise last


items, seen = [], set()
for age, lv in BANDS:
    for raw in fetch(age):
        title = pick(raw, "bookname")
        if not title or COMIC.search(title + " " + pick(raw, "authors")):
            continue
        isbn = pick(raw, "isbn13")
        key = isbn or re.sub(r"\s+", "", title)
        if key in seen:
            continue
        seen.add(key)
        items.append({
            "t": title[:90], "a": pick(raw, "authors")[:80], "i": isbn,
            "p": pick(raw, "publisher")[:40],
            "c": re.sub(r"^http://", "https://", pick(raw, "bookImageURL")),
            "lv": lv, "d": "", "src": "sindong",
        })

payload = {
    "v": 2,
    "source": "서초구 공공도서관 초등 인기대출 (신동초 또래 대체 목록 · 만화 제외)",
    "note": "신동초 도서관 대출 순위는 학교도서관(독서로 DLS) 전용이라 공개 API가 없어요. 같은 나이(8~10·11~12세) 서초구 공공도서관 인기대출로 대신 채웠습니다.",
    "updatedAt": time.strftime("%Y-%m-%d"),
    "total": len(items),
    "items": items,
}
body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
if KEY in body:
    sys.exit("인증키가 결과에 들어갔습니다. 중단합니다.")
dest = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "recommended-sindong.json"))
with open(dest, "w", encoding="utf-8") as fh:
    fh.write(body)
print(f"저장: {dest} ({len(items)}권)")
