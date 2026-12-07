"""카카오·구글북스 제목 매칭(시리즈·판본 보호) 단위 테스트.

index.html 안의 실제 함수를 그대로 뽑아 quickjs에서 돌린다.
실행: python3 scripts/test_series_match.py
"""
import re
import sys
import quickjs

SRC = open("index.html", encoding="utf-8").read()


def between(start_marker, end_marker):
    i = SRC.index(start_marker)
    j = SRC.index(end_marker, i)
    return SRC[i:j]


def func(name):
    """`function name(...) { ... }` 를 이름으로 찾아 중괄호 짝까지 뽑는다."""
    m = re.search(r"\n(?:async )?function " + re.escape(name) + r"\(", SRC)
    if not m:
        raise SystemExit("함수를 못 찾음: " + name)
    i = SRC.index("{", m.end() - 1)
    depth, k, n = 0, i, len(SRC)
    in_s = None
    while k < n:
        c = SRC[k]
        if in_s:
            if c == "\\":
                k += 2
                continue
            if c == in_s:
                in_s = None
        elif c in "\"'`":
            in_s = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return SRC[m.start() + 1:k + 1]
        k += 1
    raise SystemExit("함수 끝을 못 찾음: " + name)


PRELUDE = """
globalThis.__logs = [];
const console = { log: (...a) => __logs.push(a.map(String).join(" ")), warn: () => {} };
const asArr = x => Array.isArray(x) ? x : (x ? [x] : []);
const httpsUrl = u => String(u || "").trim().replace(/^http:/, "https:");
const flatQ = s => String(s == null ? "" : s).toLowerCase().replace(/[^0-9a-z가-힣ㄱ-ㅎㅏ-ㅣ]/g, "");
const normIsbn = v => String(v || "").replace(/[^0-9Xx]/g, "").toUpperCase();
const isKo = s => /[가-힣]/.test(String(s || ""));
const COVER_PLACEHOLDER = /no-image|no_image|noimg|no_img|blank\\.gif|spacer|default_cover/i;
function guessGenre() { return "story"; }
function kakaoReady() { return true; }
let KAKAO_FAKE = [];
async function kakaoSearch(q) { return (KAKAO_FAKE[q] || []).map(x => Object.assign({}, x)); }
let FETCH_FAKE = {};
async function fetchJSON(url) {
  const u = decodeURIComponent(url);
  for (const k of Object.keys(FETCH_FAKE)) { if (u.indexOf(k) >= 0) return FETCH_FAKE[k]; }
  return { items: [] };
}
"""

PARTS = [
    func("isKoreanIsbn"),
    func("cleanTitle"),
    func("searchTitleBase"),
    func("seriesHint"),
    func("titleKey"),
    between("/* ---------- v3.4.1: 시리즈·판본이 다른 책의", "async function kakaoByIsbn("),
    func("kakaoByIsbn"),
    between("/* ---------- 2-1) Google Books API", "/* ---------- 3) Open Library"),
]

