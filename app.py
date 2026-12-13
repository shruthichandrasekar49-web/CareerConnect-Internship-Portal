from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash
import hmac
import os
from dotenv import load_dotenv

# LOAD ENVIRONMENT VARIABLES
load_dotenv()

# SECURITY SETTINGS
SECRET_KEY = os.getenv("SECRET_KEY")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME", "careerconnect_db")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

# CHECK REQUIRED SETTINGS
required_settings = {
    "SECRET_KEY": SECRET_KEY,
    "DB_PASSWORD": DB_PASSWORD,
    "ADMIN_USERNAME": ADMIN_USERNAME,
    "ADMIN_PASSWORD": ADMIN_PASSWORD
}

missing_settings = [
    key for key, value in required_settings.items()
    if not value
]

if missing_settings:
    raise RuntimeError(
        "Missing environment settings: "
        + ", ".join(missing_settings)
        + ". Please check your .env file."
    )

app = Flask(__name__)
app.secret_key = SECRET_KEY


# DATABASE SETTINGS
db = mysql.connector.connect(
    host=DB_HOST,
    port=DB_PORT,
    user=DB_USER,
    password=DB_PASSWORD,
    database=DB_NAME
)


def get_cursor(dictionary=False):
    """Reconnect to MySQL and use buffered cursors."""
    db.ping(reconnect=True, attempts=3, delay=2)

    return db.cursor(
        dictionary=dictionary,
        buffered=True
    )


if db.is_connected():
    print("MySQL Database Connected Successfully!")


# ADMIN LOGIN CHECK
def is_admin_logged_in():
    return session.get("admin_logged_in") is True


# HOME
@app.route("/")
def home():
    return render_template("index.html")


# STUDENT REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password or not confirm_password:
            flash("Please fill all the fields!")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match!")
            return redirect(url_for("register"))

        cursor = None

        try:
            cursor = get_cursor()

            cursor.execute(
                "SELECT id FROM students WHERE email = %s",
                (email,)
            )

            if cursor.fetchone():
                flash("This email is already registered!")
                return redirect(url_for("register"))

            hashed_password = generate_password_hash(password)

            cursor.execute(
                """INSERT INTO students
                (full_name, email, password)
                VALUES (%s, %s, %s)""",
                (full_name, email, hashed_password)
            )

            db.commit()

            flash("Registration successful! Please login.")
            return redirect(url_for("login"))

        except Error as e:
            db.rollback()
            print("REGISTRATION DATABASE ERROR:", repr(e))
            flash("Registration failed. Please try again.")
            return redirect(url_for("register"))

        finally:
            if cursor:
                cursor.close()

    return render_template("register.html")


# STUDENT LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        cursor = None

        try:
            cursor = get_cursor()

            cursor.execute(
                "SELECT id, full_name, password FROM students WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

        except Error as e:
            print("LOGIN DATABASE ERROR:", repr(e))
            flash("Unable to login right now. Please try again.")
            return redirect(url_for("login"))

        finally:
            if cursor:
                cursor.close()

        if user and check_password_hash(user[2], password):

            session.pop("student_id", None)
            session.pop("student_name", None)
            session.pop("student_email", None)

            session["student_id"] = user[0]
            session["student_name"] = user[1]
            session["student_email"] = email

            flash("Login successful!")

            next_page = request.args.get("next")

            if (
                next_page
                and next_page.startswith("/")
                and not next_page.startswith("//")
            ):
                return redirect(next_page)

            return redirect(url_for("student_dashboard"))

        flash("Invalid email or password!")
        return redirect(url_for("login"))

    return render_template("login.html")


# STUDENT LOGOUT
@app.route("/logout")
def logout():

    session.pop("student_id", None)
    session.pop("student_name", None)
    session.pop("student_email", None)

    flash("Logged out successfully!")

    return redirect(url_for("login"))


# STUDENT DASHBOARD
@app.route("/student_dashboard")
def student_dashboard():

    if "student_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    cursor = None

    try:
        cursor = get_cursor(dictionary=True)

        cursor.execute(
            """SELECT * FROM applications
            WHERE email = %s
            ORDER BY id DESC""",
            (session["student_email"],)
        )

        applications = cursor.fetchall()

    except Error as e:
        print("STUDENT DASHBOARD DATABASE ERROR:", repr(e))
        flash("Unable to load your applications.")
        applications = []

    finally:
        if cursor:
            cursor.close()

    return render_template(
        "student_dashboard.html",
        student_name=session["student_name"],
        applications=applications
    )


# INTERNSHIP LIST
@app.route("/internships")
def internships():

    cursor = None

    try:
        cursor = get_cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM internships ORDER BY id DESC"
        )

        internship_list = cursor.fetchall()

    except Error as e:
        print("INTERNSHIP LIST DATABASE ERROR:", repr(e))
        flash("Unable to load internships.")
        internship_list = []

    finally:
        if cursor:
            cursor.close()

    return render_template(
        "internships.html",
        internships=internship_list
    )


