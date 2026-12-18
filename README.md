# 링크공방 | 무자본 AI DB 부업 MVP

광고비 없이 채널별 CPA 홍보를 연습하는 한국어 Streamlit 앱입니다. CPA는 제휴사에서 정한 행동이 승인되면 수수료를 받는 방식입니다. 광고비 0원이 수익이나 모든 운영 비용의 면제를 보장하지 않습니다.

## Windows에서 실행

Python 3.12가 설치된 프로젝트 폴더에서 CMD 또는 PowerShell을 엽니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

브라우저에서 http://localhost:8501 을 열고 아래 순서로 사용합니다. 종료는 Ctrl+C입니다. 테스트는 별도 터미널에서 `.\.venv\Scripts\python.exe -X utf8 test_app.py`를 실행합니다.

1. 시세판에서 디비센스 또는 텐핑의 공식 목록을 확인하고 업종을 고릅니다. 단가는 캠페인별로 다릅니다.
2. 제휴사에서 발급한 공개용 HTTPS 홍보 주소 한 줄을 입력합니다. 연습용은 `https://example.org/offer?ref=demo`입니다. 공유 링크 복사 후 새 창에서 설문과 이동 주소를 확인합니다. 로컬 링크는 다른 사람에게 보내지 마세요.
3. 홍보 탭에서 채널을 고르고 글을 생성합니다. 코드 상자 우측 상단에서 복사합니다. 실제 발행은 수동이며 예약 로그와 요금제는 시뮬레이션입니다.
4. 수익 탭에서 실제 단가와 승인율을 입력합니다. 회수 배수는 세전 예상 지급액을 29,000원으로 나눈 값입니다.

## GitHub 백업과 배포

프로젝트 전용 폴더에서만 실행하세요. 아래 스크립트는 winget으로 누락된 Git과 GitHub CLI를 설치하고 GitHub 로그인 및 Git 인증을 설정합니다. 최초 실행 시 **소스와 커밋 기록이 공개**되는 ai-db-studio-숫자 저장소를 만듭니다. 이후 실행하면 기존 origin의 main에 푸시합니다. GitHub 로그인 계정과 원격 주소를 먼저 확인하세요. 설치 후 명령을 못 찾으면 터미널을 다시 열고 재실행하세요.

```cmd
.\backup.cmd
```

