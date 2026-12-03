#!/usr/bin/env python3
"""영어 추천도서(AR 수준별) 큐레이션 → data/recommended-en.json

- 책의 ISBN·표지·쪽수는 Open Library(1차)·Google Books(폴백)에서 확인해 채운다.
- AR 지수는 미국 Accelerated Reader 기준으로 널리 알려진 값을 소수 한 자리로 적었다(참고용).
- 실행: python3 scripts/build_recommended_en.py
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

# (제목, 지은이, AR 지수, 한 줄 소개)
BOOKS = [
    ("Frog and Toad Are Friends", "Arnold Lobel", 2.9, "개구리와 두꺼비의 다정한 우정 이야기. 짧은 문장과 그림이 많아 영어 첫 챕터북으로 좋아요."),
    ("Frog and Toad Together", "Arnold Lobel", 2.9, "쿠키를 나눠 먹는 이야기 등 다섯 편. 대화가 쉬워 소리 내어 읽기 좋아요."),
    ("Frog and Toad All Year", "Arnold Lobel", 2.6, "봄부터 겨울까지 두 친구가 함께 보내는 사계절 이야기."),
    ("Days with Frog and Toad", "Arnold Lobel", 2.5, "연날리기, 생일잔치 같은 소소한 하루들. 문장이 짧고 반복이 많아요."),
    ("Owl at Home", "Arnold Lobel", 2.7, "혼자 사는 부엉이의 엉뚱하고 따뜻한 다섯 이야기."),
    ("Mouse Soup", "Arnold Lobel", 2.4, "생쥐가 위기를 지혜로 넘기는 짧은 동화. 읽기 쉬운 문장."),
    ("Mouse Tales", "Arnold Lobel", 2.5, "아빠 생쥐가 들려주는 일곱 가지 이야기."),
    ("Nate the Great", "Marjorie Weinman Sharmat", 2.0, "아이 탐정 네이트의 첫 사건. 짧고 명쾌해서 처음 영어책으로 좋아요."),
    ("Nate the Great Goes Undercover", "Marjorie Weinman Sharmat", 2.4, "쓰레기통을 뒤지는 무언가를 찾아 나서는 네이트."),
    ("Henry and Mudge", "Cynthia Rylant", 2.7, "외로운 헨리와 커다란 강아지 머지의 첫 만남."),
    ("Henry and Mudge in Puddle Trouble", "Cynthia Rylant", 2.4, "비 오는 날 물웅덩이에서 벌어지는 소동."),
    ("Amelia Bedelia", "Peggy Parish", 2.5, "말을 글자 그대로 알아듣는 아멜리아의 웃긴 실수들."),
    ("Mercy Watson to the Rescue", "Kate DiCamillo", 2.7, "토스트를 사랑하는 돼지 머시의 유쾌한 소동."),
    ("Mercy Watson Goes for a Ride", "Kate DiCamillo", 2.6, "머시가 자동차 운전대를 잡는 날."),
    ("Dinosaurs Before Dark", "Mary Pope Osborne", 2.6, "마법의 시간여행 1권. 공룡 시대로 떠나는 짧은 모험."),
    ("The Knight at Dawn", "Mary Pope Osborne", 2.9, "마법의 시간여행 2권. 중세 성에서 만나는 기사."),
    ("Mummies in the Morning", "Mary Pope Osborne", 2.7, "마법의 시간여행 3권. 고대 이집트 피라미드 속으로."),
    ("Pirates Past Noon", "Mary Pope Osborne", 2.8, "마법의 시간여행 4권. 해적선을 타고 보물섬으로."),
    ("Junie B. Jones and the Stupid Smelly Bus", "Barbara Park", 2.8, "학교 가는 버스가 무서운 주니의 첫날 이야기. 웃음이 많은 문장."),
    ("The Magic Finger", "Roald Dahl", 3.1, "사냥을 좋아하는 이웃에게 마법 손가락을 쓰는 소녀 이야기."),
    ("Fantastic Mr. Fox", "Roald Dahl", 4.1, "멋쟁이 여우 아빠와 세 농부의 지혜 겨루기."),
    ("The Twits", "Roald Dahl", 4.4, "심술궂은 트위트 부부에게 벌어지는 통쾌한 복수."),
    ("Charlie and the Chocolate Factory", "Roald Dahl", 4.8, "초콜릿 공장에 초대된 찰리의 놀라운 하루."),
    ("Charlotte's Web", "E. B. White", 4.4, "돼지 윌버와 거미 샬럿의 감동적인 우정."),
    ("Flat Stanley", "Jeff Brown", 4.0, "납작해진 스탠리가 우표를 붙여 여행을 떠나요."),
    ("The Boxcar Children", "Gertrude Chandler Warner", 3.9, "화물차에서 살아가는 네 남매의 첫 번째 이야기."),
    ("My Father's Dragon", "Ruth Stiles Gannett", 4.1, "아빠가 어릴 적 용을 구하러 떠난 모험."),
    ("Dog Man", "Dav Pilkey", 2.6, "경찰견과 고양이 악당의 만화 같은 모험. 그림이 많아 부담이 적어요."),
    ("The Bad Guys", "Aaron Blabey", 2.4, "나쁜 동물들이 착한 일을 하려다 벌어지는 소동."),
    ("Hi! Fly Guy", "Tedd Arnold", 1.6, "파리 한 마리와 소년의 친구 맺기. 아주 짧은 문장."),
    ("There Is a Bird on Your Head!", "Mo Willems", 1.0, "코끼리 머리에 새가 앉는 웃긴 상황. 대화만으로 된 책."),
    ("Cam Jansen and the Mystery of the Stolen Diamonds", "David A. Adler", 3.4, "사진처럼 기억하는 카메라 같은 소녀의 추리."),
    ("Stink: The Incredible Shrinking Kid", "Megan McDonald", 3.0, "주디의 동생 스팅크가 작아지는 상상을 하는 이야기."),
    ("Ivy + Bean", "Annie Barrows", 3.2, "정반대인 두 여자아이가 친구가 되는 이야기."),
    ("A to Z Mysteries: The Absent Author", "Ron Roy", 3.4, "A부터 시작하는 미스터리 시리즈 1권."),
]

OPEN_LIB = "https://openlibrary.org/search.json"
GDATA = "https://books.google.com/books/feeds/volumes"


def get_json(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "luka-bookshelf/2.6.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def pick_isbn(values):
    for v in values or []:
        v = re.sub(r"[^0-9Xx]", "", str(v))
        if len(v) == 13 and re.match(r"^97[89]", v):
            return v
    return ""


def from_openlibrary(title, author):
    q = urllib.parse.quote(f"{title} {author}")
    data = get_json(f"{OPEN_LIB}?q={q}&limit=5&fields=title,author_name,isbn,cover_i,number_of_pages_median")
    docs = data.get("docs") or []
    want = title.lower().split(":")
    for d in docs:
        t = (d.get("title") or "").lower()
        if not all(part.strip() and part.strip() in t for part in want[:1]):
            continue
        isbn = pick_isbn(d.get("isbn"))
        if isbn:
            return {
                "i": isbn,
                "c": f"https://covers.openlibrary.org/b/id/{d['cover_i']}-M.jpg" if d.get("cover_i") else "",
                "p": int(d.get("number_of_pages_median") or 0),
            }
    return None


def from_gdata(title, author):
    q = urllib.parse.quote(f'intitle:"{title}" inauthor:{author.split()[-1]}')
    data = get_json(f"{GDATA}?q={q}&alt=json&max-results=5")
    for e in (data.get("feed", {}).get("entry") or []):
        ids = [x.get("$t", "") for x in (e.get("dc$identifier") or [])]
        isbn = pick_isbn([i.split(":")[-1] for i in ids])
        if not isbn:
            continue
        links = e.get("link") or []
        cover = ""
        for l in links:
            if "thumbnail" in (l.get("rel") or ""):
                cover = (l.get("href") or "").replace("http://", "https://")
        pages = 0
        for f in (e.get("dc$format") or []):
            m = re.search(r"(\d+)\s*pages", f.get("$t", ""))
            if m:
                pages = int(m.group(1))
        return {"i": isbn, "c": cover, "p": pages}
    return None


def level_of(ar):
    if ar < 2.7:
        return "a"        # AR 2.0~2.9 (쉬움)
    if ar <= 3.3:
        return "b"        # AR 2.7~3.3 (기본)
    return "c"            # AR 3.5+


out = []
for idx, (title, author, ar, blurb) in enumerate(BOOKS, 1):
    meta = None
    for attempt in range(2):
        try:
            meta = from_openlibrary(title, author)
            if meta:
                break
            meta = from_gdata(title, author)
            if meta:
                break
        except Exception as e:  # noqa: BLE001
            print(f"  ! {title}: {e}", file=sys.stderr)
        time.sleep(0.6)
    if not meta:
        print(f"  ! 건너뜀(정보 없음): {title}", file=sys.stderr)
        continue
    out.append({
        "t": title,
        "a": author,
        "i": meta["i"],
        "c": meta["c"],
        "p": meta["p"],
        "ar": ar,
        "lv": level_of(ar),
        "d": blurb,
    })
    print(f"{idx:2d}. {title} → {meta['i']} ar{ar}")
    time.sleep(0.4)

payload = {
    "v": 1,
    "source": "직접 고른 영어책 + 미국 Accelerated Reader(AR) 지수 (참고용)",
    "updatedAt": time.strftime("%Y-%m-%d"),
    "total": len(out),
    "items": out,
}
dest = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "data/recommended-en.json")
os.makedirs(os.path.dirname(dest), exist_ok=True)
with open(dest, "w", encoding="utf-8") as fh:
    json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
print(f"저장: {dest} ({len(out)}권)")
