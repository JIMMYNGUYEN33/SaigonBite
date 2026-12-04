# Author: Nguyen Gia Phuc - 524K0011
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database", "saigonbite.db")
SQL_PATH = os.path.join(BASE_DIR, "database", "SaigonBite_DB.sql")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    with open(SQL_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()
    print("Da khoi tao thanh cong 7 bang SQLite (saigonbite.db)!")