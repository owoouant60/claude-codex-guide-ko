// 코드 실습 샘플. 모두 이 사이트에서 직접 작성했다(외부 코드 복사 없음).
export interface Sample {
  id: string;
  name: string;
  html: string;
  css: string;
  js: string;
}

export const SAMPLES: Sample[] = [
  {
    id: 'counter',
    name: '기본: 버튼과 카운터',
    html: `<h1>안녕하세요!</h1>
<p>버튼을 누르면 숫자가 올라갑니다.</p>
<button id="btn" type="button">눌러 보기</button>
<p>누른 횟수: <strong id="count">0</strong></p>`,
    css: `h1 { color: #2453d6; }
button { font-size: 1rem; padding: 0.5rem 1rem; border-radius: 8px; }`,
    js: `const btn = document.getElementById('btn');
const count = document.getElementById('count');
let n = 0;
btn.addEventListener('click', () => {
  n += 1;
  count.textContent = String(n);
  console.log('버튼을 눌렀습니다:', n);
});
console.log('준비 완료');`,
  },
  {
    id: 'layout',
    name: 'CSS: 반응형 카드 배치',
    html: `<ul class="cards">
  <li>자동화</li><li>데이터</li><li>공학</li><li>문서</li>
</ul>`,
    css: `.cards { list-style: none; padding: 0; display: grid; gap: 12px;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); }
.cards li { padding: 24px; border: 1px solid #ccc; border-radius: 10px; text-align: center; }`,
    js: `console.log('창 너비를 바꾸면 카드 열 수가 달라집니다.');`,
  },
  {
    id: 'error',
    name: '오류 보기: 일부러 낸 오류',
    html: `<p>콘솔에 오류가 어떻게 보이는지 확인하세요.</p>`,
    css: ``,
    js: `console.log('첫 줄은 실행됩니다.');
const user = undefined;
console.log(user.name); // TypeError
console.log('이 줄은 실행되지 않습니다.');`,
  },
  {
    id: 'loop',
    name: '무한 루프 보호 확인',
    html: `<p>아래 코드는 끝나지 않는 반복문입니다. 약 1초 뒤 자동으로 중단됩니다.</p>`,
    css: ``,
    js: `console.log('무한 루프 시작');
let i = 0;
while (true) {
  i += 1;
}
console.log('여기는 실행되지 않습니다.');`,
  },
  {
    id: 'isolation',
    name: '격리 확인: 부모 페이지·저장소·fetch·WebRTC',
    html: `<p>실습 코드는 이 사이트의 페이지·저장소에 접근할 수 없고, fetch 같은 네트워크 요청은 막힙니다.</p>
<p>단, 실습 영역 자체의 페이지 이동과 WebRTC 연결은 CSP로 막지 못합니다(이동은 감지해 미리보기를 초기화).</p>`,
    css: ``,
    js: `try {
  console.log(parent.document.title);
} catch (e) {
  console.log('부모 페이지 접근 차단됨:', e.name);
}
try {
  localStorage.setItem('x', '1');
  console.log('저장소 접근됨(예상과 다름)');
} catch (e) {
  console.log('저장소 접근 차단됨:', e.name);
}
console.log(
  typeof RTCPeerConnection === 'undefined'
    ? 'WebRTC 생성자 없음(완화 조치 — 우회될 수 있음)'
    : 'WebRTC 생성자 있음(예상과 다름)',
);
fetch('https://example.com/')
  .then(() => console.log('네트워크 요청 성공(예상과 다름)'))
  .catch((e) => console.log('fetch 네트워크 요청 차단됨:', e.name));`,
  },
];
