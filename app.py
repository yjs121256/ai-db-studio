import base64
import os
import re
from datetime import datetime, timedelta, timezone
from html import escape
from io import BytesIO
from urllib.parse import parse_qsl, urlencode, urlsplit, unquote_plus
from urllib.request import urlopen

import pandas as pd
import streamlit as st

st.set_page_config(page_title="링크공방 | CPA 스튜디오", page_icon="🪴", layout="centered")
S = st.session_state
TABS = ["🔥 DB 시세판", "🚀 브릿지 생성", "✍️ 홍보·예약", "💰 수익·요금제"]
# 이름, 예시 단가, 전일 대비 원화, 난이도, 승인 팁, 비교 항목
DATA = {
    "home": ("인테리어 견적", 35000, 2000, "보통", "시공 가능 지역과 최소 공사 범위를 확인하세요.", "자재비와 철거비"),
    "dental": ("임플란트 상담", 50000, -3000, "어려움", "의료광고 심의 여부와 허용 소재를 먼저 확인하세요.", "상담 절차와 비용 항목"),
    "car": ("장기렌트", 42000, 1000, "보통", "개인·법인 대상과 계약 기간 조건을 구분하세요.", "선납금과 총 납부액"),
    "water": ("정수기 렌탈", 18000, 0, "쉬움", "기존 가입자와 중복 신청 제외 기간을 확인하세요.", "관리 주기와 약정 기간"),
    "law": ("개인회생 상담", 65000, -2000, "어려움", "승인 예측을 피하고 허용된 상담 안내만 사용하세요.", "상담 비용과 준비 서류"),
}
CHANNELS = {"blog": "네이버 블로그", "threads": "스레드·릴스", "daangn": "당근·커뮤니티"}
AD = "[광고] 이 링크로 상담이 접수되면 게시자가 수수료를 받을 수 있습니다."
KST = timezone(timedelta(hours=9))


def setting(name):
    try:
        return os.getenv(name) or st.secrets.get(name, "")
    except FileNotFoundError:
        return ""


def valid_url(url):
    if not url.startswith("https://") or len(url) > 1500 or re.search(r'[\s\\<>"\x00-\x1f]', url):
        raise ValueError
    parts = urlsplit(url)
    host = parts.netloc.lower()
    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host):
        raise ValueError
    if host.endswith((".local", ".localhost", ".internal")):
        raise ValueError
    allowed = {h.strip().lower() for h in setting("CPA_HOSTS").split(",") if h.strip()}
    if allowed and host not in allowed:
        raise ValueError
    if re.search(r"01[016789][- .]?\d{3,4}[- .]?\d{4}", unquote_plus(url)):
        raise ValueError
    if any(k.lower() in {"name", "phone", "tel", "email", "mobile", "이름", "전화번호"}
           for k, _ in parse_qsl(parts.query)):
        raise ValueError
    return host


def tags(cid, channel):
    return {"utm_source": channel, "utm_medium": "organic", "utm_campaign": cid}


def share(base, cid, channel, url):
    token = base64.urlsafe_b64encode(url.encode()).decode()
    return base + "?" + urlencode({"go": token, **tags(cid, channel)})


def destination(url, cid, channel):
    # Preserve original encoding, duplicate parameters and fragment.
    path, sep, fragment = url.partition("#")
    root, _, query = path.partition("?")
    utm = tags(cid, channel)
    keep = [p for p in query.split("&") if p and unquote_plus(p.split("=")[0]).lower() not in utm]
    return root + "?" + "&".join(keep + [urlencode(utm)]) + sep + fragment