# INTERNSHIP DETAILS
@app.route("/internship/<int:internship_id>")
def internship_details(internship_id):

    cursor = None

    try:
        cursor = get_cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM internships WHERE id = %s",
            (internship_id,)
        )

        internship = cursor.fetchone()

    except Error as e:
        print("INTERNSHIP DETAILS DATABASE ERROR:", repr(e))
        abort(500)

    finally:
        if cursor:
            cursor.close()

    if internship is None:
        abort(404)

    return render_template(
        "internship_details.html",
        internship=internship
    )


# APPLY FOR INTERNSHIP
@app.route("/apply", methods=["GET", "POST"])
def apply():

    if "student_id" not in session:

        flash("Please login before applying!")

        selected_id = request.args.get("internship_id", type=int)

        if request.method == "GET" and selected_id:
            next_url = url_for("apply", internship_id=selected_id)
        else:
            next_url = url_for("apply")

        return redirect(url_for("login", next=next_url))

    cursor = None

    try:
        cursor = get_cursor(dictionary=True)

        if request.method == "GET":

            cursor.execute("SELECT * FROM internships")
            internship_list = cursor.fetchall()

            selected_id = request.args.get("internship_id", type=int)
            selected_internship = None

            if selected_id:
                cursor.execute(
                    "SELECT * FROM internships WHERE id = %s",
                    (selected_id,)
                )
                selected_internship = cursor.fetchone()

            return render_template(
                "apply.html",
                internships=internship_list,
                selected_internship=selected_internship,
                student_name=session["student_name"],
                student_email=session["student_email"]
            )

        fullname = session["student_name"]
        email = session["student_email"]

        phone = request.form.get("phone", "").strip()
        internship = request.form.get("internship", "").strip()
        skills = request.form.get("skills", "").strip()

        if not phone or not internship or not skills:
            flash("Please fill all application details!")
            return redirect(url_for("internships"))

        if not phone.isdigit() or len(phone) != 10:
            flash("Please enter a valid 10-digit phone number!")
            return redirect(url_for("internships"))

        cursor.execute(
            "SELECT id FROM internships WHERE title = %s",
            (internship,)
        )

        internship_exists = cursor.fetchone()

        if not internship_exists:
            flash("Please select a valid internship!")
            return redirect(url_for("internships"))

        cursor.execute(
            """SELECT id FROM applications
            WHERE email = %s AND internship = %s""",
            (email, internship)
        )

        existing_application = cursor.fetchone()

        if existing_application:
            flash("You have already applied for this internship!")
            return redirect(url_for("student_dashboard"))

        cursor.execute(
            """INSERT INTO applications
            (fullname, email, phone, internship, skills)
            VALUES (%s, %s, %s, %s, %s)""",
            (fullname, email, phone, internship, skills)
        )

        db.commit()

        print("APPLICATION SUBMITTED SUCCESSFULLY. ID:", cursor.lastrowid)

        flash("Application submitted successfully!")

        return redirect(url_for("student_dashboard"))

    except Error as e:
        db.rollback()
        print("APPLICATION SUBMISSION DATABASE ERROR:", repr(e))
        flash("Application could not be submitted. Please check the server error.")
        return redirect(url_for("internships"))

    finally:
        if cursor:
            cursor.close()


