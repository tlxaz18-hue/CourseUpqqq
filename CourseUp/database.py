import os
import sqlite3
from flask import g
from openpyxl import load_workbook

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "instance", "courseup.db")
DATASET_PATH = os.path.join(BASE_DIR, "data", "course_dataset.xlsx")

COURSE_COLUMNS = {
    "objectives": "TEXT DEFAULT ''",
    "audience": "TEXT DEFAULT ''",
    "prerequisites": "TEXT DEFAULT ''",
    "requirements": "TEXT DEFAULT ''",
    "syllabus": "TEXT DEFAULT ''",
}

def get_db():
    if "db" not in g:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def close_db(_=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def import_courses_from_excel(db):
    """Import the supplied 77-course workbook once, when the course table is empty."""
    if not os.path.exists(DATASET_PATH):
        return 0
    wb = load_workbook(DATASET_PATH, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = ws.iter_rows(values_only=True)
    headers = [str(v).strip() if v is not None else "" for v in next(rows)]
    index = {name: i for i, name in enumerate(headers)}

    def value(row, header):
        i = index.get(header)
        if i is None or i >= len(row) or row[i] is None:
            return ""
        v = row[i]
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        return str(v).strip().replace("9Expert", "ผู้จัดอบรม").replace("9expert", "ผู้จัดอบรม")

    imported = []
    for row in rows:
        title = value(row, "ชื่อหลักสูตร")
        if not title:
            continue
        price_raw = value(row, "ราคา (บาท)")
        try:
            price = f"฿{float(price_raw):,.0f}"
        except (TypeError, ValueError):
            price = price_raw or "สอบถามราคา"
        imported.append((
            title,
            value(row, "หัวข้อโปรแกรม"),
            value(row, "รายละเอียดหลักสูตร"),
            "ดูรายละเอียดหลักสูตร",
            price,
            value(row, "วัตถุประสงค์"),
            value(row, "หลักสูตรนี้เหมาะสำหรับ"),
            value(row, "พื้นฐานของผู้เข้าอบรม"),
            value(row, "ความต้องการของระบบ"),
            value(row, "หัวข้อการฝึกอบรม"),
        ))
    db.executemany("""INSERT INTO courses
        (title, category, description, duration, price, objectives, audience, prerequisites, requirements, syllabus)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", imported)
    wb.close()
    return len(imported)

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      username TEXT NOT NULL,
      email TEXT NOT NULL UNIQUE,
      password_hash TEXT NOT NULL,
      role TEXT NOT NULL DEFAULT 'user',
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS courses (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      category TEXT DEFAULT '',
      description TEXT DEFAULT '',
      duration TEXT DEFAULT '',
      price TEXT DEFAULT '',
      objectives TEXT DEFAULT '',
      audience TEXT DEFAULT '',
      prerequisites TEXT DEFAULT '',
      requirements TEXT DEFAULT '',
      syllabus TEXT DEFAULT '',
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS favorites (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP,
      UNIQUE(user_id, course_id)
    );
    CREATE TABLE IF NOT EXISTS career_assessments (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      goal TEXT NOT NULL DEFAULT '',
      skills_json TEXT NOT NULL,
      interests_json TEXT NOT NULL,
      results_json TEXT NOT NULL,
      ai_summary TEXT NOT NULL DEFAULT '',
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS learning_progress (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
      status TEXT NOT NULL DEFAULT 'planned',
      progress INTEGER NOT NULL DEFAULT 0,
      notes TEXT NOT NULL DEFAULT '',
      started_at TEXT,
      completed_at TEXT,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP,
      updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
      UNIQUE(user_id, course_id)
    );
    """)
    # Add fields safely if the database came from an earlier starter version.
    existing = {r[1] for r in db.execute("PRAGMA table_info(courses)").fetchall()}
    for name, definition in COURSE_COLUMNS.items():
        if name not in existing:
            db.execute(f"ALTER TABLE courses ADD COLUMN {name} {definition}")
    count = db.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
    if count == 0:
        import_courses_from_excel(db)
    db.commit()
    db.close()
