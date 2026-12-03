import sys

from daelimsik_common import fetch_json, get_logger, write_json
from private_variables import PATH_ANNOUNCEMENT

log = get_logger("announcement")

# (MENU_ID, BOARD_SEQ, 저장 파일, 게시판 이름)
BOARDS = [
    ("30", "1", "l_administrative.json", "행정"),
    ("900", "8", "l_bachelor.json", "학사"),
    ("990", "9", "l_scholarship.json", "장학"),
]
ITEM_COUNT = 5


def output(title, items, buttonlabel, weblink):
    return {
        "version": "2.0",
        "template": {
            "outputs": [
                {
                    "listCard": {
                        "header": {
                            "title": title
                        },
                        "items": items,
                        "buttons": [
                            {
                                "label": buttonlabel,
                                "action": "webLink",
                                "webLinkUrl": weblink
                            }
                        ]
                    }
                }
            ]
        }
    }


def listitem(title, desc, link):
    return {
        "title": title,
        "description": desc,
        "link": {
            "web": link
        }
    }


def crawl_board(menu_id, board_seq, filename, name):
    url = f"https://www.daelim.ac.kr/ajaxf/FrBoardSvc/BBSViewList.do?pageNo=1&MENU_ID={menu_id}&SITE_NO=2&BOARD_SEQ={board_seq}"
    posts = fetch_json(url)["data"]["list"]
    if not posts:
        raise ValueError("공지 목록이 비어 있음")

    items = [
        listitem(
            f"{'[공지] ' if post['TOP_YN'] == 'Y' else ''}{post['SUBJECT']}",
            post["WRITE_DATE"],
            f"https://www.daelim.ac.kr/cms/FrBoardCon/BoardView.do?MENU_ID={menu_id}&SITE_NO=2&BOARD_SEQ={board_seq}&BBS_SEQ={post['BBS_SEQ']}"
        )
        for post in posts[:ITEM_COUNT]
    ]

    write_json(f"{PATH_ANNOUNCEMENT}/{filename}",
               output(f"대림대학교 {name} 공지사항", items, f"{name} 공지사항 전체보기",
                      f"https://www.daelim.ac.kr/cms/FrCon/index.do?MENU_ID={menu_id}#page1"))


def main():
    failed = []
    # 게시판 하나가 실패해도 나머지는 갱신하고, 실패한 게시판은 이전 파일을 그대로 둔다.
    for board in BOARDS:
        try:
            crawl_board(*board)
        except Exception:
            failed.append(board[3])
            log.exception("%s 공지 갱신 실패 (이전 파일 유지)", board[3])

    if failed:
        return 1
    log.info("공지 %d개 게시판 갱신", len(BOARDS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
