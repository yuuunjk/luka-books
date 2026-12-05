#!/usr/bin/env python3
"""신동초 또래 목록 만들기 (오프라인)

신동초등학교 도서관은 학교도서관(독서로 DLS)이라 대출 순위를 공개 API로 받을 수 없다.
(정보나루 참여 대상은 공공도서관·공공 작은도서관뿐 — 학교도서관 제외,
 독서로 검색 API는 2026-12 기준 미개방)
그래서 같은 나이(8~10세·11~12세) 사서추천도서에서 만화책을 뺀 목록을 '또래 추천'으로 만든다.
D4L_KEY가 있는 환경에서는 fetch_sindong_ko.py가 전국 초등 인기대출로 이 파일을 덮어쓸 수 있다.
"""
import json, re, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "recommended-ko.json")
DST = os.path.join(ROOT, "data", "recommended-sindong.json")

COMIC = re.compile(r"(만화|학습만화|코믹|카툰|Why\?|Who\?|who\?|살아남기|보물찾기|흔한남매|쿠키런|신비아파트|마법천자문|내일은 실험왕|내일은 발명왕|엉덩이 탐정|도티|잠뜰)")

def is_comic(it):
    return bool(COMIC.search(it.get("t", "") + " " + it.get("a", "")))

data = json.load(open(SRC, encoding="utf-8"))
items = data.get("items", [])

def pick(level, n=24):
    pool = [x for x in items if x.get("lv") == level and x.get("t") and not is_comic(x) and x.get("d")]
    pool.sort(key=lambda x: (0 if x.get("cur") else 1, x.get("t", "")))
    out = []
    seen = set()
    for x in pool:
        k = x.get("i") or x.get("t")
        if k in seen:
            continue
        seen.add(k)
        out.append({
            "t": x["t"], "a": x.get("a", ""), "i": x.get("i", ""),
            "p": x.get("p", ""), "c": x.get("c", ""),
            "lv": level, "d": x.get("d", ""), "src": "sindong"
        })
        if len(out) >= n:
            break
    return out

payload = {
    "v": 1,
    "source": "신동초 또래 추천 — 같은 나이(8~10·11~12세) 사서추천도서, 만화 제외",
    "note": "신동초 도서관 대출 순위는 학교도서관(독서로 DLS) 전용이라 공개 API가 없어요. 대신 같은 나이 사서추천에서 만화책을 뺀 목록을 담았습니다.",
    "updatedAt": "2026-12-05",
    "total": 0,
    "items": []
}
payload["items"] = pick("mid") + pick("high")
payload["total"] = len(payload["items"])
body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
open(DST, "w", encoding="utf-8").write(body)
print("saved", DST, payload["total"], "items", os.path.getsize(DST), "bytes")
