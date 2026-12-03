import sys

from bs4 import BeautifulSoup, Comment

from daelimsik_common import fetch, get_logger, write_json
from private_variables import BLOCK_ID_SCHOOLBUS_ANYANG, BLOCK_ID_SCHOOLBUS_BEOMGYE, BLOCK_ID_SCHOOLBUS_ALL, \
    PATH_SCHOOLBUS

log = get_logger("schoolbus")

BUS_URL = 'https://www.daelim.ac.kr/cms/FrCon/index.do?MENU_ID=460'

# (역 이름, 정류장 버튼, 정류장 블록 ID, 역→학교 파일, 학교→역 파일, 정류장 안내 파일)
STATIONS = [
    ("안양역", "🚏 안양역 정류장", BLOCK_ID_SCHOOLBUS_ANYANG,
     "m_anyang_to_school.json", "m_school_to_anyang.json", "m_help_anyang.json"),
    ("범계역", "🚏 범계역 정류장", BLOCK_ID_SCHOOLBUS_BEOMGYE,
     "m_beomgye_to_school.json", "m_school_to_beomgye.json", "m_help_beomgye.json"),
]


def output(msg, quickreplies):
    return {
        "version": "2.0",
        "template": {
            "outputs": [
                {
                    "simpleText": {
                        "text": msg
                    }
                }
            ],
            "quickReplies": quickreplies
        }
    }


def quickreply(label, blockid):
    return {
        "action": "block",
        "messageText": label,
        "label": label,
        "blockId": blockid
    }


def bus_interval(text):
    if text and not text.isspace() and text != "해당시간":
        return f" (배차간격: {text})"
    else:
        return ''


def section(soup, station, class_name):
    """'안양역 통학버스'처럼 역 이름으로 시작하는 제목 뒤에 처음 나오는 class_name 상자."""
    for title in soup.select(".contTit"):
        if title.get_text(strip=True).startswith(station):
            return title.find_next("div", class_=class_name)
    return None


def table_rows(table):
    """rowspan으로 합쳐진 칸을 풀어서, 행마다 {열 제목: 내용} 사전으로 돌려준다."""
    headers = [th.get_text(" ", strip=True) for th in table.select("thead th")]
    rows = []
    carried = {}  # 열 번호 → [아래로 더 이어지는 행 수, 내용]
    for tr in table.select("tbody tr"):
        cells = iter(tr.find_all(["td", "th"]))
        row = []
        for col in range(len(headers)):
            if carried.get(col, [0])[0] > 0:
                carried[col][0] -= 1
                row.append(carried[col][1])
                continue
            cell = next(cells, None)
            text = cell.get_text(" ", strip=True) if cell else ""
            span = int(cell.get("rowspan", 1)) if cell else 1
            if span > 1:
                carried[col] = [span - 1, text]
            row.append(text)
        rows.append(dict(zip(headers, row)))
    return rows


def departures(rows, origin):
    """origin에서 출발하는 시간 목록.
    안양역 표는 '운행구분' 열에 출발지가 적혀 있고, 범계역 표는 출발지마다 열이 따로 있어서 두 형식을 모두 읽는다."""
    message = ""
    for row in rows:
        if origin in row:
            time = row[origin]
        elif origin in row.get("운행구분", "").replace(" ", ""):
            time = row.get("운행시간", "")
        else:
            continue
        if time and time != "-":
            message += f"- {time}{bus_interval(row.get('배차간격', ''))}\n"
    return message


def timetable_message(text, times):
    message = ""

    message += "[대림식 알림]\n"
    message += "\n"
    message += f"{text} 이동하는 셔틀버스 안내입니다.\n"
    message += "\n"

    message += times

    message += "\n※ 교통 혼잡 및 신호 대기로 인해 운행 시간이 변동될 수 있습니다."
    return message


# 정류장 정보

def helpoutput(info, alttext):
    if info:
        text = ""
        if info.find("ul").find("li"):
            location = info.find("ul").find("li")
            if location.find('b'):
                location.find('b').decompose()
            if location.find(string=lambda text: isinstance(text, Comment)):
                location.find(string=lambda text: isinstance(text, Comment)).extract()
            text = location.get_text().replace("\n", '').rstrip()
        return {
            "version": "2.0",
            "template": {
                "outputs": [
                    {
                        "simpleImage": {
                            "imageUrl": f"https://www.daelim.ac.kr{info.find('img').get('src')}",
                            "altText": alttext
                        }
                    },
                    {
                        "simpleText": {
                            "text": text
                        }
                    }
                ],
            }
        }


def main():
    try:
        soup = BeautifulSoup(fetch(BUS_URL).text, 'html.parser')
    except Exception:
        log.exception("셔틀버스 페이지 조회 실패 (이전 파일 유지)")
        return 1

    failed = []
    # 한 역의 표나 안내 모양이 바뀌어도 다른 역은 갱신하고, 바뀐 역은 이전 파일을 그대로 둔다.
    for station, stop_label, stop_block_id, to_school_file, from_school_file, help_file in STATIONS:
        try:
            area = section(soup, station, "lineTop_tbArea")
            table = area.find("table") if area else None
            if table is None:
                raise ValueError("시간표를 찾지 못함")
            rows = table_rows(table)
            to_school = departures(rows, station)
            from_school = departures(rows, "학교")
            if not to_school or not from_school:
                raise ValueError("시간표에서 출발 시간을 읽지 못함 (표 구조 변경 가능성)")
            help_json = helpoutput(section(soup, station, "comewayDiv"), f"{station} 정류장")
            if help_json is None:
                raise ValueError("정류장 안내를 찾지 못함")

            quickreplies = [quickreply("🚌 전체 셔틀버스 배차시간", BLOCK_ID_SCHOOLBUS_ALL),
                            quickreply(stop_label, stop_block_id)]
            write_json(f"{PATH_SCHOOLBUS}/{to_school_file}",
                       output(timetable_message(f"{station}에서 학교로", to_school), quickreplies))
            write_json(f"{PATH_SCHOOLBUS}/{from_school_file}",
                       output(timetable_message(f"학교에서 {station}으로", from_school), quickreplies))
            write_json(f"{PATH_SCHOOLBUS}/{help_file}", help_json)
        except Exception:
            failed.append(station)
            log.exception("%s 셔틀버스 갱신 실패 (이전 파일 유지)", station)

    if failed:
        return 1
    log.info("셔틀버스 시간표·정류장 안내 갱신")
    return 0


if __name__ == "__main__":
    sys.exit(main())
