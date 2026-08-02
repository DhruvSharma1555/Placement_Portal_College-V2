from functools import wraps
from flask import Flask, render_template, request, redirect, session, send_from_directory, abort, flash
from werkzeug.security import generate_password_hash, check_password_hash
from models import create_tables, get_connection
from datetime import datetime
import os
import random
import string
import sqlite3

def generate_student_uid():
    conn = get_connection()
    while True:
        digits = ''.join(random.choices(string.digits, k=6))
        uid = f"S{digits}"
        exists = conn.execute("SELECT id FROM student WHERE student_uid=?", (uid,)).fetchone()
        if not exists:
            conn.close()
            return uid

def generate_company_uid():
    conn = get_connection()
    while True:
        digits = ''.join(random.choices(string.digits, k=6))
        uid = f"C{digits}"
        exists = conn.execute("SELECT id FROM company WHERE company_uid=?", (uid,)).fetchone()
        if not exists:
            conn.close()
            return uid

def generate_drive_uid():
    conn = get_connection()
    while True:
        digits = ''.join(random.choices(string.digits, k=6))
        uid = f"D{digits}"
        exists = conn.execute("SELECT id FROM drive WHERE drive_uid=?", (uid,)).fetchone()
        if not exists:
            conn.close()
            return uid

def generate_application_uid():
    conn = get_connection()
    while True:
        digits = ''.join(random.choices(string.digits, k=6))
        uid = f"A{digits}"
        exists = conn.execute("SELECT id FROM application WHERE application_uid=?", (uid,)).fetchone()
        if not exists:
            conn.close()
            return uid


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "college_placement_portal_secure_key_2026")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB upload limit

create_tables()

UPLOAD_FOLDER = "static/uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)


# ROLE-BASED ACCESS CONTROL DECORATORS

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("role") != "admin":
            return redirect("/")
        return f(*args, **kwargs)
    return decorated_function

def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("role") != "student" or not session.get("user_id"):
            return redirect("/")
        return f(*args, **kwargs)
    return decorated_function

def company_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("role") != "company" or not session.get("user_id"):
            return redirect("/")
        return f(*args, **kwargs)
    return decorated_function


# LOGIN & LOGOUT

@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        role = request.form.get("role")
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        conn = get_connection()
        cur = conn.cursor()

        if role == "admin":
            cur.execute("SELECT * FROM admin WHERE username=?", (email,))
            user = cur.fetchone()
            if user:
                if check_password_hash(user["password"], password) or user["password"] == password:
                    if user["password"] == password:
                        new_hash = generate_password_hash(password)
                        cur.execute("UPDATE admin SET password=? WHERE id=?", (new_hash, user["id"]))
                        conn.commit()
                    conn.close()
                    session["role"] = "admin"
                    return redirect("/admin")

        elif role == "student":
            cur.execute("SELECT * FROM student WHERE email=? AND is_active=1", (email,))
            user = cur.fetchone()
            if user:
                if check_password_hash(user["password"], password) or user["password"] == password:
                    if user["password"] == password:
                        new_hash = generate_password_hash(password)
                        cur.execute("UPDATE student SET password=? WHERE id=?", (new_hash, user["id"]))
                        conn.commit()
                    conn.close()
                    session["role"] = "student"
                    session["user_id"] = user["id"]
                    return redirect("/student")

        elif role == "company":
            cur.execute("""SELECT * FROM company 
                           WHERE email=? 
                           AND approval_status='Approved' 
                           AND is_active=1""", (email,))
            user = cur.fetchone()
            if user:
                if check_password_hash(user["password"], password) or user["password"] == password:
                    if user["password"] == password:
                        new_hash = generate_password_hash(password)
                        cur.execute("UPDATE company SET password=? WHERE id=?", (new_hash, user["id"]))
                        conn.commit()
                    conn.close()
                    session["role"] = "company"
                    session["user_id"] = user["id"]
                    return redirect("/company")

        conn.close()
        return "Invalid Credentials", 401

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ADMIN DASHBOARD

