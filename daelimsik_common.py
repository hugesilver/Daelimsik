"""대림식 크롤러 공통 기능: 학교 홈페이지 요청, 안전한 파일 저장, 로그."""
import json
import logging
import os
import sys
import tempfile
from logging.handlers import RotatingFileHandler

import requests

# 학교 홈페이지는 이름을 밝히지 않은 도구 요청(python-requests, curl 등)에 404를 준다.
# robots.txt는 모든 봇의 크롤링을 허용하므로, 봇 이름과 저장소 주소를 밝혀서 요청한다.
USER_AGENT = "Daelimsik/2.0 (KakaoTalk campus cafeteria bot; +https://github.com/hugesilver/Daelimsik)"
TIMEOUT_SECONDS = 20

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(BASE_DIR, "crawler.log")

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT})


def get_logger(name):
    """crawler.log(1MB씩 4개까지 보관)와 표준 에러에 함께 기록하는 로거."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter("%(asctime)s [%(name)s] %(levelname)s %(message)s")
        file_handler = RotatingFileHandler(LOG_PATH, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        stderr_handler = logging.StreamHandler(sys.stderr)
        stderr_handler.setFormatter(formatter)
        logger.addHandler(stderr_handler)
    return logger


def fetch(url):
    """학교 홈페이지에 요청하고, 200이 아니면 예외를 던진다."""
    response = _session.get(url, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response


def fetch_json(url):
    return fetch(url).json()


def write_json(path, data):
    """임시 파일에 다 쓴 뒤 바꿔치기해서, 챗봇이 반쯤 쓰인 파일을 읽는 일이 없게 한다."""
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as outfile:
            json.dump(data, outfile, ensure_ascii=False)
        os.chmod(tmp_path, 0o664)
        os.replace(tmp_path, path)
    except BaseException:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise
