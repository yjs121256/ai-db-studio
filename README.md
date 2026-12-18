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

1. 시세판에서 업종을 고릅니다. 기본 단가와 변동액은 가상이며 실제 제휴사 지급 조건을 확인해야 합니다.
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
# PRICE_CSV_URL = "https://example.org/prices.csv"
```

- **외부 홍보 전 CPA_HOSTS 설정을 권장합니다.** https:// 다음부터 첫 / 전까지의 실제 영문 호스트명만 입력하세요. www나 하위 도메인도 각각 등록합니다. 비워 두면 누구나 임의의 외부 HTTPS 주소로 연결하는 페이지를 만들 수 있습니다. 허용 도메인에서도 최종 리디렉션과 캠페인 적합성을 직접 검증하세요.
- PUBLIC_URL은 자동 인식한 기본 주소가 잘못된 경우에만 사용합니다. 공유 주소는 단축 또는 암호화되지 않습니다. 원래 주소가 브라우저 기록과 접속 로그에 남을 수 있습니다. 개인정보나 비공개 토큰을 넣지 마세요. UTM 세 항목은 교체되며 기존 제휴 매개변수는 유지합니다. 추가 매개변수를 금지하거나 서명된 링크를 쓰는 제휴사는 먼저 호환성을 확인하세요. 자체 방문·승인 집계 기능은 없습니다.
- Gemini 키가 있으면 생성 버튼을 눌렀을 때만 업종과 채널 기반 문안 요청을 보냅니다. 제휴 링크는 보내지 않습니다. 모델은 gemini-3.1-flash-lite이며 응답은 최대 400토큰입니다. 업종과 채널별로 24시간 캐시하며 실패 시 예시 문안도 캐시합니다. 공개 사용자는 모두 운영자 할당량을 사용합니다. 캐시는 비용 상한이 아니므로 공급자 쿼터를 설정하거나 키 없이 사용하세요.
- PRICE_CSV_URL은 운영자가 신뢰하는 UTF-8 CSV 원본 주소입니다. 앱 재실행 시 60초 캐시 후 조회하며 자동 수집이나 제휴사 API 연동은 없습니다. price는 원 단위 단가, change는 전일 대비 증감액입니다. 아래 값은 예시입니다.

```csv
id,price,change
home,35000,2000
dental,50000,-3000
car,42000,1000
water,18000,0
law,65000,-2000
```

## 공개 운영 전 확인

방문자 이름과 전화번호를 입력받거나 DB에 저장하지 않습니다. 설문 선택은 Streamlit 세션에서 처리됩니다. 번호 검사와 동의 실습은 제작자 화면의 가상 선택지만 브라우저에서 처리하며 실제 동의 증빙이나 유효번호 인증이 아닙니다. 실제 개인정보 입력과 동의는 외부 사이트에서 진행합니다. 호스팅 로그, 제휴사의 처리 방식과 필수 고지 사항도 별도로 확인하세요.

[개인정보 보호법 제17조](https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=00&joNo=0017&lsiSeq=283839&urlMode=lsScJoRltInfoR)를 참고하세요. 광고 표시를 유지하고 채널별 상업 게시 제한, 의료·법률 광고 규정, 캠페인별 사전 심의와 허용 소재를 확인하세요. 문구 필터만으로 법적 준수나 승인이 보장되지는 않습니다. 회원 인증, 결제, 실제 예약 발행은 포함되지 않습니다.