def bridge(cid, url, channel, preview=False):
    host = valid_url(url)
    name, *_, topic = DATA[cid]
    with st.container(border=True):
        st.caption(AD)
        st.subheader(f"{name}, 무엇부터 알아볼까요?")
        st.write(f"먼저 {topic}을 확인해 보세요.")
        choice = st.radio("가장 궁금한 항목", ["비용 비교", "진행 순서", "신청 조건"],
                          index=None, key=f"poll_{cid}_{preview}")
        if choice:
            st.info({"비용 비교": "추가 비용이 포함된 총액을 문의하세요.",
                     "진행 순서": "상담부터 다음 단계까지 걸리는 시간을 물어보세요.",
                     "신청 조건": "대상 지역과 제외 조건을 먼저 확인하세요."}[choice])
        st.caption("응답은 신청처로 전송되지 않습니다. 실제 정보 입력과 동의는 이동 후 진행합니다.")
        st.text(f"외부 신청처  ↗  {host}")
        st.link_button("외부 사이트에서 상담 조건 확인하기", destination(url, cid, channel),
                       type="primary", width="stretch", disabled=choice is None)


if "go" in st.query_params:
    try:
        q = st.query_params
        cid, src = q["utm_campaign"], q["utm_source"]
        if cid not in DATA or src not in CHANNELS or len(q["go"]) > 8000:
            raise ValueError
        target = base64.b64decode(q["go"], altchars=b"-_", validate=True).decode()
        bridge(cid, target, src)
    except (ValueError, KeyError):
        st.error("공유 주소가 올바르지 않습니다. 게시자에게 새 링크를 요청하세요.")
    st.stop()


@st.cache_data(ttl=60, show_spinner=False)
def prices(feed):
    with urlopen(feed, timeout=4) as res:
        df = pd.read_csv(BytesIO(res.read(65536)), index_col="id")
    if len(df) != len(DATA) or set(df.index) != set(DATA):
        raise ValueError
    result = {k: (int(df.at[k, "price"]), int(df.at[k, "change"])) for k in DATA}
    if any(not 0 < p <= 10000000 or abs(d) > 10000000 for p, d in result.values()):
        raise ValueError
    return result, datetime.now(KST).strftime("%H:%M:%S")


def select_campaign(k):
    S.cid = k
    S.nav = TABS[1]


def clean(text):
    return re.sub(r"100\s*[%％]\s*(?:보장|확정|성공)?|무\s*조\s*건|절대|무조건적|전액\s*무료|"
                  r"(?:승인|수익|효과)\s*(?:보장|확정)|최저가|반드시|보장", "", text).strip()


@st.cache_data(ttl=86400, max_entries=15, show_spinner=False)
def generate(cid, ch, key):
    name, *_, topic = DATA[cid]
    demo = {
        "blog": f"{name} 전 확인할 두 가지\n\n{topic}을 따로 살펴보세요. 첫 안내에 무엇이 포함되는지, 별도 부담이 생기는 조건이 있는지 적어 두면 비교하기 쉽습니다.\n\n상담 전에는 대상 지역과 진행 절차도 확인해 보세요.",
        "threads": f"{name} 알아보는 중이라면?\n{topic}, 이 두 가지부터 메모해 두세요. 세부 조건은 아래에서 확인하세요.",
        "daangn": f"Q. {name} 전에 뭘 물어보면 좋을까요?\nA. {topic}부터 확인해 보세요. 지역마다 조건이 다를 수 있어 신청 가능 여부도 먼저 물어보시면 좋아요.",
    }[ch]
    if key:
        try:
            from google import genai
            from google.genai import types
            prompt = (f"{name}, 비교 항목은 {topic}. {CHANNELS[ch]}용 한국어 홍보 문안. "
                      f"다음 형식 참고: {demo}\n질문으로 시작. 220자 이내. 수치, 효능, 보장, 후기, "
                      "연락처, 링크, 해시태그, 마크다운 없이 본문만.")
            opts = types.HttpOptions(timeout=12000, retry_options=types.HttpRetryOptions(attempts=1))
            with genai.Client(api_key=key, http_options=opts) as client:
                response = client.models.generate_content(
                    model="gemini-3.1-flash-lite", contents=prompt,
                    config=types.GenerateContentConfig(max_output_tokens=400))
            body = clean(response.text or "")
            if body and not re.search(r"https?://|www\.|010[- ]?\d", body):
                return body, "Gemini Flash-Lite"
        except Exception:
            pass
        return clean(demo), "AI 응답을 사용할 수 없어 예시 문안을 표시합니다."
    return clean(demo), "데모 문안"


