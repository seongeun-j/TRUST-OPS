import re
from uuid import uuid4

from config import Config
from database.initialize import initialize_database


# 01. 고유 LAB 식별자 생성
def create_lab_id():

    return uuid4().hex


# 02. LAB 데이터베이스 경로 반환
def get_lab_db_path(lab_id):

    if not isinstance(lab_id, str):
        raise ValueError("Invalid LAB ID")

    if not re.fullmatch(r"[0-9a-f]{32}", lab_id):
        raise ValueError("Invalid LAB ID")

    return Config.LAB_DIR / f"{lab_id}.db"


# 03. LAB 데이터베이스 초기화
def initialize_lab_database(lab_id):

    db_path = get_lab_db_path(lab_id)

    initialize_database(
        db_path=db_path,
        is_lab=True
    )

    return db_path

def reset_lab_database(lab_id):

    db_path = get_lab_db_path(lab_id)

    if db_path.exists():
        db_path.unlink()

    return initialize_lab_database(lab_id)