JS = PRELUDE + "\n".join(PARTS) + r"""
// ---------- 테스트 ----------
const out = [];
function ok(name, cond, detail) { out.push((cond ? "PASS " : "FAIL ") + name + (cond ? "" : "  << " + detail)); }
function book(t, a, p, cover) { return { title: t, author: a || "", publisher: p || "", cover: cover === undefined ? "https://img/1.jpg" : cover, isbn: "", total: 0 }; }

(async () => {
  // 1) 괄호로 시리즈가 붙은 제목 — Who? 는 절대 나오면 안 된다
  KAKAO_FAKE = {
    "장 앙리 파브르 (새싹 위인전)": [
      book("Who? 장 앙리 파브르", "김누리", "다산어린이"),
      book("(새싹 위인전) 장 앙리 파브르", "글 이수현", "비룡소"),
      book("장 앙리 파브르", "홍길동", "아무출판")
    ]
  };
  let r = await kakaoByTitle("장 앙리 파브르 (새싹 위인전)", "");
  ok("괄호 시리즈 · Who? 배제 + 새싹 위인전 선택", r && r.title === "(새싹 위인전) 장 앙리 파브르", JSON.stringify(r));

  // 2) 괄호 없이 제목 끝에 붙은 `새싹위인전`
  KAKAO_FAKE = {
    "장앙리파브르 새싹위인전": [
      book("Who? 장 앙리 파브르", "김누리", "다산어린이"),
      book("(새싹 위인전 56) 장 앙리 파브르", "글 이수현", "비룡소"),
      book("장 앙리 파브르", "홍길동", "아무출판")
    ],
    "장앙리파브르": [],
    "새싹위인전 장앙리파브르": []
  };
  r = await kakaoByTitle("장앙리파브르 새싹위인전", "");
  ok("붙은 시리즈 낱말 · Who? 배제 + 새싹 판본 선택", r && r.title === "(새싹 위인전 56) 장 앙리 파브르", JSON.stringify(r));

  // 3) 새싹 판본이 없을 때 — Who? 를 붙이느니 표지를 비운다(null)
  KAKAO_FAKE = {
    "장 앙리 파브르": [ book("Who? 장 앙리 파브르", "김누리", "다산어린이") ],
    "장 앙리 파브르 (새싹 위인전)": [ book("Who? 장 앙리 파브르", "김누리", "다산어린이") ],
    "새싹 위인전 장 앙리 파브르": []
  };
  r = await kakaoByTitle("장 앙리 파브르 (새싹 위인전)", "");
  ok("다른 시리즈(Who?)만 있으면 null", r === null, JSON.stringify(r));

  // 4) 일반 책 — 같은 제목 판본은 그대로 고른다
  KAKAO_FAKE = {
    "해리 포터와 마법사의 돌": [
      book("해리 포터와 마법사의 돌", "J.K. 롤링", "문학수첩"),
      book("해리 포터와 마법사의 돌 2", "J.K. 롤링", "문학수첩")
    ]
  };
  r = await kakaoByTitle("해리 포터와 마법사의 돌", "J.K. 롤링");
  ok("일반 책 · 정확한 제목 우선", r && r.title === "해리 포터와 마법사의 돌", JSON.stringify(r));

  // 5) 일반 책인데 후보가 만화판뿐이면 붙이지 않는다
  KAKAO_FAKE = { "그리스 로마 신화": [ book("만화로 보는 그리스 로마 신화 1", "이현세", "가나출판사") ] };
  r = await kakaoByTitle("그리스 로마 신화", "");
  ok("만화판 표식 배제", r === null, JSON.stringify(r));

  // 6) 제목 자체가 Who? 시리즈면 그 판본을 쓴다
  KAKAO_FAKE = { "Who? 장 앙리 파브르": [ book("Who? 장 앙리 파브르", "김누리", "다산어린이") ] };
  r = await kakaoByTitle("Who? 장 앙리 파브르", "김누리");
  ok("원 제목이 Who? 면 Who? 허용", r && r.title === "Who? 장 앙리 파브르", JSON.stringify(r));

  // 7) 엉뚱한 책(제목이 다른 책)은 붙이지 않는다
  KAKAO_FAKE = { "장 앙리 파브르": [ book("장 앙리 파브르가 들려주는 곤충 이야기", "장 앙리 파브르", "과학교육") ] };
  r = await kakaoByTitle("장 앙리 파브르", "");
  ok("느슨한 부분 일치 제거", r === null, JSON.stringify(r));

  // 8) 교과서 위인전(다른 시리즈)은 새싹 위인전 자리에 못 온다
  KAKAO_FAKE = {
    "장 앙리 파브르 (새싹 위인전)": [
      book("(교과서 위인전 12) 장 앙리 파브르", "김누리", "교과서출판")
    ],
    "장 앙리 파브르": [],
    "새싹 위인전 장 앙리 파브르": []
  };
  r = await kakaoByTitle("장 앙리 파브르 (새싹 위인전)", "");
  ok("같은 제목·다른 시리즈 배제", r === null, JSON.stringify(r));

  // 9) 구글북스 ISBN — http→https, edge=curl 제거
  FETCH_FAKE = {
    "isbn:9788901234567": { items: [{
      volumeInfo: {
        title: "장 앙리 파브르", authors: ["이수현"], publisher: "비룡소",
        industryIdentifiers: [{ type: "ISBN_10", identifier: "890123456X" }, { type: "ISBN_13", identifier: "9788901234567" }],
        pageCount: 32, language: "ko", categories: ["인물"],
        imageLinks: { thumbnail: "http://books.google.com/books/content?id=abc&printsec=frontcover&img=1&zoom=1&edge=curl&source=gbs_api" }
      }
    }] }
  };
  const gb = await googleBooksByIsbn("978-89-01-23456-7");
  ok("구글북스 ISBN 파싱", gb && gb.isbn === "9788901234567" && gb.total === 32 && gb.lang === "ko", JSON.stringify(gb));
  ok("구글북스 표지 https·edge=curl 제거", gb && gb.cover === "https://books.google.com/books/content?id=abc&printsec=frontcover&img=1&zoom=1&source=gbs_api", gb && gb.cover);

  // 10) 구글북스 제목 — 카카오와 같은 규칙(Who? 배제)
  FETCH_FAKE = {
    "q=장": { items: [
      { volumeInfo: { title: "Who? 장 앙리 파브르", authors: ["김누리"], publisher: "다산어린이", imageLinks: { thumbnail: "https://img/who.jpg" } } },
      { volumeInfo: { title: "장 앙리 파브르 (새싹 인물전 56)", authors: ["이수현"], publisher: "비룡소", pageCount: 32, imageLinks: { thumbnail: "https://img/saesak.jpg" } } }
    ] }
  };
  const gt = await googleBooksByTitle("장 앙리 파브르 (새싹 인물전)", "");
  ok("구글북스 제목 · 새싹 인물전 선택", gt && gt.title === "장 앙리 파브르 (새싹 인물전 56)", JSON.stringify(gt));

  // 11) 흔한 단행본 회귀 — 정확한 제목·권차 구분
  KAKAO_FAKE = { "마법의 시간여행 1": [ book("마법의 시간여행 2", "메리 폽 어즈번", "비룡소"), book("마법의 시간여행 1", "메리 폽 어즈번", "비룡소") ] };
  r = await kakaoByTitle("마법의 시간여행 1", "메리 폽 어즈번");
  ok("권차 구분", r && r.title === "마법의 시간여행 1", JSON.stringify(r));

  KAKAO_FAKE = { "구름빵": [ book("구름빵", "백희나", "한솔수북") ] };
  r = await kakaoByTitle("구름빵", "백희나");
  ok("짧은 제목 그대로 매칭", r && r.title === "구름빵", JSON.stringify(r));

  KAKAO_FAKE = { "Charlotte's Web": [ book("Charlotte's Web", "E.B. White", "HarperCollins") ] };
  r = await kakaoByTitle("Charlotte's Web", "E.B. White");
  ok("영어 제목 매칭", r && r.title === "Charlotte's Web", JSON.stringify(r));

  KAKAO_FAKE = { "(정원사가 들려주는) 꽃 이야기 : 꽃의 비밀을 찾아 떠나는 사계절 여행": [ book("(정원사가 들려주는) 꽃 이야기 : 꽃의 비밀을 찾아 떠나는 사계절 여행", "박원순", "지학사아르볼") ] };
  r = await kakaoByTitle("(정원사가 들려주는) 꽃 이야기 : 꽃의 비밀을 찾아 떠나는 사계절 여행", "박원순");
  ok("앞괄호 수식어·부제 처리", r && r.title.indexOf("꽃 이야기") >= 0, JSON.stringify(r));

  // 12) 상세: 다른 책 제목이 앞에 붙은 후보는 붙이지 않는다
  KAKAO_FAKE = { "파브르": [ book("Who? 파브르", "김누리", "다산어린이") ] };
  r = await kakaoByTitle("파브르", "");
  ok("짧은 제목에 Who? 붙지 않음", r === null, JSON.stringify(r));

  console.log(out.join("\n"));
  const fails = out.filter(x => x.startsWith("FAIL")).length;
  console.log("\n" + (out.length - fails) + "/" + out.length + " 통과");
})().catch(e => console.log("테스트 실행 오류: " + (e && e.stack || e)));
"""

ctx = quickjs.Context()
ctx.eval(JS)
for _ in range(200):
    try:
        ctx.execute_pending_job()
    except quickjs.JSException as e:
        print("pending job error:", e)
        break
    except Exception:
        break

logs = ctx.eval("__logs.join('\\n')")
print(logs)
fails = logs.count("FAIL")
sys.exit(1 if fails else 0)
