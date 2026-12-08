/* 루카의 서재 · 오프라인 캐시 (앱 껍데기만 저장, 책 조회 API는 항상 네트워크)
   r2  — v3.2.0 동기화 실패 시 표지 찾기 안내·실행을 막음
   r3  — v3.2.0 연간 통계 안내 문구(달 카드·테두리) 정리
   r4  — v3.2.0 이번 주 카드의 책 목록을 「이번 주 읽은 책 n권 보기」 팝업으로
   r5  — v3.2.0 팝업 책 행의 쪽수·읽은 날짜 구분 간격
   r6  — v3.2.0 엑셀 등록 화면 글씨 크기 확대 (9.5~12.5px → 12~15px, 칸·버튼 여백 함께)
   r7  — v3.2.0 빌린 책 선반은 표지가 있으면 위·아래칸 모두 정면 표지로 (표지 없을 때만 책등)
   r8  — v3.2.0 월간 화면을 상단 경로 전환 바로 (「2026년 연간 › 12월」, 연간 알약을 누르면 연간 통계로)
   r9  — v3.2.0 엑셀 등록 화면 안내문 줄바꿈 정돈 · 지난 책 서고 「전체 · 🌱 언젠가 읽음」 필터 · 「날짜 모름」 표기를 「언젠가 읽음」으로
   r10 — v3.2.0 지난 책 서고 여러 권 선택·삭제 (한 줄 도구바 · 확인 팝업) · 「책을 누르면 날짜를 채울 수 있어요」 안내문 제거
   r11 — v3.2.0 엑셀에서 한 번에 읽는 책을 200권 → 1,000권까지
   r12 — v3.2.0 엑셀 연·월(`2026-11`)을 그대로 저장 · 지난 책 서고 🗓️ 월만 알아요 분류 · 책장 기본은 빌려온 책 · 「글밥 분포」
   r13 — v3.2.0 지난 책 서고 연·월만 아는 책은 「월만 알아요」 꼬리표 없이 `2026-11` 한 줄로
   r14 — v3.2.0 역사·인물 책이 「그림책」으로 담기던 장르 규칙 수정 · 담긴 책 장르 자동 다시 매기기
   r15 — v3.2.0 r14에 이어 인물 이름(파브르·장영실·허준 등) 키워드 보강
   r16 — v3.2.0 빌려온 책 선반을 12권(윗칸 5 + 아래칸 7)으로 · 표지 크기 유지 · 납작이 장식은 자리가 넉넉할 때만
   r17 — v3.2.0 지난 책 서고 「🔍 중복만 보기」 필터 (제목·읽은 날짜가 모두 같은 책만 · 같은 제목끼리 나란히)
   r18 — v3.4.0 빌린 책 ✏️ 이름·지은이·반납일 고치기 · 🗑️ 빌린 책에서 지우기 (확인 팝업)
   r19 — v3.4.0 📚 시리즈를 보고서 → ✨ 추천도서 탭으로 (읽던 시리즈 이어보기) · 시리즈 묶기 보완
            (쉼표는 제목 그대로 · `호랑이빵집6`처럼 붙은 권차 · 부제·앞괄호 수식어 · (개정판)·(양장) 같은 부가 표기는 이름에서 제외)
            · 다음 권이 나왔는데 안 읽은 시리즈는 진한 테두리(서초구립 도서관 목록을 3일 기억)
            · 설치 앱이 휴대폰 회전 잠금을 따르도록 manifest orientation 제거
   v3.3.0 — 📖 쪽수 분포(50·100·150·200·300쪽 이상) · 권당 평균·중앙값 쪽수 · 가장 긴 책 ·
            📏 월별 권당 분량 추이 · 🏅 독서 성장 발자취(앱 기록상 처음 넘긴 100·150·200·300쪽) */
   r20 — v3.4.1 표지 오매칭 수정 — `장앙리파브르 새싹위인전`을 `Who? 장 앙리 파브르` 표지로 붙이던 것을
            시리즈·판본 보호 규칙으로 고침(괄호 밖 시리즈 낱말 감지 · Who?/Why?/만화 후보 배제 · 같은 시리즈 가점)
            · 구글북스 Books API를 키 없이 보조 표지·서지 소스로 추가(ISBN·제목 조회·제목 검색)
   r21 — 🔄 아래로 당겨 새로고침해도 보던 탭·서브탭(추천도서 한글·영어·도서관·시리즈 · 보고서 기간/AR · 필터) 그대로 (index.html 캐시 갱신)
   r22 — 🔤 영어책 청구기호 아래 A~Z 서가 위치 눈금자(저자기호 첫 영문자 · 핀 · “M(절반) 바로 뒤 · 서가 뒤쪽 60%”)
            · 찜한 책 목록에서 잠원·반포 대출가능/대출중을 바로 표시(한 권씩 순차 조회)
   r23 — 🎨 책등이 보이는 책만 파스텔 둥근 책등으로 (살구·연분홍·연하늘·라벤더·연노랑·민트 · 볼록한 좌우 그라데이션 ·
            위아래 라벨 선 · 진한 세로 제목/저자) — 원목 선반·표지 있는 책·클릭/배지 기능은 그대로
   r24 — 🎨 책등 색을 장르에 묶지 않고 제목 해시 + 꽂힌 순서로 6색(연분홍·연노랑·민트·라벤더·살구·연하늘)
            골고루 — 같은 선반에 나란히 꽂힌 책등끼리 같은 색이 연달아 나오지 않게 배정
   r25 — 🪴 위 선반에 표지 책 5권이 꽉 차면 오른쪽 끝 화분이 선반 벽에 반쯤 잘리던 것을 고침 —
            책 크기는 그대로 두고, 남은 자리에 통째로 들어가지 않는 소품(화분·납작이)만 조용히 숨김
   r26 — 🪴 위 선반이 꽉 차도 화분을 숨기지 않고 아래 선반 납작이 책더미 옆으로 내려 놓음 —
            아래 선반에도 자리가 없을 때만 숨김 (최근 읽은 책·빌려온 책·창 크기 변경 모두)
   r27 — 📕 표지 책 오른쪽의 페이지 줄무늬(스프링처럼 보이던 효과) 제거 · 책등 제목을 세로 정방향
            (upright)으로 — 1, 2, 4, 5 같은 숫자도 눕지 않고 바로 섬 · 책등에서 지은이 제거 ·
            🏛️ 도서관 청구기호·연결 아래 버튼 정리('잠원도서관 검색 열기' 제거, 반포→앱→빌린 책→다 읽었어요 순서)
   r28 — 🖼️ 찜한 책·빌린 책(책바구니)의 빈 표지도 🔄 표지 찾기·앱을 열 때 끝까지 찾아 채움 —
            지난 책 서고뿐 아니라 책바구니를 함께 세고 돌림 · 도서관 청구기호 모달을 열면 표지가 빈 책은 그 김에 찾아 화면 갱신
            · `해리포터(Harry Potter): 마법사의 돌`처럼 괄호 원제·콜론 부제가 섞인 제목은 괄호·콜론을 걷어 낸 검색어
            (`해리포터 마법사의 돌`)로도 찾되, 부제를 뺀 이름만 같은 다른 권 표지가 붙지 않게 막음 */
const VERSION = "books-v3.4.1-r28";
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
