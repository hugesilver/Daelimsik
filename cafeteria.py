import os.path
import sys
from datetime import date, timedelta, datetime

from daelimsik_common import fetch_json, get_logger, write_json
from private_variables import BLOCK_ID_CAFETERIA, PATH_CAFETERIA

log = get_logger("cafeteria")

today = date.today()
days = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
weekday_today = today.weekday()  # 월요일 0 일요일 6
file_weekday = ["mon", "tue", "wed", "thu", "fri"]

date_url = "https://www.daelim.ac.kr/ajaxf/FrBistroSvc/BistroDateInfo.do"

# (식당 이름, MENU_ID, BISTRO_SEQ, 운영시간 안내, 저장 폴더)
CAFETERIAS = [
    ("학생식당", "1470", "1",
     "※ 운영시간: 11:30 ~ 14:00 (석식, 방학 미운영)",
     "student"),
    ("교직원식당", "1480", "2",
     "※ 학기 운영시간: 11:40 ~ 14:00 / 17:00 ~ 19:00\n※ 방학 운영시간: 11:40 ~ 13:30 / 석식 미운영",
     "profstaff"),
]


def output(msg):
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
            "quickReplies": [
                {
                    "action": "block",
                    "messageText": "📆 주간 메뉴보기",
                    "label": "📆 주간 메뉴보기",
                    "blockId": BLOCK_ID_CAFETERIA
                }
            ]
        }
    }


def today_path(file_code):
    return f"{PATH_CAFETERIA}/{file_code}/m_{file_code}_today.json"


def cafeteria(cafeteria_name, menu, open_time, file_code, current_week_monday):
    for i in range(1, 8):  # 1에서 7까지
        day = datetime.strptime(current_week_monday, '%Y.%m.%d') + timedelta(days=(i - 1))

        message = ''
        message += "[대림식 알림]\n"
        message += "\n"
        message += f"{day.year}년 {day.month}월 {day.day}일 {days[i - 1]}\n{cafeteria_name} 메뉴입니다.\n"
        message += "\n"

        if menu == "" or i > 5:
            message += "메뉴가 없습니다.\n\n"
        else:
            blank = 0
            for j in range(1, 10):  # 1에서 9까지
                if (menu[f"CCT{i}{j}"] != "") and (menu[f"CCT{i}{j}"] is not None):
                    message += "[{}]\n".format(menu[f"CNM1{j}"])
                    message += "{}".format(menu[f"CCT{i}{j}"]).replace("\r", "").rstrip("\n") + "\n\n"
                else:
                    blank = blank + 1

            if blank >= 9:
                message += "메뉴가 없습니다.\n\n"

        message += "※ 식당 상황에 따라 메뉴가 변경될 수 있습니다.\n"
        message += open_time

        if i < 6:
            write_json(f"{PATH_CAFETERIA}/{file_code}/m_{file_code}_{file_weekday[i - 1]}.json", output(message))
        if (i - 1) == weekday_today:
            write_json(today_path(file_code), output(message))


def mark_today_unavailable(cafeteria_name, open_time, file_code):
    """오늘 메뉴 파일이 오늘 갱신된 적이 없을 때만, 지난 메뉴 대신 안내 문구로 바꾼다.
    오전에 이미 받아 둔 오늘 메뉴는 이후 실행이 실패해도 그대로 둔다."""
    path = today_path(file_code)
    if os.path.isfile(path) and date.fromtimestamp(os.path.getmtime(path)) == today:
        return

    message = ''
    message += "[대림식 알림]\n"
    message += "\n"
    message += f"{today.year}년 {today.month}월 {today.day}일 {days[weekday_today]}\n"
    message += f"{cafeteria_name} 메뉴를 학교 홈페이지에서 불러오지 못했습니다.\n"
    message += "잠시 후 다시 확인해 주세요.\n"
    message += "\n"
    message += open_time
    write_json(path, output(message))
    log.warning("%s 오늘 메뉴 파일을 안내 문구로 교체", cafeteria_name)


def main():
    try:
        week = fetch_json(date_url)["data"][0]
        current_week_monday = week["CURRENT_WEEK_MON_DAY"]
        current_week_friday = week["CURRENT_WEEK_FRI_DAY"]
    except Exception:
        log.exception("이번 주 날짜 조회 실패")
        for name, _, _, open_time, code in CAFETERIAS:
            mark_today_unavailable(name, open_time, code)
        return 1

    failed = []
    for name, menu_id, bistro_seq, open_time, code in CAFETERIAS:
        try:
            url = f"https://www.daelim.ac.kr/ajaxf/FrBistroSvc/BistroCarteInfo.do?pageNo=1&MENU_ID={menu_id}&BISTRO_SEQ={bistro_seq}&START_DAY={current_week_monday}&END_DAY={current_week_friday}"
            menu = fetch_json(url)["data"]
            cafeteria(name, menu, open_time, code, current_week_monday)
        except Exception:
            failed.append(name)
            log.exception("%s 메뉴 갱신 실패", name)
            mark_today_unavailable(name, open_time, code)

    if failed:
        return 1
    log.info("학식 메뉴 갱신 (%s ~ %s)", current_week_monday, current_week_friday)
    return 0


if __name__ == "__main__":
    sys.exit(main())
