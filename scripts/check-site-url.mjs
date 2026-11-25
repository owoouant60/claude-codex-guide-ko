// 배포 빌드 첫 단계: SITE_URL이 https 실제 배포 주소인지 확인한다(검토 M-4). 아니면 exit 1로 빌드를 시작하지 않는다.
// 사용(PowerShell): $env:SITE_URL = 'https://<배포 도메인>'; npm run build:deploy
import { checkSiteUrl } from './lib/site-url.mjs';

const r = checkSiteUrl(process.env.SITE_URL);
if (!r.ok) {
  console.error(`배포 빌드 중단: ${r.reason}`);
  process.exit(1);
}
console.log(`배포 주소: ${r.origin}`);
