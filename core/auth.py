from datetime import date
from werkzeug.security import check_password_hash, generate_password_hash
from core.database import (
    generate_member_id,
    get_db_connection,
    get_settings,
    init_db,
    save_settings,
)


def authenticate_user(enteredId, rawPassword):
    cleanedId = enteredId.strip().upper()
    if not cleanedId or not rawPassword:
        return False, None, "Please enter both your ID and password."

    conn = get_db_connection()
    try:
        userRow = conn.execute(
            """
            SELECT memberId, name, passwordHash, role, joinDate
            FROM members
            WHERE memberId = ?
            """,
            (cleanedId,),
        ).fetchone()
    finally:
        conn.close()

    if userRow is None or not check_password_hash(userRow["passwordHash"], rawPassword):
        return False, None, "Invalid ID or password. Please try again."

    userDict = {
        "memberId": userRow["memberId"],
        "name": userRow["name"],
        "role": userRow["role"],
        "joinDate": userRow["joinDate"],
    }
    return True, userDict, ""


def register_member(name, rawPassword, role="member"):
    cleanedName = name.strip()
    if not cleanedName:
        return False, None, "Please enter a full name."
    if len(rawPassword) < 6:
        return False, None, "Password must be at least 6 characters long."

    todayStr = date.today().isoformat()
    passwordHash = generate_password_hash(rawPassword)

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        newMemberId = generate_member_id(cursor, role)
        cursor.execute(
            """
            INSERT INTO members (memberId, name, passwordHash, role, joinDate)
            VALUES (?, ?, ?, ?, ?)
            """,
            (newMemberId, cleanedName, passwordHash, role, todayStr),
        )
        conn.commit()
    finally:
        conn.close()

    userDict = {
        "memberId": newMemberId,
        "name": cleanedName,
        "role": role,
        "joinDate": todayStr,
    }
    return True, userDict, ""


def setup_new_library(
    libraryName,
    currencySymbol,
    loanDaysText,
    maxBorrowLimitText,
    finePerDayText,
    idleTimeoutText,
    librarianName,
    rawPassword,
    confirmPassword,
):
    cleanedLibName = libraryName.strip()
    cleanedOwnerName = librarianName.strip()

    if not cleanedLibName:
        return False, None, "Please enter a name for your library."
    if not cleanedOwnerName:
        return False, None, "Please enter the Head Librarian's name."
    if len(rawPassword) < 6:
        return False, None, "Librarian password must be at least 6 characters long."
    if rawPassword != confirmPassword:
        return False, None, "Passwords do not match."

    try:
        loanDays = int(loanDaysText)
        maxBorrowLimit = int(maxBorrowLimitText)
        finePerDay = float(finePerDayText)
        idleTimeoutSec = int(idleTimeoutText)
    except ValueError:
        return False, None, "Loan days, borrow limit, fine rate, and idle timeout must be valid numbers."

    if loanDays < 1 or maxBorrowLimit < 1:
        return False, None, "Loan days and borrow limit must be at least 1."
    if finePerDay < 0:
        return False, None, "Daily fine rate cannot be negative."
    if idleTimeoutSec < 15:
        return False, None, "Idle timeout must be at least 15 seconds."

    init_db()
    save_settings(
        libraryName=cleanedLibName,
        currencySymbol=currencySymbol or "$",
        loanDays=loanDays,
        renewalDays=7,
        maxRenewals=1,
        maxBorrowLimit=maxBorrowLimit,
        finePerDay=finePerDay,
        idleTimeoutSec=idleTimeoutSec,
        allowSelfSignup=1,
        isDemoMode=0,
    )

    ok, librarianUser, errMsg = register_member(
        cleanedOwnerName,
        rawPassword,
        role="librarian",
    )
    if not ok:
        return False, None, errMsg

    return True, librarianUser, ""


def update_library_settings(
    libraryName,
    currencySymbol,
    loanDaysText,
    renewalDaysText,
    maxRenewalsText,
    maxBorrowLimitText,
    finePerDayText,
    idleTimeoutText,
    allowSelfSignup,
):
    cleanedLibName = libraryName.strip()
    if not cleanedLibName:
        return False, "Library name cannot be empty."

    try:
        loanDays = int(str(loanDaysText).strip())
        renewalDays = int(str(renewalDaysText).strip())
        maxRenewals = int(str(maxRenewalsText).strip())
        maxBorrowLimit = int(str(maxBorrowLimitText).strip())
        finePerDay = float(str(finePerDayText).strip())
        idleTimeoutSec = int(str(idleTimeoutText).strip())
    except ValueError:
        return False, "All numeric policy fields must contain valid numbers."

    if loanDays < 1 or renewalDays < 1 or maxBorrowLimit < 1:
        return False, "Loan days, renewal days, and max borrow limit must be at least 1."
    if maxRenewals < 0:
        return False, "Max renewals cannot be negative."
    if finePerDay < 0:
        return False, "Daily fine rate cannot be negative."
    if idleTimeoutSec < 15:
        return False, "Idle auto-logout must be at least 15 seconds."

    existing = get_settings()
    save_settings(
        libraryName=cleanedLibName,
        currencySymbol=currencySymbol or "$",
        loanDays=loanDays,
        renewalDays=renewalDays,
        maxRenewals=maxRenewals,
        maxBorrowLimit=maxBorrowLimit,
        finePerDay=finePerDay,
        idleTimeoutSec=idleTimeoutSec,
        allowSelfSignup=1 if allowSelfSignup else 0,
        isDemoMode=existing.get("isDemoMode", 0),
    )
    return True, "Library settings updated."


def get_all_members(searchQuery="", roleFilter="All"):
    todayStr = date.today().isoformat()
    sql = """
        SELECT
            m.memberId,
            m.name,
            m.role,
            m.joinDate,
            (
                SELECT COUNT(*)
                FROM borrow_history bh
                WHERE bh.memberId = m.memberId AND bh.returnDate IS NULL
            ) AS activeLoans,
            (
                SELECT COUNT(*)
                FROM borrow_history bh
                WHERE bh.memberId = m.memberId AND bh.returnDate IS NULL AND bh.dueDate < ?
            ) AS overdueLoans,
            (
                SELECT COALESCE(SUM(bh.fineAmount), 0.0)
                FROM borrow_history bh
                WHERE bh.memberId = m.memberId AND bh.fineAmount > 0 AND bh.finePaid = 0
            ) AS unpaidFines,
            (
                SELECT COUNT(*)
                FROM reservations r
                WHERE r.memberId = m.memberId AND r.status = 'active'
            ) AS activeHolds
        FROM members m
        WHERE 1 = 1
    """
    params = [todayStr]

    if roleFilter == "Member":
        sql += " AND m.role = 'member'"
    elif roleFilter == "Librarian":
        sql += " AND m.role = 'librarian'"

    cleaned = searchQuery.strip()
    if cleaned:
        likePattern = f"%{cleaned}%"
        sql += " AND (m.memberId LIKE ? OR m.name LIKE ?)"
        params.extend([likePattern, likePattern])

    sql += " ORDER BY m.role ASC, m.memberId ASC"

    conn = get_db_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    return [dict(row) for row in rows]