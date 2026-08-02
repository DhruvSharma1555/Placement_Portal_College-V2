import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

DATABASE = "database.db"

def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def create_tables():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS admin(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS student(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_uid TEXT UNIQUE,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT,
        phone TEXT,
        resume TEXT,
        is_active INTEGER DEFAULT 1
    )
    """)

    cur.execute("""
CREATE TABLE IF NOT EXISTS company(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_uid TEXT,
    company_name TEXT,
    hr_contact TEXT,
    email TEXT UNIQUE,
    password TEXT,
    website TEXT,
    description TEXT,
    approval_status TEXT DEFAULT 'Pending',
    is_active INTEGER DEFAULT 1
)
""")
    cur.execute("""
CREATE TABLE IF NOT EXISTS drive(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    drive_uid TEXT UNIQUE,
    company_id INTEGER,
    job_title TEXT,
    job_description TEXT,
    eligibility TEXT,
    deadline TEXT,
    status TEXT DEFAULT 'Pending',
    is_deleted INTEGER DEFAULT 0,
    FOREIGN KEY(company_id) REFERENCES company(id)
)
""")

    cur.execute("""CREATE TABLE IF NOT EXISTS application(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_uid TEXT,
    student_id INTEGER,
    drive_id INTEGER,
    status TEXT DEFAULT 'Applied',
    applied_on TEXT,
    UNIQUE(student_id, drive_id))
""")
    # Default admin
    cur.execute("SELECT * FROM admin WHERE username='admin'")
    admin_row = cur.fetchone()
    if not admin_row:
        hashed = generate_password_hash("admin123")
        cur.execute("INSERT INTO admin(username,password) VALUES('admin',?)", (hashed,))
    elif admin_row["password"] == "admin123":
        hashed = generate_password_hash("admin123")
        cur.execute("UPDATE admin SET password=? WHERE id=?", (hashed, admin_row["id"]))

    conn.commit()
    conn.close()