S.setdefault("cid", "home")
cid = S.cid
name = DATA[cid][0]
key = setting("GEMINI_API_KEY")
rates = {k: v[1:3] for k, v in DATA.items()}
status = "교육용 예시 단가 · 실제 지급액은 제휴사에서 확인하세요."
feed = setting("PRICE_CSV_URL")
if feed:
    try:
        rates, stamp = prices(feed)
        status = f"운영자 CSV 조회 {stamp} KST · 60초 캐시 · 새로고침 시 확인"
    except Exception:
        status = "피드 연결 실패 · 교육용 예시 단가로 표시 중"
price = rates[cid][0]
st.html("""<style>.block-container{padding-top:3.5rem;max-width:880px}
h1,h2,h3,p{word-break:keep-all}
.st-key-banner{background:linear-gradient(115deg,#102e36,#09574e);border-radius:20px;padding:22px 26px}
.st-key-banner *{color:white!important}
.st-key-banner h2{padding:0 0 8px}
[data-testid="stMetricValue"]{font-size:1.55rem}</style>""")
with st.container(key="banner"):
    st.caption("LINK STUDIO    /    링크공방     ·     " + ("AI 연결 설정됨" if key else "데모 모드"))
    st.header("첫 캠페인부터 공유까지")
    st.write(f"선택한 캠페인　 {name}　 ·　 승인 1건당 {price:,}원")
    st.caption(status)
board, builder, writer, calc = st.tabs(TABS, key="nav", on_change="rerun")
with board:
    st.subheader("실시간 DB 시세판" if feed and "조회" in status else "DB 시세판 · 샘플")
    st.caption("변동액은 전일 대비입니다. 난이도와 팁은 입문자용 참고 정보입니다.")
    for k, (label, _, _, level, tip, _) in DATA.items():
        p, diff = rates[k]
        with st.container(border=True):
            a, b = st.columns([3, 2], vertical_alignment="center")
            a.markdown(f"**{label}**　·　{level}")
            a.caption(tip)
            b.metric("승인 단가", f"{p:,}원", f"{diff:+,}원" if diff else "보합")
            st.button("이 캠페인으로 내 머신 만들기", key=k, width="stretch",
                      on_click=select_campaign, args=(k,), type="primary" if k == cid else "secondary")

base = (setting("PUBLIC_URL") or st.context.url or "http://localhost:8501").split("?")[0].rstrip("/") + "/"
with builder:
    st.subheader(f"{name} 브릿지 만들기")
    st.caption("공개용 HTTPS 홍보 링크만 입력하세요. 주소는 공유 링크에서 복원 가능합니다. 이름·전화번호·비밀키 입력 금지.")
    url = st.text_input("내 CPA 홍보 링크", placeholder="https://example.com/offer?ref=demo",
                        key="link_" + cid, max_chars=1500).strip()
    try:
        valid_url(url)
    except ValueError:
        if url:
            st.error("개인정보가 없는 허용된 HTTPS 홍보 주소를 확인하세요.")
        url = ""
    links = {ch: share(base, cid, ch, url) for ch in CHANNELS} if url else {}
    if links:
        st.markdown("#### 채널별 공유 주소")
        for ch, link in links.items():
            st.caption(CHANNELS[ch])
            st.code(link, language=None, wrap_lines=True)
        if "localhost" in base or "127.0.0.1" in base:
            st.warning("로컬 테스트 주소입니다. 배포 후 앱에서 다시 생성하세요.")
    st.markdown("#### 모바일 미리보기")
    if not url:
        st.caption("링크를 입력하면 실제 이동 버튼이 활성화됩니다.")
    with st.container(width=400):
        if url:
            bridge(cid, url, "blog", True)
        else:
            st.subheader(f"{name}, 무엇부터 알아볼까요?")
            st.radio("관심 항목", ["비용 비교", "진행 순서", "신청 조건"], disabled=True)
            st.button("상담 조건 확인하기", disabled=True)
    with st.expander("번호 필터와 제3자 제공 동의 실습 · 실제 신청과 무관"):
        st.iframe(r"""<!doctype html><html lang="ko"><meta charset="utf-8">
<style>body{font:15px/1.6 system-ui;color:#173d39;background:#eff8f5;padding:15px;border-radius:12px;margin:0}
select{font:inherit;padding:6px}output{display:block;font-weight:bold}</style>
가상 번호 선택 (실제 번호 입력 불가)<br>
<select id="num"><option>010-0000-0000</option><option>010-1111-1111</option>
<option>010-1234-5678</option><option>010-000-0000</option><option>010-4826-7391</option></select>
<p>예시 제공처 A사 · 상담 연락 목적 · 이름 및 전화번호 · 상담 종료 후 파기 · 거부 가능, 거부 시 예시 신청 제한</p>
<label><input type="checkbox" id="ok"> [연습] 제3자 제공에 동의합니다.</label>
<output id="msg" aria-live="polite"></output>
<script>
function check(){
const n=document.getElementById('num').value.replaceAll('-','');
const valid=/^010\d{8}$/.test(n)&&!/^010(\d)\1{7}$/.test(n)&&!['12345678','87654321'].includes(n.slice(3));
document.getElementById('msg').textContent=!valid?'연속·반복 또는 형식 오류 번호 차단':document.getElementById('ok').checked?'연습 통과 · 전송 없음':'연습용 동의를 확인하세요';
}
document.onchange=check;check()</script></html>""", height=305)

