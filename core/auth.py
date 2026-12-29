from datetime import date
from werkzeug.security import check_password_hash, generate_password_hash
from core.database import (
    generate_member_id,
    get_db_connection,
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