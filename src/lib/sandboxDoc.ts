// 코드 실습 iframe 문서(srcdoc) 생성. iframe은 sandbox="allow-scripts"(allow-same-origin 없음)로 열어
// 부모 페이지·쿠키·저장소에 접근할 수 없게 하고, CSP로 fetch·XHR·WebSocket·외부 스크립트·이미지 요청을 막는다.
// 한계(검토 M-1): CSP는 실습 영역 자체의 페이지 이동과 WebRTC 연결을 막지 못한다.
//  - WebRTC: 프렐류드에서 생성자를 지운다(완화일 뿐, 하위 iframe 등으로 우회 가능)
//  - 페이지 이동: 프렐류드가 문서를 떠날 때(pagehide) 부모에게 알리고, 부모가 미리보기를 초기화한다(이동 요청 자체는 이미 나감)
import { addLoopGuards, GUARD_FN, guardInlineScripts } from './loopGuard';

export const SANDBOX_CSP = [
  "default-src 'none'",
  "script-src 'unsafe-inline'",
  "style-src 'unsafe-inline'",
  'img-src data: blob:',
  'font-src data:',
  'media-src data: blob:',
  "form-action 'none'",
  "base-uri 'none'",
].join('; ');

/** 실습 영역에서 지우는 WebRTC 생성자(완화) */
export const WEBRTC_NAMES = ['RTCPeerConnection', 'webkitRTCPeerConnection', 'RTCDataChannel', 'RTCSessionDescription', 'RTCIceCandidate', 'RTCRtpTransceiver'];

export const LOOP_LIMIT_MS = 1000;
export const LOOP_MESSAGE = `반복문이 ${LOOP_LIMIT_MS / 1000}초 넘게 멈추지 않아 중단했습니다(무한 루프 보호).`;

export interface SandboxInput {
  html: string;
  css: string;
  js: string;
  runId: string;
}

export interface SandboxBuild {
  srcdoc: string;
  guarded: number;
  unguarded: number;
}

const escScript = (s: string) => s.replace(/<\/(script)/gi, '<\\/$1');
const escStyle = (s: string) => s.replace(/<\/(style)/gi, '<\\/$1');

function prelude(runId: string): string {
  return `(function(){
var RUN=${JSON.stringify(runId)};
function send(type,level,text){try{parent.postMessage({cxg:RUN,type:type,level:level,text:String(text).slice(0,4000)},'*');}catch(e){}}
${JSON.stringify(WEBRTC_NAMES)}.forEach(function(k){try{Object.defineProperty(window,k,{value:undefined,writable:false,configurable:false});}catch(e){}});
window.addEventListener('pagehide',function(){send('leave','warn','');});
function fmt(v){
  if(typeof v==='string')return v;
  if(v===undefined)return 'undefined';
  if(typeof v==='function')return '[함수 '+(v.name||'익명')+']';
  if(v instanceof Error)return v.name+': '+v.message;
  if(typeof v==='object'&&v!==null&&typeof v.nodeType==='number')return '[DOM '+(v.nodeName||'node')+']';
  try{var j=JSON.stringify(v);return j===undefined?String(v):j;}catch(e){return '[출력할 수 없는 객체]';}
}
['log','info','warn','error','debug'].forEach(function(l){
  var orig=console[l];
  console[l]=function(){var a=[];for(var i=0;i<arguments.length;i++)a.push(fmt(arguments[i]));send('console',l,a.join(' '));try{orig.apply(console,arguments);}catch(e){}};
});
var t0=0,tripped=false,LIMIT=${LOOP_LIMIT_MS},MSG=${JSON.stringify(LOOP_MESSAGE)},RUNNING_JS=false,HIDDEN=false;
// 품질 검토 M-2: WebKit(Safari 계열)은 이 격리 영역의 오류 이벤트에서 내용을 숨긴다('Script error.', e.error 없음).
// 미리 일부러 오류를 한 번 내 보아 숨기는 브라우저인지 확인하고, 그때만 사용자 코드를 try로 감싸 원래 오류를 직접 보낸다.
// (감싸면 최상위 let·const·class가 블록 범위가 되므로, 숨기지 않는 브라우저는 코드를 그대로 실행한다)
(function(){var h=function(e){HIDDEN=!e.error;if(e.preventDefault)e.preventDefault();};window.addEventListener('error',h);
try{var s=document.createElement('script');s.textContent='throw new Error("cxg-probe")';(document.head||document.documentElement).appendChild(s);if(s.parentNode)s.parentNode.removeChild(s);}catch(x){}
window.removeEventListener('error',h);})();
window.addEventListener('error',function(e){
  var m=e.message||'스크립트 오류';
  if(m.indexOf(MSG)>=0)return;
  var hidden=!e.error&&/^Script error\\.?$/.test(m);
  if(hidden&&tripped)return;
  if(hidden)m+=' — 이 브라우저(Safari 계열)가 실습 영역의 오류 내용을 숨겼습니다. 다른 브라우저에서 자세히 볼 수 있습니다.';
  else if(e.lineno)m+=RUNNING_JS?' (JavaScript 칸 '+e.lineno+'번째 줄)':' (줄 '+e.lineno+')';
  send('error','error',m);
});
window.addEventListener('unhandledrejection',function(e){send('error','error','처리되지 않은 Promise 거부: '+fmt(e.reason));});
window.__cxgReport=function(err){if(err&&err.message===MSG)return;send('error','error',err&&err.name?err.name+': '+err.message:String(err));};
window.__cxgRun=function(id){
  var src=document.getElementById(id);if(!src)return;
  var code=src.textContent,s=document.createElement('script');
  s.textContent=HIDDEN?'try{'+code+'\\n}catch(__cxgE){__cxgReport(__cxgE)}':code;
  RUNNING_JS=true;try{document.body.appendChild(s);}finally{RUNNING_JS=false;}
};
window.${GUARD_FN}=function(){
  if(tripped)throw new RangeError(MSG);
  var now=Date.now();
  if(!t0){t0=now;Promise.resolve().then(function(){t0=0;tripped=false;});}
  // 엔진과 상관없이 보호 안내가 보이도록 던지기 전에 직접 알린다(품질 검토 M-2)
  else if(now-t0>LIMIT){tripped=true;send('error','error',MSG);throw new RangeError(MSG);}
};
window.addEventListener('load',function(){setTimeout(function(){send('done','info','');},0);});
})();`;
}

export function buildSrcdoc({ html, css, js, runId }: SandboxInput): SandboxBuild {
  const h = guardInlineScripts(html);
  const j = addLoopGuards(js);
  const srcdoc = `<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="${SANDBOX_CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>${prelude(runId)}</script>
<style>body{font-family:system-ui,'Malgun Gothic',sans-serif;margin:16px;}${escStyle(css)}</style>
</head><body>
${h.code}
<script type="text/x-cxg-user-js" id="cxg-user-js">${escScript(j.code)}</script>
<script>__cxgRun('cxg-user-js')</script>
</body></html>`;
  return { srcdoc, guarded: h.guarded + j.guarded, unguarded: h.unguarded + j.unguarded };
}
