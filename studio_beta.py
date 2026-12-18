"""링크공방 성과표. 입력은 현재 Streamlit 세션에서만 계산한다."""
import csv
from io import StringIO
from urllib.parse import quote, urlencode

import streamlit as st

PRICE = 29_000
CHANNELS = ("네이버 블로그", "스레드·릴스", "당근·커뮤니티")
COLUMNS = ("신청 건수", "승인 건수", "입금액(원)", "직접비(원)")
INBOX = "yjs121256@gmail.com"


def calculate(counts):
    if len(counts) != len(CHANNELS):
        raise ValueError("모든 채널의 합계를 확인해 주세요.")
    rows = []
    for channel, values in zip(CHANNELS, counts):
        if len(values) != 4 or any(type(v) is not int or v < 0 for v in values):
            raise ValueError("모든 항목은 0 이상의 정수로 입력해 주세요.")
        applications, approvals, received, costs = values
        if approvals > applications:
            raise ValueError(f"{channel}의 승인 건수가 신청 건수보다 많습니다.")
        rate = f"{approvals / applications:.1%}" if applications else "—"
        rows.append((channel, applications, approvals, rate, received, costs, received - costs))
    profit = sum(row[-1] for row in rows)
    return rows, profit, profit - PRICE


def report(rows):
    out = StringIO()
    w = csv.writer(out)
    w.writerow(["채널", "신청 건수", "승인 건수", "승인율", "입금액(원)", "직접비(원)", "입금액-직접비(원)"])
    w.writerows(rows)
    return out.getvalue().encode("utf-8-sig")


def interest_url():
    subject = "[링크공방] 월 29,000원 유료 베타 참여 문의"
    body = ("안녕하세요. 링크공방 유료 베타가 열리면 안내받고 싶습니다.\r\n"
            "주로 사용하는 채널(선택)\r\n"
            "가장 시간을 줄이고 싶은 작업(선택)\r\n"
            "월 29,000원 이용 의향(선택)\r\n\r\n"
            "이 메일은 참여 문의이며 구독 신청이나 결제에 동의하는 절차가 아닙니다.")
    return f"mailto:{INBOX}?" + urlencode({"subject": subject, "body": body}, quote_via=quote)


def show_interest():
    with st.container(border=True):
        st.subheader("유료 베타에 관심이 있으신가요?")
        st.write("월 29,000원으로 검토 중입니다. 지금은 무료이며 자동 결제되지 않습니다.")
        st.caption("입력한 성과는 메일에 포함되지 않습니다. 메일 앱에서 내용을 확인하고 직접 보낼 수 있습니다.")
        st.markdown(f"**[메일 앱에서 참여 문의 작성하기 ↗]({interest_url()})**")
        st.caption(f"메일 앱이 열리지 않으면 {INBOX}로 ‘링크공방 유료 베타 참여 문의’를 보내세요. 고객 정보와 계정 비밀번호는 보내지 마세요.")


def render():
    st.html("""<style>.block-container{max-width:900px;padding-top:3rem}
    h1,h2,h3,p{word-break:keep-all}
    .st-key-hero{background:#103e3b;padding:20px 24px;border-radius:17px}
    .st-key-hero *{color:#fff!important}
    [data-testid=stMetricValue]{font-size:1.55rem}</style>""")
    st.markdown("[← 링크공방 홈](./)")
    with st.container(key="hero"):
        st.caption("LINK STUDIO    /    월간 성과표")
        st.header("어느 채널에서 얼마가 남았나요?")
        st.write("이번 달 입금에서 직접비를 빼고, 구독료를 부담한다면 얼마가 남을지 비교해 보세요.")
    st.subheader("채널별 성과")
    st.write("신청과 승인은 같은 달에 신청한 건을 기준으로 입력하세요. 입금은 신청 시기와 관계없이 이번 달에 실제로 받은 금액입니다.")
    st.caption("합계 숫자만 입력하세요. 이름·전화번호·계정 정보는 받지 않습니다. 채널 간 비용은 한 번만 반영하고, 미사용 채널은 0으로 두세요.")
    demo = st.toggle("가상 예시로 사용해 보기", value=False)
    if demo:
        # Streamlit drops keys for hidden widgets unless the session retains them.
        for i in range(len(CHANNELS)):
            for j in range(len(COLUMNS)):
                key = f"perf_{i}_{j}"
                if key in st.session_state:
                    st.session_state[key] = st.session_state[key]
        st.info("가상 예시를 보고 있습니다. 실제 입력값과 분리되며 실적이나 수익 전망이 아닙니다.")
        numbers = [(21, 12, 60000, 15000), (8, 4, 20000, 5300), (4, 1, 0, 2000)]
    else:
        numbers = []
        for i, channel in enumerate(CHANNELS):
            with st.container(border=True):
                st.markdown(f"**{channel}**")
                values = []
                for j, (col, name) in enumerate(zip(st.columns(4), COLUMNS)):
                    limit = 100_000_000 if j < 2 else 10**12
                    values.append(col.number_input(name, min_value=0, max_value=limit, value=0,
                                                   step=1, key=f"perf_{i}_{j}"))
                numbers.append(values)
    try:
        rows, profit, after = calculate(numbers)
    except ValueError as err:
        st.error(str(err))
    else:
        st.subheader("가상 예시 결과" if demo else "이번 달 입력 결과")
        a, b, c = st.columns(3)
        a.metric("입금액 합계", f"{sum(row[4] for row in rows):,}원")
        b.metric("직접비 차감 후", f"{profit:,}원")
        c.metric("구독료 29,000원 가정 시", f"{after:,}원")
        if not any(any(x) for x in numbers):
            st.caption("아직 입력 전입니다. 위 구독료는 가정이며 청구되지 않습니다.")
        elif after < 0:
            st.info(f"입금에서 직접비를 뺀 금액이 가정한 구독료보다 {-after:,}원 적습니다.")
        else:
            st.success(f"입금에서 직접비와 가정한 구독료를 한 번씩 빼면 {after:,}원 남습니다.")
        st.table([{"채널": row[0], "신청": row[1], "승인": row[2], "승인율": row[3],
                   "직접비 차감 후": f"{row[6]:,}원"} for row in rows])
        st.caption("승인율은 신청 건수 대비 승인 비율입니다. 미입금 승인 건은 입금액에서 제외하세요. 세금·인건비 등 입력하지 않은 비용은 빠집니다.")
        if not demo:
            st.download_button("채널별 결과 CSV 저장", report(rows), "linkstudio-month.csv",
                               mime="text/csv", on_click="ignore")
    show_interest()
