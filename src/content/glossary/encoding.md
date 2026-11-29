---
id: encoding
term: '인코딩'
aliases: ['encoding', '문자 인코딩', 'UTF-8', 'cp949', 'BOM']
plain: '글자를 컴퓨터가 저장하는 숫자로 바꾸는 규칙입니다. 저장할 때와 읽을 때 규칙이 다르면 한글이 깨집니다. 요즘은 UTF-8을 많이 쓰고, 이 사이트의 실습에서는 한국어 Windows 콘솔이 cp949로 글을 주고받는 경우를 겪었습니다.'
example: 'UTF-8로 저장한 한글 파일을 cp949로 읽으면 글자가 깨져 보인다.'
category: 'common'
related_guides: ['AU-001', 'DA-001']
sources: ['https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-5.1']
updated_at: 2026-11-29
---
파일 맨 앞의 BOM은 UTF-8·UTF-16 같은 유니코드 형식으로 저장했다는 표시입니다(Microsoft about_Character_Encoding은 BOM을 어떤 유니코드 인코딩인지 알리는 표시라고 적습니다).

cp949는 위 문서에 나오지 않습니다. 이 사이트의 실습 기록에서 UTF-8 모드 없이 출력을 받으면 콘솔 인코딩이 cp949로 나온 것을 적은 것입니다.
