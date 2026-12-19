"""익명 월별 CPA 정산. 표준 라이브러리만 사용하며 네트워크나 DB에 접근하지 않는다."""
import argparse
import csv
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from pathlib import Path

CHANNELS = ("네이버 블로그", "스레드·릴스", "당근·커뮤니티")
SHARED = "공통비"
FIELDS = ("날짜", "채널", "지급명세액(원)", "실입금액(원)", "환불액(원)", "비용(원)")
SIZE_LIMIT = 64 * 1024


def today_kst():
    return datetime.now(timezone(timedelta(hours=9))).date()


def csv_bytes(rows):
    buffer = StringIO(newline="")
    csv.writer(buffer).writerows(rows)
    return buffer.getvalue().encode("utf-8-sig")


def template():
    first = today_kst().replace(day=1).isoformat()
    return csv_bytes([FIELDS, *((first, c, 0, 0, 0, 0) for c in (*CHANNELS, SHARED))])


@dataclass(frozen=True)
class Balance:
    statement: int
    received: int
    refunds: int
    costs: int

    @property
    def difference(self):
        return self.received - self.statement

    @property
    def net(self):
        return self.received - self.refunds - self.costs

    def values(self):
        return self.statement, self.received, self.difference, self.refunds, self.costs, self.net


@dataclass(frozen=True)
class Month:
    period: str
    channels: dict[str, Balance]

    @property
    def total(self):
        return Balance(*(sum(getattr(b, field) for b in self.channels.values())
                         for field in ("statement", "received", "refunds", "costs")))

    @property
    def unmatched(self):
        return [name for name, b in self.channels.items() if b.difference]

    def export(self):
        header = ("월", "채널", "지급명세액(원)", "실입금액(원)", "입금차이(원)",
                  "환불액(원)", "비용(원)", "순수익(원)")
        return csv_bytes([header, *((self.period, n, *b.values()) for n, b in self.channels.items()),
                          (self.period, "합계", *self.total.values())])


def settle(data, *, today=None):
    """하나의 월별 스냅숏을 검증하고 전체를 다시 계산한다. 기존 값에 누적하지 않는다."""
    if len(data) > SIZE_LIMIT:
        raise ValueError("파일이 64KB를 초과합니다. 한 달치 합계만 사용하세요.")
    try:
        source = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            source = data.decode("cp949")
        except UnicodeDecodeError:
            raise ValueError("UTF-8 또는 CP949 형식의 CSV를 사용하세요.") from None
    today = today or today_kst()
    reader = csv.reader(StringIO(source, newline=""), strict=True)
    seen, totals, period = set(), {}, None
    try:
        if tuple(next(reader, [])) != FIELDS:
            raise ValueError("양식의 열 이름과 순서를 유지하세요. 개인정보 열은 허용하지 않습니다.")
        for row in reader:
            if not row:
                continue
            line = reader.line_num
            if len(row) != len(FIELDS):
                raise ValueError(f"{line}행의 열 수를 확인하세요.")
            day, channel, *amounts = (value.strip() for value in row)
            try:
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
                    raise ValueError
                parsed = date.fromisoformat(day)
            except ValueError:
                raise ValueError(f"{line}행 날짜를 YYYY-MM-DD 형식으로 확인하세요.") from None
            if parsed > today:
                raise ValueError(f"{line}행은 아직 지나지 않은 날짜입니다.")
            period = period or day[:7]
            if day[:7] != period:
                raise ValueError(f"{line}행의 월이 다릅니다. 파일 하나에는 한 달만 넣으세요.")
            if channel not in (*CHANNELS, SHARED):
                raise ValueError(f"{line}행의 채널은 양식에 있는 이름만 사용할 수 있습니다.")
            if (day, channel) in seen or (channel == SHARED and channel in totals):
                raise ValueError(f"{line}행 중복입니다. 채널별 하루 한 줄, 공통비는 월 한 줄입니다.")
            seen.add((day, channel))
            values = []
            for field, raw in zip(FIELDS[2:], amounts):
                if not re.fullmatch(r"[0-9]{1,13}|[0-9]{1,3}(?:,[0-9]{3}){1,4}", raw):
                    raise ValueError(f"{line}행 {field}에 0 이상 정수를 입력하세요. 빈칸은 0으로 채우세요.")
                value = int(raw.replace(",", ""))
                if value > 10**12:
                    raise ValueError(f"{line}행 {field} 금액이 1조 원을 넘습니다.")
                values.append(value)
            if channel == SHARED and any(values[:-1]):
                raise ValueError(f"{line}행 공통비는 비용 칸에만 넣으세요.")
            balance = totals.setdefault(channel, [0] * 4)
            for i, amount in enumerate(values):
                balance[i] += amount
    except csv.Error:
        raise ValueError(f"{reader.line_num}행 부근의 CSV 구분 기호와 따옴표를 확인하세요.") from None
    if not any(name in totals for name in CHANNELS):
        raise ValueError("최소 한 채널의 실적이 필요합니다.")
    if SHARED not in totals:
        raise ValueError("월 공통비 행이 필요합니다. 공통비가 없다면 비용에 0을 입력하세요.")
    return Month(period, {k: Balance(*totals[k]) for k in (*CHANNELS, SHARED) if k in totals})


def main():
    parser = argparse.ArgumentParser(description="익명 CPA 월별 정산 결과를 JSON으로 출력합니다.")
    parser.add_argument("csv", type=Path, help="한 달치 정산 CSV 경로")
    parser.add_argument("--target", type=int, help="순수익 목표액(원)")
    args = parser.parse_args()
    if args.target is not None and args.target < 0:
        parser.error("목표는 0 이상이어야 합니다.")
    try:
        with args.csv.open("rb") as f:
            month = settle(f.read(SIZE_LIMIT + 1))
    except OSError:
        parser.error("파일을 열 수 없습니다.")
    except ValueError as err:
        parser.error(str(err))
    total = month.total
    result = dict(period=month.period, currency="KRW", statement=total.statement,
                  received=total.received, refunds=total.refunds, costs=total.costs,
                  shared_costs=month.channels[SHARED].costs, net=total.net,
                  unmatched={name: month.channels[name].difference for name in month.unmatched})
    if args.target is not None:
        result["shortfall"] = max(args.target - total.net, 0)
    print(json.dumps(result))
    return 1 if month.unmatched else 0


if __name__ == "__main__":
    raise SystemExit(main())