with writer:
    st.subheader("채널에 맞는 홍보 글")
    ch = st.selectbox("게시할 채널", list(CHANNELS), format_func=CHANNELS.get)
    if not links:
        st.caption("브릿지를 만들기 전에는 링크 없는 초안을 생성합니다.")
    if st.button("홍보 글 생성", type="primary"):
        with st.spinner("문안을 다듬고 있어요"):
            S.draft = (cid, ch, *generate(cid, ch, key))
    if S.get("draft", ())[:2] == (cid, ch):
        _, _, body, mode = S.draft
        st.caption(mode + " · 문안 오른쪽 위 복사 버튼을 누르세요.")
        st.code(f"{AD}\n\n{body}\n\n{links.get(ch, '[공유 링크 추가 필요]')}", language=None, wrap_lines=True)
        st.caption("게시 전 사실관계, 제휴사 허용 문구, 채널별 광고 규정을 확인하세요.")
    st.divider()
    if st.toggle("🤖 에이전트 자동 예약 발행 ON/OFF"):
        plan = (cid, ch, links.get(ch))
        if S.get("plan") != plan:
            S.plan, S.start = plan, datetime.now(KST)
        st.info("모의 예약 · 실제 발행이나 계정 연결은 없습니다.")
        for i, action in enumerate(["초안 검토", "예약 대기", "발행 예정"]):
            moment = S.start + timedelta(hours=2*i)
            st.write(f"◷　{moment:%m/%d %H:%M} KST　·　{name} / {CHANNELS[ch]}　·　{action}")
    else:
        S.plan = None
        st.caption("모의 예약이 꺼져 있습니다.")

with calc:
    st.subheader("월 수익 시뮬레이터")
    visitors = st.slider("월 방문자 수", 0, 50000, 1500, 100)
    conversion = st.slider("신청 전환율 (%)", 0.0, 20.0, 2.0, 0.1)
    approval = st.slider("신청 중 승인율 (%)", 0, 100, 60)
    amount = st.number_input("건당 단가 (원)", 0, 10000000, price, key=f"p_{cid}_{price}")
    count = visitors * conversion * approval / 10000
    gross = round(count * amount)
    fee = 29000
    a, b = st.columns(2)
    a.metric("예상 월 지급액", f"{gross:,}원")
    b.metric("구독료 회수 배수", f"{gross / fee:,.2f}배")
    st.write(f"예상 승인 {count:,.1f}건　·　구독료 차감 후 {gross-fee:,}원")
    st.caption("월 방문자 × 전환율 × 승인율 × 단가 기준입니다. 세금·기타 비용 제외, 실제 수익은 달라질 수 있습니다.")
    with st.container(border=True):
        st.markdown("**스튜디오 요금제　월 29,000원**")
        st.caption("요금제 시뮬레이션입니다. 실제 결제나 청구는 없습니다.")