@app.route("/admin")
@admin_required
def admin_dashboard():
    conn = get_connection()
    cur = conn.cursor()

    students = cur.execute("SELECT COUNT(*) FROM student").fetchone()[0]
    companies = cur.execute("SELECT COUNT(*) FROM company").fetchone()[0]
    drives = cur.execute("SELECT COUNT(*) FROM drive").fetchone()[0]
    applications = cur.execute("SELECT COUNT(*) FROM application").fetchone()[0]
    conn.close()

    return render_template("admin_dashboard.html",
                           students=students,
                           companies=companies,
                           drives=drives,
                           applications=applications)


@app.route("/admin/companies")
@admin_required
def admin_companies():
    search = request.args.get("search")
    conn = get_connection()

    if search:
        companies = conn.execute("""
        SELECT *
        FROM company
        WHERE company_name LIKE ?
        """, ('%' + search + '%',)).fetchall()
    else:
        companies = conn.execute("""
        SELECT *
        FROM company
        """).fetchall()

    conn.close()

    return render_template(
        "admin_companies.html",
        companies=companies
    )

@app.route("/admin/approve_company/<int:id>")
@admin_required
def approve_company(id):
    conn = get_connection()
    conn.execute("UPDATE company SET approval_status='Approved' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/admin/companies")


@app.route("/admin/reject_company/<int:id>")
@admin_required
def reject_company(id):
    conn = get_connection()
    conn.execute("UPDATE company SET approval_status='Rejected' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/admin/companies")

@app.route("/admin/drives")
@admin_required
def admin_drives():
    conn = get_connection()

    drives = conn.execute("""
    SELECT
        drive.*,
        company.company_name
    FROM drive
    JOIN company
    ON company.id = drive.company_id
    ORDER BY drive.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin_drives.html",
        drives=drives
    )

@app.route("/admin/drive_details/<int:drive_id>")
@admin_required
def admin_drive_details(drive_id):
    conn = get_connection()

    drive = conn.execute("""
    SELECT
        drive.*,
        company.company_name
    FROM drive
    JOIN company
    ON company.id = drive.company_id
    WHERE drive.id = ?
    """, (drive_id,)).fetchone()

    conn.close()

    return render_template(
        "admin_drive_details.html",
        drive=drive
    )

@app.route("/admin/students")
@admin_required
def admin_students():
    search = request.args.get("search")
    conn = get_connection()

    if search:
        students = conn.execute("""
        SELECT * FROM student
        WHERE name LIKE ?
        OR student_uid LIKE ?
        OR phone LIKE ?
        """, ('%' + search + '%', '%' + search + '%', '%' + search + '%')).fetchall()
    else:
        students = conn.execute("""
        SELECT * FROM student
        """).fetchall()

    conn.close()

    return render_template(
        "admin_students.html",
        students=students
    )

@app.route("/admin/applications")
@admin_required
def admin_applications():
    conn = get_connection()

    applications = conn.execute("""
    SELECT
        application.application_uid,
        application.applied_on,
        application.status,
        drive.drive_uid,
        drive.job_title,
        drive.status AS drive_status,
        drive.is_deleted,
        student.student_uid,
        student.name,
        company.company_name
    FROM application
    LEFT JOIN drive
    ON drive.id = application.drive_id
    LEFT JOIN student
    ON student.id = application.student_id
    LEFT JOIN company
    ON company.id = drive.company_id
    ORDER BY application.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin_applications.html",
        applications=applications
    )


@app.route("/admin/approve_drive/<int:drive_id>")
@admin_required
def approve_drive(drive_id):
    conn = get_connection()
    conn.execute("""
    UPDATE drive
    SET status='Approved'
    WHERE id=? AND is_deleted=0
    """, (drive_id,))
    conn.commit()
    conn.close()

    return redirect("/admin/drives")

@app.route("/admin/reject_drive/<int:drive_id>")
@admin_required
def reject_drive(drive_id):
    conn = get_connection()
    conn.execute("""
    UPDATE drive
    SET status='Rejected'
    WHERE id=? AND is_deleted=0
    """, (drive_id,))
    conn.commit()
    conn.close()

    return redirect("/admin/drives")

@app.route("/admin/activate_student/<int:id>")
@admin_required
def activate_student(id):
    conn = get_connection()
    conn.execute("UPDATE student SET is_active = 1 WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/admin/students")

