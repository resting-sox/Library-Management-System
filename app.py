from datetime import date
from functools import wraps
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
import config
from database import generate_member_id, get_db_connection, init_db

app = Flask(__name__)
app.secret_key = config.secretKey

init_db()


def login_required(viewFunc):
    @wraps(viewFunc)
    def wrapped_view(*args, **kwargs):
        if "memberId" not in session:
            flash("Please log in to view that page.", "error")
            return redirect(url_for("login"))
        return viewFunc(*args, **kwargs)
    return wrapped_view


def librarian_required(viewFunc):
    @wraps(viewFunc)
    def wrapped_view(*args, **kwargs):
        if "memberId" not in session:
            flash("Please log in with a librarian account to continue.", "error")
            return redirect(url_for("login"))
        if session.get("role") != "librarian":
            flash("Access denied: Librarian permissions are required.", "error")
            return redirect(url_for("home"))
        return viewFunc(*args, **kwargs)
    return wrapped_view


@app.context_processor
def inject_user():
    currentUser = None
    if "memberId" in session:
        currentUser = {
            "memberId": session["memberId"],
            "name": session["name"],
            "role": session["role"],
        }
    return {
        "currentUser": currentUser,
        "loanDays": config.loanDays,
        "maxBorrowLimit": config.maxBorrowLimit,
        "finePerDay": config.finePerDay,
    }


@app.route("/")
def home():
    todayStr = date.today().isoformat()
    conn = get_db_connection()
    try:
        totalBooks = conn.execute("SELECT COUNT(*) AS count FROM books").fetchone()["count"]
        availableBooks = conn.execute(
            "SELECT COUNT(*) AS count FROM books WHERE isBorrowed = 0"
        ).fetchone()["count"]
        borrowedBooks = totalBooks - availableBooks
        totalMembers = conn.execute(
            "SELECT COUNT(*) AS count FROM members WHERE role = 'member'"
        ).fetchone()["count"]
        overdueCount = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM borrow_history
            WHERE returnDate IS NULL AND dueDate < ?
            """,
            (todayStr,)
        ).fetchone()["count"]
    finally:
        conn.close()

    return render_template(
        "home.html",
        totalBooks=totalBooks,
        availableBooks=availableBooks,
        borrowedBooks=borrowedBooks,
        totalMembers=totalMembers,
        overdueCount=overdueCount,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if "memberId" in session:
        return redirect(url_for("home"))

    enteredId = ""
    if request.method == "POST":
        enteredId = request.form.get("memberId", "").strip().upper()
        rawPassword = request.form.get("password", "")

        if not enteredId or not rawPassword:
            flash("Please enter both your ID and password.", "error")
            return render_template("login.html", enteredId=enteredId)

        conn = get_db_connection()
        try:
            userRow = conn.execute(
                """
                SELECT memberId, name, passwordHash, role
                FROM members
                WHERE memberId = ?
                """,
                (enteredId,)
            ).fetchone()
        finally:
            conn.close()

        if userRow is None or not check_password_hash(userRow["passwordHash"], rawPassword):
            flash("Invalid ID or password. Please try again.", "error")
            return render_template("login.html", enteredId=enteredId)

        session.clear()
        session["memberId"] = userRow["memberId"]
        session["name"] = userRow["name"]
        session["role"] = userRow["role"]

        flash(f"Welcome back, {userRow['name']}!", "success")
        if userRow["role"] == "librarian":
            return redirect(url_for("librarian_hub"))
        return redirect(url_for("home"))

    return render_template("login.html", enteredId=enteredId)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "memberId" in session:
        return redirect(url_for("home"))

    enteredName = ""
    if request.method == "POST":
        enteredName = request.form.get("name", "").strip()
        rawPassword = request.form.get("password", "")
        confirmPassword = request.form.get("confirmPassword", "")

        if not enteredName:
            flash("Please enter your full name.", "error")
            return render_template("signup.html", enteredName=enteredName)

        if len(rawPassword) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("signup.html", enteredName=enteredName)

        if rawPassword != confirmPassword:
            flash("Passwords do not match.", "error")
            return render_template("signup.html", enteredName=enteredName)

        todayStr = date.today().isoformat()
        passwordHash = generate_password_hash(rawPassword)

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            newMemberId = generate_member_id(cursor, "member")
            cursor.execute(
                """
                INSERT INTO members (memberId, name, passwordHash, role, joinDate)
                VALUES (?, ?, ?, 'member', ?)
                """,
                (newMemberId, enteredName, passwordHash, todayStr)
            )
            conn.commit()
        finally:
            conn.close()

        session.clear()
        session["memberId"] = newMemberId
        session["name"] = enteredName
        session["role"] = "member"

        flash(
            f"Account created! Your Member ID is {newMemberId}. Save it for future logins.",
            "success"
        )
        return redirect(url_for("account"))

    return render_template("signup.html", enteredName=enteredName)


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/account")
@login_required
def account():
    conn = get_db_connection()
    try:
        memberRow = conn.execute(
            """
            SELECT memberId, name, role, joinDate
            FROM members
            WHERE memberId = ?
            """,
            (session["memberId"],)
        ).fetchone()
    finally:
        conn.close()

    if memberRow is None:
        session.clear()
        flash("Account not found. Please log in again.", "error")
        return redirect(url_for("login"))

    return render_template("account.html", member=memberRow)


@app.route("/librarian")
@librarian_required
def librarian_hub():
    todayStr = date.today().isoformat()
    conn = get_db_connection()
    try:
        totalBooks = conn.execute("SELECT COUNT(*) AS count FROM books").fetchone()["count"]
        borrowedBooks = conn.execute(
            "SELECT COUNT(*) AS count FROM books WHERE isBorrowed = 1"
        ).fetchone()["count"]
        overdueCount = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM borrow_history
            WHERE returnDate IS NULL AND dueDate < ?
            """,
            (todayStr,)
        ).fetchone()["count"]
        totalMembers = conn.execute(
            "SELECT COUNT(*) AS count FROM members WHERE role = 'member'"
        ).fetchone()["count"]
        activeReservations = conn.execute(
            "SELECT COUNT(*) AS count FROM reservations WHERE status = 'active'"
        ).fetchone()["count"]
        unpaidFinesTotal = conn.execute(
            """
            SELECT COALESCE(SUM(fineAmount), 0) AS total
            FROM borrow_history
            WHERE finePaid = 0 AND fineAmount > 0
            """
        ).fetchone()["total"]
    finally:
        conn.close()

    return render_template(
        "librarian.html",
        totalBooks=totalBooks,
        borrowedBooks=borrowedBooks,
        overdueCount=overdueCount,
        totalMembers=totalMembers,
        activeReservations=activeReservations,
        unpaidFinesTotal=unpaidFinesTotal,
    )


if __name__ == "__main__":
    app.run(debug=True)