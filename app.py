from flask import Flask, render_template, request, redirect, url_for, session
import mysql.connector
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "secretkey"

# ================= DATABASE CONNECTION =================

def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="miniproject12345@6789",
        database="miniproject"
    )

# ================= LOGIN =================

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        db = get_db()
        cursor = db.cursor()

        cursor.execute(
            "SELECT username, role FROM login WHERE username=%s AND password=%s",
            (username, password)
        )

        user = cursor.fetchone()

        cursor.close()
        db.close()

        if user:
            session["username"] = user[0]
            session["role"] = user[1]

            if user[1] == "Teacher":
                return redirect(url_for("teacher_dashboard"))
            elif user[1] == "Student":
                return redirect(url_for("student_dashboard"))

        return "Invalid username or password!"

    return render_template("login.html")

# ================= REGISTER =================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]
        confirm = request.form["confirm_password"]
        role = request.form["role"].capitalize()
        name = request.form["name"]

        semester = request.form.get("semester")
        student_department = request.form.get("student_department")
        teacher_department = request.form.get("teacher_department")
        subject = request.form.get("subject")

        if password != confirm:
            return "Passwords do not match!"

        db = get_db()
        cursor = db.cursor()

        cursor.execute("SELECT * FROM login WHERE username=%s", (username,))
        if cursor.fetchone():
            cursor.close()
            db.close()
            return "Username already exists!"

        cursor.execute(
            "INSERT INTO login (username, password, role) VALUES (%s,%s,%s)",
            (username, password, role)
        )

        if role == "Student":
            cursor.execute(
                "INSERT INTO student (username, name, semester, department) VALUES (%s,%s,%s,%s)",
                (username, name, semester, student_department)
            )

        elif role == "Teacher":
            cursor.execute(
                "INSERT INTO teacher (username, name, t_department, subject) VALUES (%s,%s,%s,%s)",
                (username, name, teacher_department, subject)
            )

        db.commit()
        cursor.close()
        db.close()

        return redirect(url_for("login"))

    return render_template("register.html")

# ================= LOGOUT =================

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ================= TEACHER DASHBOARD =================

@app.route("/teacher_dashboard")
def teacher_dashboard():

    if session.get("role") != "Teacher":
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT name FROM teacher WHERE username=%s",
                   (session["username"],))
    teacher = cursor.fetchone()

    # 🔥 Hide expired slots
    cursor.execute("""
        SELECT date, starttime, endtime
        FROM availability
        WHERE teacher_username=%s
        AND (
            date > CURDATE()
            OR (date = CURDATE() AND starttime > CURTIME())
        )
        ORDER BY date, starttime
    """, (session["username"],))
    slots = cursor.fetchall()

    cursor.execute("""
        SELECT a.appointment,
               s.name,
               s.semester,
               s.department,
               a.datee,
               a.timee,
               a.status
        FROM appointment a
        JOIN student s ON a.student_username = s.username
        WHERE a.teacher_username=%s
        ORDER BY a.datee, a.timee
    """, (session["username"],))
    appointments = cursor.fetchall()

    cursor.close()
    db.close()

    start = datetime.strptime("09:00", "%H:%M")
    end = datetime.strptime("16:00", "%H:%M")

    time_slots = []
    while start < end:
        next_time = start + timedelta(minutes=10)
        slot = start.strftime("%H:%M") + "-" + next_time.strftime("%H:%M")
        time_slots.append(slot)
        start = next_time

    return render_template(
        "teacher_dashboard.html",
        teacher_name=teacher[0],
        slots=slots,
        time_slots=time_slots,
        appointments=appointments
    )

# ================= ADD AVAILABILITY =================

@app.route("/add_availability", methods=["POST"])
def add_availability():

    if session.get("role") != "Teacher":
        return redirect(url_for("login"))

    teacher = session["username"]
    date = request.form["date"]
    selected_slots = request.form.getlist("slots")

    # 🔥 Prevent past date
    today = datetime.now().date()
    selected_date = datetime.strptime(date, "%Y-%m-%d").date()

    if selected_date < today:
        return "Cannot add availability for past dates!"

    db = get_db()
    cursor = db.cursor()

    for slot in selected_slots:
        start_time, end_time = slot.split("-")

        cursor.execute(
            "INSERT INTO availability (teacher_username, date, starttime, endtime) VALUES (%s,%s,%s,%s)",
            (teacher, date, start_time, end_time)
        )

    db.commit()
    cursor.close()
    db.close()

    return redirect(url_for("teacher_dashboard"))

# ================= DELETE SLOT =================

@app.route("/delete_slot/<date>/<starttime>")
def delete_slot(date, starttime):

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "DELETE FROM availability WHERE teacher_username=%s AND date=%s AND starttime=%s",
        (session["username"], date, starttime)
    )

    db.commit()
    cursor.close()
    db.close()

    return redirect(url_for("teacher_dashboard"))

# ================= ACCEPT =================