@app.route("/admin/blacklist_student/<int:id>")
@admin_required
def blacklist_student(id):
    conn = get_connection()
    conn.execute("UPDATE student SET is_active = 0 WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/admin/students")

@app.route("/admin/blacklist_company/<int:company_id>")
@admin_required
def blacklist_company(company_id):
    conn = get_connection()
    conn.execute("""
    UPDATE company
    SET is_active=0
    WHERE id=?
    """, (company_id,))
    conn.commit()
    conn.close()

    return redirect("/admin/companies")

@app.route("/admin/activate_company/<int:company_id>")
@admin_required
def activate_company(company_id):
    conn = get_connection()
    conn.execute("""
    UPDATE company
    SET is_active=1
    WHERE id=?
    """, (company_id,))
    conn.commit()
    conn.close()

    return redirect("/admin/companies")

@app.route("/admin/company/<int:company_id>")
@admin_required
def admin_company_details(company_id):
    conn = get_connection()

    company = conn.execute(
        "SELECT * FROM company WHERE id=?",
        (company_id,)
    ).fetchone()

    drives = conn.execute(
        "SELECT * FROM drive WHERE company_id=?",
        (company_id,)
    ).fetchall()

    conn.close()

    return render_template(
        "admin_company_details.html",
        company=company,
        drives=drives
    )

@app.route("/admin/student/<int:student_id>")
@admin_required
def admin_student_details(student_id):
    conn = get_connection()

    student = conn.execute(
        "SELECT * FROM student WHERE id=?",
        (student_id,)
    ).fetchone()

    applications = conn.execute("""
    SELECT application.application_uid,
           drive.drive_uid,
           drive.job_title,
           application.status,
           application.applied_on
    FROM application
    JOIN drive ON drive.id = application.drive_id
    WHERE application.student_id=?
    """, (student_id,)).fetchall()

    conn.close()

    return render_template(
        "admin_student_details.html",
        student=student,
        applications=applications
    )


# COMPANY DASHBOARD & ACTIONS

