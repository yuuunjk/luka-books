/* 루카의 서재 · 오프라인 캐시 (앱 껍데기만 저장, 책 조회 API는 항상 네트워크)
   r17 — 보고서 중복 탭 「읽은 책 전체」 제거(하위 탭 3개) · 지난 책 서고 「전체 보기」는 서고 안에서 펼치기 · 기간별 통계에 글밥 분포·다독 작가 TOP 5
   r16 — 책장 2:1 비율(책장 2/3 · 지난 책 서고 1/3) · 서고 좁은 폭 문구 정리 · 연간 「가장 많이 읽은 날」을 권수/쪽수 토글 기준으로 복원
   r15 — 연간 상단 권수/쪽수 토글이 NaN년 NaN월로 넘어가던 이동 버그 수정
   r14 — 「가장 많이 읽은 날」을 권수/쪽수 토글과 무관하게 항상 쪽수 기준으로
   r13 — 책장 탭 재배치(위: 책장+서고 / 아래: 주·월·입력대기함·담기) · 카카오 책 검색 */
const VERSION = "books-v3.1.0-r17";
const CORE = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./assets/PretendardVariable.woff2",
  "./icon-180.png?v=5",
  "./icon-192.png?v=5",
  "./icon-512.png?v=5",
  "./icon-maskable-192.png?v=5",
  "./icon-maskable-512.png?v=5"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(VERSION)
      .then(cache => Promise.all(CORE.map(url => cache.add(url).catch(() => {}))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;

  let url;
  try { url = new URL(req.url); } catch (e) { return; }
  if (url.origin !== self.location.origin) return; // 도서 API·표지 이미지는 그대로 네트워크로

  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then(res => {
          const copy = res.clone();
          caches.open(VERSION).then(c => c.put("./index.html", copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match("./index.html").then(r => r || caches.match("./")))
    );
    return;
  }

  event.respondWith(
    caches.match(req).then(hit => {
      if (hit) {
        fetch(req).then(res => {
          if (res && res.ok) caches.open(VERSION).then(c => c.put(req, res.clone())).catch(() => {});
        }).catch(() => {});
        return hit;
      }
      return fetch(req).then(res => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(VERSION).then(c => c.put(req, copy)).catch(() => {});
        }
        return res;
      });
    })
  );
});
