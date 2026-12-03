#!/usr/bin/env python3
"""국립어린이청소년도서관 「사서추천도서」 → data/recommended-ko.json

- API 키는 GitHub Secret `KCISA_LIB_KEY`(또는 환경변수)에서만 읽는다. 결과 JSON에는 키가 들어가지 않는다.
- index.html은 이 JSON만 불러오므로 키가 웹에 노출되지 않는다.
- 실행: KCISA_LIB_KEY=... python3 scripts/fetch_recommended_ko.py
"""
import html
import json
import os
import re
import sys
import time
import urllib.request

KEY = (os.environ.get("KCISA_LIB_KEY") or os.environ.get("SERVICE_KEY") or "").strip()
if not KEY:
    sys.exit("KCISA_LIB_KEY 환경변수가 없습니다. (GitHub Secret 또는 로컬 실행 시 환경변수)")

BASE = "https://api.kcisa.kr/openapi/API_LIB_052/request"
PAGE = 500
MAX_PAGES = 12
TAG_RE = re.compile(r"<([A-Z_]+)>(.*?)</\1>", re.S)


def decode(s):
    s = str(s or "")
    s = s.replace("<![CDATA[", "").replace("]]>", "")
    s = re.sub(r"<[^>]*>", "", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def fields(raw):
    return {m.group(1): decode(m.group(2)) for m in TAG_RE.finditer(raw)}


def isbn13(raw):
    for s in re.split(r"[\s,;/]+", str(raw or "")):
        s = re.sub(r"[^0-9Xx]", "", s)
        if len(s) == 13 and re.match(r"^97[89]", s):
            return s
    return ""


def level(title, desc, author):
    """사서추천도서에는 대상 연령 칸이 따로 없어 제목·소개글의 단서로 참고 구분만 붙인다."""
    t = (title + " " + desc).lower()
    high = re.search(r"(청소년|십 ?대|중학생|중[123] ?학년|초등 ?고학년|[56]학년|고등학생)", t)
    low = re.search(r"(그림책|유아|입학|예비 ?초등|[12]학년|7살|8살|그림 ?동화|보드북)", t)
    if "그림책" in title or "유아" in title:
        return "low"
    if high:
        return "high"
    if low:
        return "low"
    if re.search(r"(글·그림|글, ?그림)", author) and len(desc) < 420:
        return "low"
    return "mid"


class EmptyPage(Exception):
    pass


def fetch(page_no):
    url = f"{BASE}?serviceKey={urllib.parse.quote(KEY)}&numOfRows={PAGE}&pageNo={page_no}"
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "luka-bookshelf/2.6.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                xml = r.read().decode("utf-8", "replace")
            if "<item>" not in xml:
                raise EmptyPage("빈 응답")
            total = int((re.search(r"<totalCount>(\d+)</totalCount>", xml) or [0, 0])[1])
            return re.findall(r"<item>(.*?)</item>", xml, re.S), total
        except EmptyPage as e:
            last = e
            time.sleep(1.0 * (attempt + 1))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (attempt + 1))
    if isinstance(last, EmptyPage):
        return [], 0
    raise last


seen, out, total = set(), [], 0
for p in range(1, MAX_PAGES + 1):
    raw_items, t = fetch(p)
    if not raw_items:
        print(f"page {p} → 빈 응답: 수집 끝", flush=True)
        break
    total = t or total
    for raw in raw_items:
        f = fields(raw)
        title = f.get("TITLE", "")
        if not title:
            continue
        isbn = isbn13(f.get("ISBN", ""))
        key = isbn or title
        if key in seen:
            continue
        seen.add(key)
        desc = f.get("DESCRIPTION", "")
        if desc == f.get("TABLE_OF_CONTENTS", ""):
            desc = ""
        sub = f.get("SUB_DESCRIPTION", "")
        recm = (re.search(r"추천년월\s*[:：]\s*([0-9-]+)", sub) or [None, ""])[1]
        libr = (re.search(r"추천사서\s*[:：]\s*(.+)$", sub) or [None, ""])[1]
        author = f.get("AUTHOR", "")
        out.append({
            "t": title[:90],
            "a": author[:80],
            "p": f.get("AFFILIATION", "")[:44],
            "i": isbn,
            "c": f.get("IMAGE_OBJECT", ""),
            "r": recm,
            "lv": level(title, desc or f.get("DESCRIPTION", ""), author),
            "d": (desc or f.get("DESCRIPTION", ""))[:150],
        })
    print(f"page {p} → {len(raw_items)} / total {total} (누적 {len(out)})", flush=True)
    if total and len(out) >= total:
        break

out.sort(key=lambda x: (x["r"] or "", x["t"]), reverse=True)

# LUKA 눈높이 큐레이션(8~10세 시작 책)을 앞에 붙인다. 없는 파일이면 그냥 넘어간다.
picks_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "recommended-ko-picks.json")
picks_path = os.path.normpath(picks_path)
if os.path.exists(picks_path):
    picks = json.load(open(picks_path, encoding="utf-8"))
    seen_pick = set()
    front = []
    for it in picks.get("items", []):
        key = it.get("i") or it.get("t")
        if not key or key in seen_pick:
            continue
        seen_pick.add(key)
        if any(o.get("i") == it.get("i") and it.get("i") for o in out):
            continue
        it["cur"] = 1
        front.append(it)
    out = front + out
    print(f"큐레이션 {len(front)}권 합침")
payload = {
    "v": 1,
    "source": "국립어린이청소년도서관 사서추천도서 (KCISA API_LIB_052)",
    "updatedAt": time.strftime("%Y-%m-%d"),
    "total": len(out),
    "items": out,
}

dest = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "data/recommended-ko.json")
os.makedirs(os.path.dirname(dest), exist_ok=True)
body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
if KEY in body:
    sys.exit("API 키가 결과에 들어갔습니다. 중단합니다.")
with open(dest, "w", encoding="utf-8") as fh:
    fh.write(body)
print(f"저장: {dest} ({len(out)}권, {len(body.encode()) / 1024:.0f}KB)")