@app.route("/register_company", methods=["GET","POST"])
def register_company():
    if request.method == "POST":
        company_name = request.form.get("company_name", "").strip()
        hr_contact = request.form.get("hr_contact", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        website = request.form.get("website", "").strip()
        description = request.form.get("description", "").strip()

        if not email or not password or not company_name:
            return "Please fill all required fields", 400

        hashed_password = generate_password_hash(password)
        company_uid = generate_company_uid()

        conn = get_connection()
        try:
            conn.execute("""
            INSERT INTO company(company_uid,company_name,hr_contact,email,password,website,description)
            VALUES(?,?,?,?,?,?,?)
            """, (company_uid, company_name, hr_contact, email, hashed_password, website, description))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            return "A company with this email already exists.", 400
        finally:
            conn.close()

        return redirect("/")

    return render_template("register_company.html")


@app.route("/company")
@company_required
def company_dashboard():
    company_id = session["user_id"]
    conn = get_connection()

    company = conn.execute("""
    SELECT company_uid, company_name, email, website, hr_contact
    FROM company
    WHERE id=? AND is_active=1 AND approval_status='Approved'
    """, (company_id,)).fetchone()

    if not company:
        conn.close()
        session.clear()
        return redirect("/")

    drives = conn.execute("""
    SELECT drive.*,
    (SELECT COUNT(*) FROM application
     WHERE application.drive_id = drive.id) AS applicants
    FROM drive
    WHERE company_id=? AND is_deleted=0
    ORDER BY id DESC
    """, (company_id,)).fetchall()

    deleted_drives = conn.execute("""
    SELECT *
    FROM drive
    WHERE company_id=? AND is_deleted=1
    ORDER BY id DESC
    """, (company_id,)).fetchall()

    conn.close()

    return render_template(
        "company_dashboard.html",
        company=company,
        drives=drives,
        deleted_drives=deleted_drives
    )

@app.route("/create_drive", methods=["GET","POST"])
@company_required
def create_drive():
    company_id = session["user_id"]
    conn = get_connection()
    company = conn.execute("SELECT approval_status, is_active FROM company WHERE id=?", (company_id,)).fetchone()
    if not company or company["approval_status"] != "Approved" or company["is_active"] != 1:
        conn.close()
        session.clear()
        return redirect("/")

    if request.method == "POST":
        job = request.form.get("job", "").strip()
        desc = request.form.get("desc", "").strip()
        elig = request.form.get("elig", "").strip()
        deadline = request.form.get("deadline", "").strip()

        drive_uid = generate_drive_uid()
        conn.execute("""
        INSERT INTO drive
        (drive_uid,company_id,job_title,job_description,eligibility,deadline)
        VALUES (?,?,?,?,?,?)
        """, (drive_uid, company_id, job, desc, elig, deadline))
        conn.commit()
        conn.close()
        return redirect("/company")

    conn.close()
    return render_template("create_drive.html")


@app.route("/company/edit_drive/<int:id>", methods=["GET","POST"])
@company_required
def edit_drive(id):
    company_id = session["user_id"]
    conn = get_connection()

    drive = conn.execute("SELECT * FROM drive WHERE id=? AND company_id=?", (id, company_id)).fetchone()
    if not drive:
        conn.close()
        return redirect("/company")

    if request.method == "POST":
        job = request.form.get("job_title", "").strip()
        desc = request.form.get("job_description", "").strip()
        elig = request.form.get("eligibility", "").strip()
        deadline = request.form.get("deadline", "").strip()

        conn.execute("""
        UPDATE drive
        SET job_title=?, job_description=?, eligibility=?, deadline=?
        WHERE id=? AND company_id=?
        """, (job, desc, elig, deadline, id, company_id))

        conn.commit()
        conn.close()
        return redirect("/company")

    conn.close()
    return render_template("edit_drive.html", drive=drive)


@app.route("/company/delete_drive/<int:drive_id>")
@company_required
def delete_drive(drive_id):
    company_id = session["user_id"]
    conn = get_connection()
    conn.execute("UPDATE drive SET is_deleted=1 WHERE id=? AND company_id=?", (drive_id, company_id))
    conn.commit()
    conn.close()
    return redirect("/company")


@app.route("/company/close_drive/<int:id>")
@company_required
def close_drive(id):
    company_id = session["user_id"]
    conn = get_connection()
    conn.execute("UPDATE drive SET status='Closed' WHERE id=? AND company_id=?", (id, company_id))
    conn.commit()
    conn.close()
    return redirect("/company")


@app.route("/company/deleted_drives")
@company_required
def company_deleted_drives():
    company_id = session["user_id"]
    conn = get_connection()

    drives = conn.execute("""
    SELECT *
    FROM drive
    WHERE company_id=? AND is_deleted=1
    """, (company_id,)).fetchall()

    conn.close()

    return render_template(
        "company_deleted_drives.html",
        drives=drives
    )

@app.route("/company/edit_profile", methods=["GET","POST"])
@company_required
def company_edit_profile():
    company_id = session["user_id"]
    conn = get_connection()

    if request.method == "POST":
        name = request.form.get("company_name", "").strip()
        hr = request.form.get("hr_contact", "").strip()
        website = request.form.get("website", "").strip()

        conn.execute("""
        UPDATE company
        SET company_name=?, hr_contact=?, website=?
        WHERE id=?
        """, (name, hr, website, company_id))

        conn.commit()
        conn.close()
        return redirect("/company")

    company = conn.execute("SELECT * FROM company WHERE id=?", (company_id,)).fetchone()
    conn.close()

    return render_template("company_edit_profile.html", company=company)

@app.route("/company/applications/<int:drive_id>")
@company_required
def company_applications(drive_id):
    company_id = session["user_id"]
    conn = get_connection()

    drive = conn.execute("SELECT id FROM drive WHERE id=? AND company_id=?", (drive_id, company_id)).fetchone()
    if not drive:
        conn.close()
        return redirect("/company")

    applications = conn.execute("""
    SELECT 
        application.id,
        application.application_uid,
        student.name,
        student.email,
        student.resume,
        application.status
    FROM application
    JOIN student ON student.id = application.student_id
    WHERE application.drive_id=?
    """, (drive_id,)).fetchall()

    conn.close()

    return render_template(
        "company_applications.html",
        applications=applications,
        drive_id=drive_id
    )


@app.route("/company/shortlist/<int:application_id>")
@company_required
def shortlist_student(application_id):
    company_id = session["user_id"]
    conn = get_connection()

    conn.execute("""
    UPDATE application
    SET status='Shortlisted'
    WHERE id IN (
        SELECT app.id FROM application app
        JOIN drive d ON d.id = app.drive_id
        WHERE app.id=? AND d.company_id=?
    )
    """, (application_id, company_id))

    conn.commit()
    conn.close()

    referrer = request.referrer or "/company"
    return redirect(referrer)

@app.route("/company/select/<int:application_id>")
@company_required
def select_student(application_id):
    company_id = session["user_id"]
    conn = get_connection()

    conn.execute("""
    UPDATE application
    SET status='Selected'
    WHERE id IN (
        SELECT app.id FROM application app
        JOIN drive d ON d.id = app.drive_id
        WHERE app.id=? AND d.company_id=?
    )
    """, (application_id, company_id))

    conn.commit()
    conn.close()

    referrer = request.referrer or "/company"
    return redirect(referrer)

@app.route("/company/reject/<int:application_id>")
@company_required
def reject_student(application_id):
    company_id = session["user_id"]
    conn = get_connection()

    conn.execute("""
    UPDATE application
    SET status='Rejected'
    WHERE id IN (
        SELECT app.id FROM application app
        JOIN drive d ON d.id = app.drive_id
        WHERE app.id=? AND d.company_id=?
    )
    """, (application_id, company_id))

    conn.commit()
    conn.close()

    referrer = request.referrer or "/company"
    return redirect(referrer)


# STUDENT DASHBOARD & ACTIONS

@app.route("/register_student", methods=["GET","POST"])
def register_student():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()

        if not email or not password or not name:
            return "Please fill all required fields", 400

        hashed_password = generate_password_hash(password)
        student_uid = generate_student_uid()

        conn = get_connection()
        try:
            conn.execute("""
            INSERT INTO student (student_uid,name,email,password,phone)
            VALUES (?,?,?,?,?)
            """, (student_uid, name, email, hashed_password, phone))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            return "A student with this email already exists.", 400
        finally:
            conn.close()

        return redirect("/")

    return render_template("register_student.html")


@app.route("/student")
@student_required
def student_dashboard():
    student_id = session["user_id"]
    conn = get_connection()

    student = conn.execute(
        "SELECT id, student_uid, name, email, phone, resume, is_active FROM student WHERE id=?",
        (student_id,)
    ).fetchone()

    if not student or student["is_active"] != 1:
        conn.close()
        session.clear()
        return redirect("/")

    drives = conn.execute("""
    SELECT 
        drive.id,
        drive.drive_uid,
        drive.job_title,
        drive.eligibility,
        drive.deadline,
        drive.status,
        company.company_name,
        application.id AS applied
    FROM drive
    JOIN company ON company.id = drive.company_id
    LEFT JOIN application 
        ON application.drive_id = drive.id 
        AND application.student_id = ?
    WHERE drive.status='Approved'
    AND drive.is_deleted = 0 AND company.is_active=1
    """, (student_id,)).fetchall()

    applications = conn.execute("""
    SELECT 
        application.application_uid,
        company.company_name,
        drive.job_title,
        application.status,
        application.applied_on
    FROM application
    JOIN drive ON drive.id = application.drive_id
    JOIN company on company.id=drive.company_id
    WHERE application.student_id=? AND company.is_active=1 AND drive.is_deleted=0
    ORDER BY application.id DESC
    """, (student_id,)).fetchall()

    history = conn.execute("""
    SELECT 
        application.application_uid,
        drive.drive_uid,
        company.company_name,
        drive.job_title,
        application.applied_on,
        company.is_active,
        drive.status
    FROM application
    JOIN drive ON drive.id = application.drive_id
    JOIN company ON company.id = drive.company_id
    WHERE application.student_id=? 
    AND application.status='Selected'
    """, (student_id,)).fetchall()

    conn.close()

    return render_template(
        "student_dashboard.html",
        student=student,
        drives=drives,
        applications=applications,
        history=history
    )

@app.route("/apply/<drive_uid>")
@student_required
def apply_drive(drive_uid):
    student_id = session["user_id"]
    conn = get_connection()

    student = conn.execute("SELECT is_active, resume FROM student WHERE id=?", (student_id,)).fetchone()
    if not student or student["is_active"] != 1:
        conn.close()
        session.clear()
        return redirect("/")

    if not student["resume"]:
        conn.close()
        return "You must upload a PDF resume before applying to placement drives.", 400

    drive = conn.execute("""
        SELECT drive.id, drive.deadline, drive.status, drive.is_deleted, company.is_active AS company_active
        FROM drive
        JOIN company ON company.id = drive.company_id
        WHERE drive.drive_uid=?
    """, (drive_uid,)).fetchone()

    if not drive:
        conn.close()
        return "Placement drive not found.", 404

    if drive["status"] != "Approved" or drive["is_deleted"] == 1 or drive["company_active"] != 1:
        conn.close()
        return "This placement drive is no longer accepting applications.", 400

    if drive["deadline"]:
        today_str = datetime.now().strftime("%Y-%m-%d")
        if today_str > drive["deadline"]:
            conn.close()
            return "The deadline to apply for this drive has passed.", 400

    existing = conn.execute("""
    SELECT * FROM application
    WHERE student_id=? AND drive_id=?
    """, (student_id, drive["id"])).fetchone()

    if existing:
        conn.close()
        return redirect("/student")

    application_uid = generate_application_uid()
    today = datetime.now().strftime("%Y-%m-%d")

    try:
        conn.execute("""
        INSERT INTO application(application_uid,student_id,drive_id,status,applied_on)
        VALUES(?,?,?,?,?)
        """, (application_uid, student_id, drive["id"], "Applied", today))
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    finally:
        conn.close()

    return redirect("/student")

@app.route("/student/edit_profile", methods=["GET", "POST"])
@student_required
def edit_profile():
    student_id = session["user_id"]
    conn = get_connection()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()

        conn.execute("""
        UPDATE student
        SET name=?, email=?, phone=?
        WHERE id=?
        """, (name, email, phone, student_id))

        conn.commit()
        conn.close()
        return redirect("/student")

    student = conn.execute("SELECT * FROM student WHERE id=?", (student_id,)).fetchone()
    conn.close()

    return render_template(
        "edit_profile.html",
        student=student
    )

@app.route("/upload_resume", methods=["POST"])
@student_required
def upload_resume():
    file = request.files.get("resume")
    if not file or file.filename == "":
        return redirect("/student")

    if not file.filename.lower().endswith(".pdf"):
        return "Only PDF resumes allowed", 400

    student_id = session["user_id"]
    conn = get_connection()

    student = conn.execute("SELECT student_uid FROM student WHERE id=?", (student_id,)).fetchone()
    if not student:
        conn.close()
        return redirect("/")

    student_uid = student["student_uid"]
    filename = f"Resume_{student_uid}.pdf"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)

    file.save(filepath)

    conn.execute("UPDATE student SET resume=? WHERE id=?", (filename, student_id))
    conn.commit()
    conn.close()

    return redirect("/student")

    
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    role = session.get("role")
    user_id = session.get("user_id")

    if not role:
        return redirect("/")

    if role == "admin":
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    conn = get_connection()
    if role == "student":
        student = conn.execute("SELECT resume FROM student WHERE id=?", (user_id,)).fetchone()
        conn.close()
        if student and student["resume"] == filename:
            return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    elif role == "company":
        app_record = conn.execute("""
            SELECT app.id FROM application app
            JOIN student s ON s.id = app.student_id
            JOIN drive d ON d.id = app.drive_id
            WHERE s.resume=? AND d.company_id=?
        """, (filename, user_id)).fetchone()
        conn.close()
        if app_record:
            return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    return "Access Denied: You do not have permission to view this file.", 403

if __name__ == "__main__":
    app.run(debug=True, port=5006)