# ADMIN LOGIN
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():

    if is_admin_logged_in():
        return redirect(url_for("admin"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        username_valid = hmac.compare_digest(username, ADMIN_USERNAME)
        password_valid = hmac.compare_digest(password, ADMIN_PASSWORD)

        if username_valid and password_valid:

            session["admin_logged_in"] = True
            session["admin_username"] = username

            flash("Admin login successful!")
            return redirect(url_for("admin"))

        flash("Invalid admin username or password!")
        return redirect(url_for("admin_login"))

    return render_template("admin_login.html")


# ADMIN LOGOUT
@app.route("/admin_logout")
def admin_logout():

    session.pop("admin_logged_in", None)
    session.pop("admin_username", None)

    flash("Admin logged out successfully!")

    return redirect(url_for("admin_login"))


# UPDATE APPLICATION STATUS
@app.route("/update_status/<int:application_id>", methods=["POST"])
def update_status(application_id):

    if not is_admin_logged_in():
        flash("Please login as admin first!")
        return redirect(url_for("admin_login"))

    status = request.form.get("status", "")

    if status not in ["Pending", "Approved", "Rejected"]:
        return "Invalid status", 400

    cursor = None

    try:
        cursor = get_cursor()

        cursor.execute(
            "UPDATE applications SET status = %s WHERE id = %s",
            (status, application_id)
        )

        db.commit()

        flash("Application status updated successfully!")

    except Error as e:
        db.rollback()
        print("STATUS UPDATE DATABASE ERROR:", repr(e))
        flash("Unable to update application status!")

    finally:
        if cursor:
            cursor.close()

    return redirect(url_for("admin"))


# ADMIN DASHBOARD WITH SEARCH, FILTER AND ANALYTICS
@app.route("/admin")
def admin():

    if not is_admin_logged_in():
        flash("Please login as admin first!")
        return redirect(url_for("admin_login"))

    cursor = None

    search = request.args.get("search", "").strip()
    selected_status = request.args.get("selected_status", "").strip()
    selected_internship = request.args.get("selected_internship", "").strip()

    try:
        cursor = get_cursor(dictionary=True)

        conditions = []
        values = []

        if search:
            conditions.append(
                "(fullname LIKE %s OR email LIKE %s OR internship LIKE %s)"
            )
            search_value = f"%{search}%"
            values.extend([
                search_value,
                search_value,
                search_value
            ])

        if selected_status in ["Pending", "Approved", "Rejected"]:
            conditions.append("status = %s")
            values.append(selected_status)
        else:
            selected_status = ""

        if selected_internship:
            conditions.append("internship = %s")
            values.append(selected_internship)

        where_clause = ""

        if conditions:
            where_clause = " WHERE " + " AND ".join(conditions)

        cursor.execute(
            "SELECT * FROM applications"
            + where_clause
            + " ORDER BY id DESC",
            tuple(values)
        )

        applications = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                COUNT(*) AS total,

                COALESCE(SUM(
                    CASE WHEN status = 'Pending' THEN 1 ELSE 0 END
                ), 0) AS pending,

                COALESCE(SUM(
                    CASE WHEN status = 'Approved' THEN 1 ELSE 0 END
                ), 0) AS approved,

                COALESCE(SUM(
                    CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END
                ), 0) AS rejected

            FROM applications
            """
        )

        analytics = cursor.fetchone()

        cursor.execute(
            """
            SELECT DISTINCT internship
            FROM applications
            WHERE internship IS NOT NULL
            AND internship != ''
            ORDER BY internship
            """
        )

        internship_rows = cursor.fetchall()

        internship_options = [
            row["internship"] for row in internship_rows
        ]

    except Error as e:
        print("ADMIN DASHBOARD DATABASE ERROR:", repr(e))
        flash("Unable to load admin dashboard.")

        applications = []

        analytics = {
            "total": 0,
            "pending": 0,
            "approved": 0,
            "rejected": 0
        }

        internship_options = []

    finally:
        if cursor:
            cursor.close()

    return render_template(
        "admin.html",
        applications=applications,
        analytics=analytics,
        search=search,
        selected_status=selected_status,
        selected_internship=selected_internship,
        internship_options=internship_options
    )


if __name__ == "__main__":
    app.run(
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true"
    )
