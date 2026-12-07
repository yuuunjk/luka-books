"""실제 Google Books(GData 피드) 응답으로 googleBooksByTitle을 확인하는 통합 테스트.

앱 안의 실제 함수(googleBooksByTitle · pickEdition · parseG)를 그대로 뽑아
실제 네트워크 응답을 물려 돌린다. v1 volumes API는 이 환경에서 할당량(429)이
비어 있어, 앱의 GData 피드 대체 경로까지 함께 검증된다.
실행: python3 scripts/test_google_live.py
"""
import json
import re
import subprocess
import urllib.parse

import quickjs

SRC = open("index.html", encoding="utf-8").read()


def func(name):
    m = re.search(r"\n(?:async )?function " + re.escape(name) + r"\(", SRC)
    i = SRC.index("{", m.end() - 1)
    depth, k = 0, i
    in_s = None
    while k < len(SRC):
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


FEEDS = {}


def feed(query):
    if query in FEEDS:
        return FEEDS[query]
    url = ("https://books.google.com/books/feeds/volumes?q="
           + urllib.parse.quote(query) + "&alt=json&max-results=10")
    out = subprocess.run(["curl", "-s", "-m", "25", url], capture_output=True)
    try:
        FEEDS[query] = json.loads(out.stdout.decode("utf-8"))
    except Exception:
        print("   (검색어 응답 없음:", query, ")")
        FEEDS[query] = {"feed": {}}
    return FEEDS[query]


PRELUDE = """
globalThis.__logs = [];
const console = { log: (...a) => __logs.push(a.map(String).join(" ")), warn: () => {} };
const asArr = x => Array.isArray(x) ? x : (x ? [x] : []);
const gTxt = x => x && typeof x === "object" ? (x.$t || "") : "";
const gEntries = feed => asArr(feed && (feed.entry || feed.entries));
const httpsUrl = u => String(u || "").trim().replace(/^http:/, "https:");
const flatQ = s => String(s == null ? "" : s).toLowerCase().replace(/[^0-9a-z가-힣ㄱ-ㅎㅏ-ㅣ]/g, "");
const normIsbn = v => String(v || "").replace(/[^0-9Xx]/g, "").toUpperCase();
const isKo = s => /[가-힣]/.test(String(s || ""));
const COVER_PLACEHOLDER = /no-image|no_image|noimg|no_img|blank\\.gif|spacer|default_cover/i;
function guessGenre() { return "story"; }
const GDATA = "https://books.google.com/books/feeds/volumes";
"""

parts = [
    func("isKoreanIsbn"), func("cleanAuthor"), func("cleanTitle"),
    func("searchTitleBase"), func("seriesHint"), func("titleKey"),
    func("gTotal"), func("gIsbn"), func("gCover"), func("parseG"),
    SRC[SRC.index("/* ---------- v3.4.1: 시리즈·판본이 다른 책의"):
        SRC.index("async function kakaoByIsbn(")],
    SRC[SRC.index("/* ---------- 2-1) Google Books API"):
        SRC.index("/* ---------- 3) Open Library")],
]

JS = PRELUDE + "\n".join(parts) + r"""
/* 실제 네트워크 대신 파이썬이 받아 둔 응답을 쓴다.
   v1(googleapis.com)은 이 환경에서 429라서, 앱은 GData 피드로 넘어가야 한다. */
globalThis.__feeds = {};
globalThis.__v1Tried = 0;
async function fetchJSON(url) {
  const u = decodeURIComponent(url);
  if (u.indexOf("googleapis.com") >= 0) { __v1Tried++; throw new Error("HTTP 429"); }
  const q = u.replace(/^https:\/\/books\.google\.com\/books\/feeds\/volumes\?q=/, "").replace(/&.*$/, "");
  if (!(q in __feeds)) return { feed: {} };
  return __feeds[q];
}
globalThis.__result = null;
globalThis.__run = function (title, author) {
  __v1Tried = 0;
  __result = null;
  googleBooksByTitle(title, author).then(best => {
    __result = JSON.stringify({ v1Tried: __v1Tried, picked: best ? { title: best.title, cover: !!best.cover } : null });
  }).catch(e => { __result = JSON.stringify({ error: String(e && e.stack || e) }); });
};
"""

ctx = quickjs.Context()
ctx.eval(JS)

CASES = [
    # (제목, 지은이, 기대: 고른 책 제목에 들어가야 하는 말 | None이면 고르지 않아야 함)
    ("장 앙리 파브르 (새싹 인물전 57)", "", "새싹 인물전"),
    ("장 앙리 파브르 새싹인물전", "", "새싹 인물전"),
    ("장 앙리 파브르", "", None),          # Who? 밖에 없으면 표지를 비운다
    ("장 앙리 파브르", "유타루", "새싹 인물전"),   # 지은이까지 붙으면 그 판본을 찾는다 (실제 책장 책)
    ("구름빵", "백희나", "구름빵"),
    ("마당을 나온 암탉", "황선미", "마당을 나온 암탉"),
]

fail = 0
for title, author, want in CASES:
    ctx.set("T", title)
    ctx.set("A", author)
    # 앱이 실제로 부를 검색어를 같은 함수로 뽑아 그 응답만 받아 둔다
    queries = json.loads(ctx.eval(
        "(function(){const t=T,i=kakaoSeriesInfo(t),q=[t,i.base];"
        "if(i.hint)q.push(i.hint+' '+i.base); if(A)q.push(i.base+' '+A); return JSON.stringify(q);})()"))
    qs = {}
    for q in queries:
        qs[q] = feed(q)
    ctx.eval("__feeds = JSON.parse(" + json.dumps(json.dumps(qs, ensure_ascii=False)) + ")")
    ctx.eval("__run(T, A)")
    for _ in range(300):
        try:
            ctx.execute_pending_job()
        except Exception:
            break
        if ctx.eval("__result !== null"):
            break
    res = json.loads(ctx.eval("__result"))
    ok = (res["picked"] is None) if want is None else (bool(res["picked"]) and want in res["picked"]["title"])
    fail += 0 if ok else 1
    print(("PASS " if ok else "FAIL ")
          + f'"{title}" → ' + (res["picked"]["title"] if res["picked"] else "표지 없음")
          + (" (표지 있음)" if res["picked"] and res["picked"]["cover"] else ""))

print("\n" + ("모두 통과" if not fail else f"실패 {fail}건"))
raise SystemExit(1 if fail else 0)
