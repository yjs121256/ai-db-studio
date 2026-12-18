import base64
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, unquote_plus
from campaigns import DB, TEN, DB_LIST, SITES, parse_db, parse_feed, read_source, private_rates

import pandas as pd
import streamlit as st

st.set_page_config(page_title="링크공방 | CPA 스튜디오", page_icon="🪴", layout="centered")
S = st.session_state
TABS = ["🔥 DB 시세판", "🚀 브릿지 생성", "✍️ 홍보·예약", "💰 수익·요금제"]
# 이름, 난이도, 승인 팁, 비교 항목
DATA = {
    "home": ("인테리어 견적", "보통", "시공 가능 지역과 최소 공사 범위를 확인하세요.", "자재비와 철거비"),
    "dental": ("임플란트 상담", "어려움", "의료광고 심의 여부와 허용 소재를 먼저 확인하세요.", "상담 절차와 비용 항목"),
    "car": ("장기렌트", "보통", "개인·법인 대상과 계약 기간 조건을 구분하세요.", "선납금과 총 납부액"),
    "water": ("정수기 렌탈", "쉬움", "기존 가입자와 중복 신청 제외 기간을 확인하세요.", "관리 주기와 약정 기간"),
    "law": ("개인회생 상담", "어려움", "승인 예측을 피하고 허용된 상담 안내만 사용하세요.", "상담 비용과 준비 서류"),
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


if st.query_params.get("beta") == "1":
    from studio_beta import render
    render()
    st.stop()


@st.cache_data(ttl=60, show_spinner=False, max_entries=8)
def prices(source, feed):
    raw = read_source(feed or DB_LIST)
    now = datetime.now(KST)
    data = parse_feed(raw, now) if feed else parse_db(raw)
    return data, now


def render_market(source, feed, token=None):
    try:
        rows, fetched = private_rates(feed, token) if token else prices(source, feed)
        rows = [r for r in rows if "updated" not in r or
                datetime.now(KST) - r["updated"] <= timedelta(minutes=10)]
        if not rows:
            raise ValueError
    except Exception:
        st.warning("최신 단가를 확인하지 못했습니다. 공식 목록에서 확인하세요.")
        return {}
    label = "클라우드 수집" if token else "조회"
    st.caption(f"{source} · {fetched:%m/%d %H:%M:%S} KST {label} · 기본 CPA 단가, 추가 보너스 제외")
    frame = pd.DataFrame([{"캠페인": r["name"], "건당 단가": r["price"],
                           "잔여": r["remaining"], "전일 대비": r["change"],
                           "기준 시각": r.get("updated", fetched).strftime("%H:%M:%S")} for r in rows])
    st.dataframe(frame, hide_index=True, width="stretch",
                 column_config={"건당 단가": st.column_config.NumberColumn(format="localized")})
    return {r["code"]: r for r in rows}


def apply_rate():
    picked = S.get("private_ten", {}).get("pick")
    if not isinstance(picked, dict):
        return
    topic, amount, stamp = (picked.get(k) for k in ("topic", "price", "stamp"))
    if (S.market != TEN or not isinstance(topic, str) or topic not in DATA or
            type(amount) is not int or not 1 <= amount <= 10000000 or
            type(stamp) is not int or not -10 <= datetime.now(KST).timestamp()-stamp/1000 < 600):
        return
    S.cid = topic
    S[f"rate_{TEN}_{topic}"] = amount
    S[f"p_{TEN}_{topic}_{amount}"] = amount
    S.ten_selection = (topic, amount, stamp)
    S.nav = TABS[3]


def personal_rates():
    st.markdown("#### 텐핑 · 내 계정 단가")
    if desktop:
        st.caption("왼쪽 텐핑 홈에 로그인하세요. 참여 목록을 5분마다 새로고침합니다. 동기화 중지는 창 상단에서 가능합니다.")
    else:
        st.link_button("Windows 자동 동기화 앱 받기 · ZIP", "https://github.com/yjs121256/ai-db-studio/raw/main/LinkStudio-Windows.zip")
        st.caption("Chrome 확장 없이 자동 연결하려면 압축을 풀고 LinkStudio.exe를 실행하세요. 일반 브라우저에서는 텐핑 목록을 복사해 붙여넣을 수도 있습니다.")
    widget = st.components.v2.component("tenping_personal", html="""
    <section id="panel">
      <div class="actions"><input id="paste" autocomplete="off" placeholder="텐핑 목록 붙여넣기 (Ctrl+V)" aria-label="텐핑 목록 붙여넣기"><button id="sync">열린 탭 연결</button></div>
      <small id="hint">Windows 앱에서는 자동으로 연결됩니다. 열린 Chrome 탭 연결은 기존 확장 사용자용입니다.</small>
      <p id="status" role="status"></p>
      <div id="tools" hidden>
        <div class="actions"><input id="query" placeholder="상품명 검색" aria-label="상품명 검색">
        <select id="topic" aria-label="적용할 업종"><option value="home">인테리어 견적</option><option value="dental">임플란트 상담</option><option value="car">장기렌트</option><option value="water">정수기 렌탈</option><option value="law">개인회생 상담</option></select>
        <button id="clear">목록 지우기</button></div>
        <small>적용할 업종을 선택하세요. 단가 적용 시 해당 업종과 금액, 시각만 계산기에 전달합니다.</small>
        <div id="items"></div>
      </div>
    </section>""", css="""
    section{border:1px solid #82999455;border-radius:14px;padding:14px;font:15px/1.5 system-ui;color:var(--st-text-color)}
    .actions,.item{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
    input,select,button{padding:9px 10px;border:1px solid #82999477;border-radius:9px;font:inherit;min-width:0}
    input{flex:1;min-width:110px}button{background:#0e6657;color:white;cursor:pointer}
    button:disabled{opacity:.5;cursor:default}small{display:block;margin:6px 0;opacity:.8}
    p{font-weight:600;margin:8px 0}.item{padding:10px 0;border-top:1px solid #82999455}
    .item span{flex:1;min-width:135px;overflow-wrap:anywhere}.item b{color:#10967d}
    #items{max-height:340px;overflow:auto}.item button{font-size:13px}
    """, js=Path(__file__).with_name("tenping.js").read_text(encoding="utf-8-sig"))
    widget(key="private_ten", on_pick_change=apply_rate)
    st.caption("목록은 이 브라우저 탭 안에서만 처리하며 10분 후 만료됩니다. 붙여넣은 시각은 제휴사 갱신 시각과 다를 수 있습니다.")
    if desktop:
        return
    with st.expander("기존 사용자용 · Chrome 확장 설치 방법"):
        st.write("압축을 풀고 Chrome 확장 프로그램 관리에서 개발자 모드 → 압축해제된 확장 프로그램을 로드합니다 → 압축을 푼 폴더를 선택하세요. 텐핑 홈과 이 앱을 같은 창에서 다시 열고 ‘열린 탭 연결’을 누르세요.")
        st.caption("텐핑 홈의 표시된 상품명·오늘 단가·잔여량을 읽습니다. 로그인 정보나 쿠키는 읽지 않습니다. 원본 탭은 직접 새로고침하세요.")
        buf = BytesIO()
        with ZipFile(buf, "w") as archive:
            for file in ("manifest.json", "rates-content.js", "rates-worker.js"):
                archive.write(Path(__file__).with_name(file), file)
        st.download_button("Chrome 확장 ZIP 다운로드", buf.getvalue(), "link-studio-tenping.zip",
                           mime="application/zip", on_click="ignore")


def show_official(source):
    if source == DB:
        st.caption("외부 사이트 원본입니다. 로그인은 공식 사이트 새 창에서만 진행하세요.")
    if source == TEN:
        if not desktop:
            st.link_button("텐핑 참여 목록 열기 ↗", SITES[TEN])
        personal_rates()
        return
    st.link_button(f"{source} 공식 목록 새 창에서 열기 ↗", SITES[source])
    refresh = st.toggle("공식 목록 5분마다 다시 열기", value=True, key="auto_"+source)

    @st.fragment(run_every=300 if refresh else None)
    def panel():
        ts = S.setdefault("opened_"+source, datetime.now(KST))
        if refresh and (datetime.now(KST) - ts).total_seconds() >= 299:
            ts = S["opened_"+source] = datetime.now(KST)
        st.caption(f"원본 열기 요청 {ts:%H:%M:%S} KST · 아래 화면이 비면 새 창을 이용하세요.")
        # Force a fresh browser navigation, without sending session cookies to this server.
        with st.container(key=f"src_{source}_{ts.timestamp():.0f}"):
            st.iframe(SITES[source], height=530, alt=source + " 공식 캠페인 목록")
    panel()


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
desktop = st.query_params.get("desktop") == "tenping"
source = S.setdefault("market", TEN if desktop else DB)
feed = setting("DBSENSE_CSV_URL" if source == DB else "TENPING_CSV_URL")
enabled = bool(feed) or (source == DB and str(setting("DBSENSE_PUBLISH_APPROVED")).lower() == "true")
st.html("""<style>.block-container{padding-top:3.5rem;max-width:880px}
h1,h2,h3,p{word-break:keep-all}
.st-key-banner{background:linear-gradient(115deg,#102e36,#09574e);border-radius:20px;padding:22px 26px}
.st-key-banner *{color:white!important}
.st-key-banner h2{padding:0 0 8px}
[data-testid="stMetricValue"]{font-size:1.55rem}</style>""")
with st.container(key="banner"):
    st.caption("LINK STUDIO    /    링크공방     ·     " + ("AI 연결 설정됨" if key else "데모 모드"))
    st.header("첫 캠페인부터 공유까지")
    st.write(f"선택 업종　{name}　 ·　 {source}")
if not desktop:
    st.markdown("**[월간 성과표 열기 ↗](?beta=1)**　채널별 실제 입금과 비용을 무료로 비교하세요.")
board, builder, writer, calc = st.tabs(TABS, key="nav", on_change="rerun")
with board:
    st.subheader("CPA 캠페인 단가")
    st.radio("플랫폼", [DB, TEN], horizontal=True, key="market")
    rows = {}
    cloud_token = None
    if source == TEN and not desktop and setting("TENPING_PRIVATE_ENDPOINT"):
        cloud_token = st.text_input("개인 시세판 조회 키", type="password", key="cloud_read_key",
                                    help="링크공방 전용 키만 입력하세요. 텐핑 비밀번호는 입력하지 마세요.")
        if cloud_token:
            feed = setting("TENPING_PRIVATE_ENDPOINT")
            enabled = True
    if enabled and not (desktop and source == TEN):
        rows = render_market(source, feed, cloud_token)
        st.link_button("공식 목록에서 확인 ↗", SITES[source])
    if not rows and board.open:
        show_official(source)
    if enabled and board.open:
        @st.fragment(run_every=65)
        def poll():
            if "last_market_run" in S and (datetime.now(KST) - S.last_market_run).total_seconds() >= 60:
                S.last_market_run = datetime.now(KST)
                st.rerun()
            S.setdefault("last_market_run", datetime.now(KST))
        poll()
    st.markdown("#### 내 캠페인 설정")
    st.caption("공식 목록에서 확인한 기본 단가만 입력하세요. 직접 입력한 값은 이 세션에서만 사용됩니다.")
    for k, (label, level, tip, _) in DATA.items():
        with st.container(border=True):
            st.markdown(f"**{label}**　·　{level}")
            st.caption(tip)
            options = [code for code, row in rows.items() if row["topic"] == k]
            if options:
                st.selectbox("단가 적용 대상", [""] + options,
                             format_func=lambda code: f'{rows[code]["name"]} · {rows[code]["price"]:,}원' if code else "직접 입력",
                             key=f"pick_{source}_{k}")
            chosen = S.get(f"pick_{source}_{k}")
            if chosen not in options:
                st.number_input(f"{label} 건당 단가 (원)", min_value=1, max_value=10000000, value=None,
                                placeholder="미확인", key=f"rate_{source}_{k}")
            st.button("이 캠페인으로 내 머신 만들기", key=k, width="stretch",
                      on_click=select_campaign, args=(k,), type="primary" if k == cid else "secondary")
    st.caption("난이도와 팁은 입문자용 참고 정보입니다. 잔여량과 채널 제한은 제휴사에서 확인하세요.")

selected = rows.get(S.get(f"pick_{source}_{cid}"))
price = selected["price"] if selected else S.get(f"rate_{source}_{cid}")

base = (setting("PUBLIC_URL") or st.context.url or "http://localhost:8501").split("?")[0].rstrip("/") + "/"
with builder:
    st.subheader(f"{name} 브릿지 만들기")
    st.caption("공개용 HTTPS 홍보 링크만 입력하세요. 주소는 공유 링크에서 복원 가능합니다. 이름·전화번호·비밀키 입력 금지.")
    url = st.text_input("내 CPA 홍보 링크", placeholder="https://example.com/offer?ref=demo",
                        key="link_" + source + cid, max_chars=1500).strip()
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
    imported = S.get("ten_selection")
    from_ten = source == TEN and imported and imported[:2] == (cid, price)
    if from_ten and datetime.now(KST).timestamp()-imported[2]/1000 >= 600:
        st.warning("가져온 단가가 만료되었습니다. 시세판에서 다시 가져오세요.")
        price = None
    st.caption(f"{source} · {name} · " + (selected["name"] if selected else "오늘 단가 가져오기" if from_ten else "직접 입력"))
    amount = st.number_input("건당 단가 (원)", 1, 10000000, price, placeholder="확인한 금액 입력",
                             key=f"p_{source}_{cid}_{price}")
    if amount is None:
        st.info("단가를 확인한 후 입력하면 수익과 구독료 회수 배수를 계산합니다.")
    else:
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
        if not desktop:
            st.markdown("[실제 성과 계산 및 유료 베타 문의 ↗](?beta=1)")