@app.route("/accept/<int:id>")
def accept(id):

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "UPDATE appointment SET status='Approved' WHERE appointment=%s",
        (id,)
    )

    db.commit()
    cursor.close()
    db.close()

    return redirect(url_for("teacher_dashboard"))

# ================= REJECT =================

@app.route("/reject/<int:id>")
def reject(id):

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "SELECT teacher_username, datee, timee FROM appointment WHERE appointment=%s",
        (id,)
    )
    appt = cursor.fetchone()

    if appt:
        teacher_username, datee, timee = appt
        endtime = (datetime.strptime(str(timee), "%H:%M:%S") + timedelta(minutes=10)).time()

        cursor.execute(
            "INSERT INTO availability (teacher_username, date, starttime, endtime) VALUES (%s,%s,%s,%s)",
            (teacher_username, datee, timee, endtime)
        )

        cursor.execute(
            "UPDATE appointment SET status='Rejected' WHERE appointment=%s",
            (id,)
        )

    db.commit()
    cursor.close()
    db.close()

    return redirect(url_for("teacher_dashboard"))

# ================= STUDENT DASHBOARD =================

@app.route("/student_dashboard")
def student_dashboard():

    if session.get("role") != "Student":
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT name FROM student WHERE username=%s",
                   (session["username"],))
    student = cursor.fetchone()

    cursor.execute("""
        SELECT DISTINCT t.name, t.username
        FROM availability a
        JOIN teacher t ON a.teacher_username = t.username
        WHERE (
            a.date > CURDATE()
            OR (a.date = CURDATE() AND a.starttime > CURTIME())
        )
    """)
    teachers = cursor.fetchall()

    cursor.execute("""
        SELECT a.appointment,
               t.name,
               a.datee,
               a.timee,
               a.status
        FROM appointment a
        JOIN teacher t ON a.teacher_username = t.username
        WHERE a.student_username=%s
        ORDER BY a.datee, a.timee
    """, (session["username"],))
    appointments = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "student_dashboard.html",
        student_name=student[0],
        teachers=teachers,
        appointments=appointments
    )

# ================= VIEW SLOTS =================

@app.route("/view_slots/<teacher_username>")
def view_slots(teacher_username):

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "SELECT name FROM teacher WHERE username=%s",
        (teacher_username,)
    )
    teacher = cursor.fetchone()

    cursor.execute("""
        SELECT date, starttime, endtime
        FROM availability
        WHERE teacher_username=%s
        AND (
            date > CURDATE()
            OR (date = CURDATE() AND starttime > CURTIME())
        )
        ORDER BY date, starttime
    """, (teacher_username,))
    slots = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "view_slots.html",
        teacher_name=teacher[0],
        teacher_username=teacher_username,
        slots=slots
    )

# ================= BOOK SLOT =================
@app.route("/book_slot/<teacher_username>/<date>/<starttime>")
def book_slot(teacher_username, date, starttime):

    if session.get("role") != "Student":
        return redirect(url_for("login"))

    # Strict Python validation
    now = datetime.now()
    booking_datetime = datetime.strptime(
        f"{date} {starttime}",
        "%Y-%m-%d %H:%M:%S"
    )

    if booking_datetime <= now:
        return "Cannot book past time slot!"

    db = get_db()
    cursor = db.cursor()

    #Strict DB validation also
    cursor.execute("""
        SELECT *
        FROM availability
        WHERE teacher_username=%s
        AND date=%s
        AND starttime=%s
        AND (
            date > CURDATE()
            OR (date = CURDATE() AND starttime > CURTIME())
        )
    """, (teacher_username, date, starttime))

    valid_slot = cursor.fetchone()

    if not valid_slot:
        cursor.close()
        db.close()
        return "Slot not available or expired!"

    # Insert appointment
    cursor.execute("""
        INSERT INTO appointment
        (student_username, teacher_username, datee, timee, status)
        VALUES (%s,%s,%s,%s,%s)
    """, (session["username"], teacher_username, date, starttime, "Pending"))

    # Delete slot
    cursor.execute("""
        DELETE FROM availability
        WHERE teacher_username=%s AND date=%s AND starttime=%s
    """, (teacher_username, date, starttime))

    db.commit()
    cursor.close()
    db.close()

    return redirect(url_for("student_dashboard"))

# ================= CANCEL =================

@app.route("/cancel/<int:id>")
def cancel(id):

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "SELECT teacher_username, datee, timee FROM appointment WHERE appointment=%s",
        (id,)
    )
    appt = cursor.fetchone()

    if appt:
        teacher_username, datee, timee = appt
        endtime = (datetime.strptime(str(timee), "%H:%M:%S") + timedelta(minutes=10)).time()

        cursor.execute(
            "INSERT INTO availability (teacher_username, date, starttime, endtime) VALUES (%s,%s,%s,%s)",
            (teacher_username, datee, timee, endtime)
        )

        cursor.execute(
            "DELETE FROM appointment WHERE appointment=%s",
            (id,)
        )

    db.commit()
    cursor.close()
    db.close()

    return redirect(url_for("student_dashboard"))

# ================= RUN =================

if __name__ == "__main__":
    app.run(debug=True)