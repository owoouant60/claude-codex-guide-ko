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
window.addEventListener('error',function(e){send('error','error',(e.message||'스크립트 오류')+(e.lineno?' (줄 '+e.lineno+')':''));});
window.addEventListener('unhandledrejection',function(e){send('error','error','처리되지 않은 Promise 거부: '+fmt(e.reason));});
var t0=0,tripped=false,LIMIT=${LOOP_LIMIT_MS},MSG=${JSON.stringify(LOOP_MESSAGE)};
window.${GUARD_FN}=function(){
  if(tripped)throw new RangeError(MSG);
  var now=Date.now();
  if(!t0){t0=now;Promise.resolve().then(function(){t0=0;tripped=false;});}
  else if(now-t0>LIMIT){tripped=true;throw new RangeError(MSG);}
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
<script>${escScript(j.code)}</script>
</body></html>`;
  return { srcdoc, guarded: h.guarded + j.guarded, unguarded: h.unguarded + j.unguarded };
}