1. [Streamlit Community Cloud](https://share.streamlit.io/)에서 같은 GitHub 계정을 연결하고 Create app → Yup, I have an app을 선택합니다.
2. 새 저장소와 main, app.py를 선택합니다. Advanced settings에서 Python 3.12와 필요한 Secrets를 지정합니다.
3. Deploy 후 주소창의 https://…streamlit.app 주소를 복사하고 시크릿 창에서 확인합니다. 공유 링크는 배포된 화면에서 다시 생성합니다.

[배포 도움말](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [GitHub CLI](https://cli.github.com/manual/gh_repo_create)

## 선택 설정

설정이 없으면 데모로 동작합니다. Cloud의 Secrets 또는 로컬 .streamlit/secrets.toml에 필요한 줄만 넣으세요. 아래 주석을 해제하고 값은 본인 것으로 바꾸세요. .env는 자동 로드하지 않습니다.

```toml
# CPA_HOSTS = "실제홍보도메인1,실제홍보도메인2"
# PUBLIC_URL = "https://실제앱주소.streamlit.app"
# GEMINI_API_KEY = "운영자 전용 키"
# DBSENSE_PUBLISH_APPROVED = false
# DBSENSE_CSV_URL = "https://example.org/db.csv"
# TENPING_CSV_URL = "https://example.org/ten.csv"
```

- **외부 홍보 전 CPA_HOSTS 설정을 권장합니다.** https:// 다음부터 첫 / 전까지의 실제 영문 호스트명만 입력하세요. www나 하위 도메인도 각각 등록합니다. 비워 두면 누구나 임의의 외부 HTTPS 주소로 연결하는 페이지를 만들 수 있습니다. 허용 도메인에서도 최종 리디렉션과 캠페인 적합성을 직접 검증하세요.
- PUBLIC_URL은 자동 인식한 기본 주소가 잘못된 경우에만 사용합니다. 공유 주소는 단축 또는 암호화되지 않습니다. 원래 주소가 브라우저 기록과 접속 로그에 남을 수 있습니다. 개인정보나 비공개 토큰을 넣지 마세요. UTM 세 항목은 교체되며 기존 제휴 매개변수는 유지합니다. 추가 매개변수를 금지하거나 서명된 링크를 쓰는 제휴사는 먼저 호환성을 확인하세요. 자체 방문·승인 집계 기능은 없습니다.
- Gemini 키가 있으면 생성 버튼을 눌렀을 때만 업종과 채널 기반 문안 요청을 보냅니다. 제휴 링크는 보내지 않습니다. 모델은 gemini-3.1-flash-lite이며 응답은 최대 400토큰입니다. 업종과 채널별로 24시간 캐시하며 실패 시 예시 문안도 캐시합니다. 공개 사용자는 모두 운영자 할당량을 사용합니다. 캐시는 비용 상한이 아니므로 공급자 쿼터를 설정하거나 키 없이 사용하세요.

## 캠페인 단가

디비센스는 [공식 목록](https://dbsense.kr/m/sub/camp/camp_cpa.html)을 브라우저에서 직접 표시합니다. 5분마다 다시 열기를 끌 수 있습니다.

### 내 텐핑 계정 단가

**확장 없이 사용하는 Windows 자동 동기화**

[Windows x64용 ZIP](https://github.com/yjs121256/ai-db-studio/raw/main/LinkStudio-Windows.zip)을 풀고 LinkStudio.exe를 실행합니다. .NET Framework 4.8과 Edge WebView2 런타임이 필요합니다. 직접 빌드는 .NET SDK 환경에서 PowerShell로 `./build-windows.ps1`을 실행합니다. 배포본은 별도 코드 서명이 없습니다.

- 왼쪽 텐핑 공식 홈에서 직접 로그인하고 참여 목록을 유지합니다. 별도의 WebView2 사용자 프로필에 로그인 세션이 유지되며 브라우저 쿠키를 추출하거나 다른 기기로 전송하지 않습니다. 공용 PC에서는 종료 전 로그아웃하세요.
- 앱이 켜져 있고 단가가 있는 홈 화면일 때 5분마다 원본을 새로고침합니다. 로드된 목록에서 상품명 또는 제목, 오늘 단가, 잔여량을 읽고 오른쪽 링크공방의 개인 시세판에 표시합니다. 로그인 화면과 상세 페이지는 갱신하지 않습니다. 사이트에서 전체 목록을 스크롤로 불러오는 경우 새로고침 후 첫 화면 기준으로 바뀔 수 있습니다.
- 목록은 이 PC에서 처리합니다. 단가 적용을 누르면 선택한 업종 코드, 단가와 조회 시각이 수익 계산용으로 Streamlit에 전달됩니다. 다른 사람에게 계정 단가를 공개하지 않습니다. 일반 브라우저로 접속한 사람에게는 목록이 공유되지 않습니다.
- 창을 닫거나 동기화를 중지하면 자동 조회가 멈춥니다. 창을 다시 열면 연결이 재개됩니다. Windows 앱은 텐핑의 공식 제휴 API가 아니며 원본 사이트의 화면 변경, 서비스 약관 및 계정 상태에 따라 사용이 제한될 수 있습니다.

**일반 브라우저에서 직접 가져오기**

1. [텐핑 홈](https://tenping.kr/)에서 로그인하고 참여 탭을 여세요. 금액이 나오는 카드들을 상품명부터 잔여량까지 선택해 복사하세요. 계정 정보는 복사하지 마세요.
2. 링크공방의 DB 시세판에서 텐핑을 선택하고 목록을 붙여넣으세요. ‘오늘 단가’ 바로 뒤의 원화만 읽습니다. 잔여가 0건이면 적용 버튼이 꺼집니다.
3. 상품명을 검색하고 적용할 업종을 정한 뒤 단가 적용을 누르세요. 선택한 업종, 금액과 시각이 Streamlit 세션의 계산기로 전달됩니다. 실제 캠페인 조건과 홍보 허용 매체는 텐핑에서 확인하세요.

선택 사항으로 앱 안에서 Chrome 확장 ZIP을 내려받아 압축 해제하고 chrome://extensions에서 개발자 모드로 해당 폴더를 로드할 수 있습니다. 설치 후 양쪽 탭을 다시 열고 ‘열린 탭 연결’을 누르세요. 같은 창의 텐핑 홈 탭 한 개만 열어 두세요. 확장은 텐핑 탭의 상품명(없으면 제목), 오늘 단가, 잔여량과 페이지 로드 시각을 링크공방 탭으로 전달합니다. 표시된 목록을 1분 간격으로 읽으며 원본 사이트를 자동 새로고침하지 않습니다. 확장 사용은 개인 조회 용도에 한하며 원본 갱신은 텐핑 탭에서 진행하세요.

목록은 브라우저 탭의 sessionStorage에 유지합니다. 10분 이상 지난 목록은 화면을 열 때 또는 화면이 열린 동안 만료 처리합니다. 붙여넣기 기준 시각은 원본 변경 시각과 다를 수 있습니다. 이미 계산기로 가져온 값은 자동 갱신되지 않으므로 최신 값을 다시 적용하세요. 목록 지우기는 브라우저 목록만 비웁니다. 다른 사용자에게 단가를 공유하거나 로그인 쿠키를 서버로 전송하지 않습니다.

[디비센스 약관](https://dbsense.kr/pc/join/policy01.html) 및 [텐핑 약관](https://tenping.kr/Common/Terms)에 따라 자동 조회와 공개 재제공 권한을 확보한 경우에만 아래 설정을 사용하세요.

- DBSENSE_PUBLISH_APPROVED를 true로 지정하면 디비센스 공개 CPA 목록에서 기본 단가와 잔여량을 읽습니다. 격려금이나 평균 비율을 단가로 합산하지 않습니다. 공개 목록 첫 화면 기준이며 미분류 캠페인도 표에 표시합니다.
- DBSENSE_CSV_URL 또는 TENPING_CSV_URL은 운영자가 허가받은 HTTPS CSV 피드용입니다. 플랫폼의 공식 API 주소가 아닙니다. 디비센스는 CSV가 우선합니다. 이전 PRICE_CSV_URL의 업종별 예시 형식은 폐기했습니다.
- UTF-8 헤더는 `campaign_id,name,id,price,updated_at,change,remaining`입니다. 캠페인 고유 ID, 이름, 업종 코드(home/dental/car/water/law 또는 공란), 양의 정수 원화 단가, 시간대가 있는 ISO 8601 갱신 일시, 전일 대비 원화 증감과 잔여량 순입니다. 마지막 두 값은 비워도 됩니다. 미래 시점이나 10분이 지난 값은 제외합니다.
- 표에서 업종과 캠페인을 선택하면 단가가 수익 계산기에 반영됩니다. 서버 조회 캐시는 60초이며 조회 오류 시 공식 화면으로 돌아갑니다. 실제 승인 조건은 제휴사 기준입니다.

## 공개 운영 전 확인

방문자 이름과 전화번호를 입력받거나 DB에 저장하지 않습니다. 설문 선택은 Streamlit 세션에서 처리됩니다. 번호 검사와 동의 실습은 제작자 화면의 가상 선택지만 브라우저에서 처리하며 실제 동의 증빙이나 유효번호 인증이 아닙니다. 실제 개인정보 입력과 동의는 외부 사이트에서 진행합니다. 호스팅 로그, 제휴사의 처리 방식과 필수 고지 사항도 별도로 확인하세요.

[개인정보 보호법 제17조](https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=00&joNo=0017&lsiSeq=283839&urlMode=lsScJoRltInfoR)를 참고하세요. 광고 표시를 유지하고 채널별 상업 게시 제한, 의료·법률 광고 규정, 캠페인별 사전 심의와 허용 소재를 확인하세요. 문구 필터만으로 법적 준수나 승인이 보장되지는 않습니다. 회원 인증, 결제, 실제 예약 발행은 포함되지 않습니다.

### PC를 끈 상태에서 사용하는 개인 시세판

cloud/rates.js는 별도로 허가받은 HTTPS CSV 공급원이 필요합니다. 텐핑 홈 주소나 홍보 URL로는 동작하지 않습니다. Windows 앱의 로그인 상태를 가져오지 않습니다. 공급원은 위 CSV 형식과 최신 시각을 제공해야 합니다. 고객 정보가 없는 캠페인 메타데이터만 연결하세요.

1. cloud에서 npm ci 및 npm test를 실행하고 Cloudflare Wrangler로 로그인합니다. wrangler.jsonc의 RATES 바인딩에 Workers KV를 연결하고 배포합니다.
2. Worker Secrets에 FEED_URL, 필요시 FEED_TOKEN(Bearer), READ_TOKEN(무작위 32바이트의 소문자 16진수 64자리)을 등록합니다. 인증값은 저장소에 넣지 마세요.
3. Streamlit Secrets에 TENPING_PRIVATE_ENDPOINT를 https://작업이름.계정이름.workers.dev/rates 형식으로 지정합니다. 텐핑 탭에서 개인 조회 키로 READ_TOKEN을 입력합니다. 이 키는 Streamlit 서버를 통해 해당 Worker에 전달됩니다. 공개용 TENPING_CSV_URL과 구분하세요.
4. 5분 간격으로 예약되며 성공 시 최신 목록만 KV에 600초 보관합니다. 실패해도 이전 원본 시각을 갱신하지 않습니다. KV 전파와 화면 갱신 지연이 있을 수 있습니다. 예약 로그와 X-Synced-At, 원본 갱신 시각을 각각 대조하세요. 테스트용 가상 시계 결과만으로 실제 배포를 판정할 수 없습니다.
