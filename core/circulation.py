from datetime import date, timedelta
from core.database import get_db_connection, get_settings


def get_member_borrow_eligibility(memberId):
    settings = get_settings()
    todayStr = date.today().isoformat()
    currency = settings["currencySymbol"]
    maxLimit = int(settings["maxBorrowLimit"])

    conn = get_db_connection()
    try:
        activeCount = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM borrow_history
            WHERE memberId = ? AND returnDate IS NULL
            """,
            (memberId,),
        ).fetchone()["count"]

        overdueCount = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM borrow_history
            WHERE memberId = ? AND returnDate IS NULL AND dueDate < ?
            """,
            (memberId, todayStr),
        ).fetchone()["count"]

        unpaidFineTotal = conn.execute(
            """
            SELECT COALESCE(SUM(fineAmount), 0.0) AS total
            FROM borrow_history
            WHERE memberId = ? AND fineAmount > 0 AND finePaid = 0
            """,
            (memberId,),
        ).fetchone()["total"]
    finally:
        conn.close()

    reasons = []
    if overdueCount > 0:
        plural = "book" if overdueCount == 1 else "books"
        reasons.append(f"You have {overdueCount} overdue {plural}. Return overdue items at the desk first.")
    if unpaidFineTotal > 0:
        reasons.append(
            f"You have {currency}{unpaidFineTotal:.2f} in unpaid fines. Settle fines with a librarian first."
        )
    if activeCount >= maxLimit:
        reasons.append(f"Borrow limit reached ({activeCount} of {maxLimit} active books).")

    return {
        "canBorrow": len(reasons) == 0,
        "reasons": reasons,
        "activeCount": activeCount,
        "overdueCount": overdueCount,
        "unpaidFineTotal": float(unpaidFineTotal),
        "maxBorrowLimit": maxLimit,
    }


def borrow_book(bookId, memberId):
    settings = get_settings()
    todayDate = date.today()
    todayStr = todayDate.isoformat()
    dueStr = (todayDate + timedelta(days=int(settings["loanDays"]))).isoformat()

    eligibility = get_member_borrow_eligibility(memberId)
    if not eligibility["canBorrow"]:
        return False, eligibility["reasons"][0], None

    conn = get_db_connection()
    try:
        memberRow = conn.execute(
            "SELECT memberId, name, role FROM members WHERE memberId = ?",
            (memberId,),
        ).fetchone()
        if memberRow is None:
            return False, "Account was not found.", None
        if memberRow["role"] == "librarian":
            return False, "Librarian accounts cannot borrow books. Use a Member ID instead.", None

        bookRow = conn.execute(
            "SELECT bookId, title, isBorrowed FROM books WHERE bookId = ?",
            (bookId,),
        ).fetchone()
        if bookRow is None:
            return False, f"Book {bookId} was not found.", None
        if bookRow["isBorrowed"]:
            return False, f"'{bookRow['title']}' is already checked out.", None

        # Respect active reservation queue if someone else is waiting for this copy
        topHold = conn.execute(
            """
            SELECT r.reservationId, r.memberId, m.name AS memberName
            FROM reservations r
            JOIN members m ON m.memberId = r.memberId
            WHERE r.bookId = ? AND r.status = 'active'
            ORDER BY r.reservedDate ASC, r.reservationId ASC
            LIMIT 1
            """,
            (bookId,),
        ).fetchone()

        if topHold is not None and topHold["memberId"] != memberId:
            return (
                False,
                "This copy is currently on hold for another member in the reservation queue.",
                None,
            )

        cursor = conn.cursor()
        cursor.execute(
            "UPDATE books SET isBorrowed = 1 WHERE bookId = ?",
            (bookId,),
        )
        cursor.execute(
            """
            INSERT INTO borrow_history (
                bookId, memberId, borrowDate, dueDate, returnDate,
                renewalCount, fineAmount, finePaid
            )
            VALUES (?, ?, ?, ?, NULL, 0, 0.0, 0)
            """,
            (bookId, memberId, todayStr, dueStr),
        )

        fulfilledHold = False
        if topHold is not None and topHold["memberId"] == memberId:
            cursor.execute(
                "UPDATE reservations SET status = 'fulfilled' WHERE reservationId = ?",
                (topHold["reservationId"],),
            )
            fulfilledHold = True

        conn.commit()
    finally:
        conn.close()

    loanInfo = {
        "bookId": bookId,
        "title": bookRow["title"],
        "memberId": memberId,
        "borrowDate": todayStr,
        "dueDate": dueStr,
        "fulfilledHold": fulfilledHold,
    }
    msg = f"Checked out '{bookRow['title']}' ({bookId}). Due back on {dueStr}."
    if fulfilledHold:
        msg += " Your reservation hold has been fulfilled."
    return True, msg, loanInfo


def return_book(recordId):
    settings = get_settings()
    todayDate = date.today()
    todayStr = todayDate.isoformat()
    finePerDay = float(settings["finePerDay"])
    currency = settings["currencySymbol"]

    conn = get_db_connection()
    try:
        loanRow = conn.execute(
            """
            SELECT
                bh.recordId, bh.bookId, bh.memberId, bh.dueDate, bh.returnDate,
                b.title, m.name AS memberName
            FROM borrow_history bh
            JOIN books b ON b.bookId = bh.bookId
            JOIN members m ON m.memberId = bh.memberId
            WHERE bh.recordId = ?
            """,
            (recordId,),
        ).fetchone()

        if loanRow is None:
            return False, "Loan record not found.", None
        if loanRow["returnDate"] is not None:
            return False, "This book has already been marked as returned.", None

        dueObj = date.fromisoformat(loanRow["dueDate"])
        lateDays = max(0, (todayDate - dueObj).days)
        fineAmount = round(lateDays * finePerDay, 2)

        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE borrow_history
            SET returnDate = ?, fineAmount = ?, finePaid = 0
            WHERE recordId = ?
            """,
            (todayStr, fineAmount, recordId),
        )
        cursor.execute(
            "UPDATE books SET isBorrowed = 0 WHERE bookId = ?",
            (loanRow["bookId"],),
        )

        # Check if anyone is waiting on this exact copy
        nextHoldRow = conn.execute(
            """
            SELECT r.reservationId, r.memberId, r.reservedDate, m.name AS memberName
            FROM reservations r
            JOIN members m ON m.memberId = r.memberId
            WHERE r.bookId = ? AND r.status = 'active'
            ORDER BY r.reservedDate ASC, r.reservationId ASC
            LIMIT 1
            """,
            (loanRow["bookId"],),
        ).fetchone()

        conn.commit()
    finally:
        conn.close()

    nextHold = dict(nextHoldRow) if nextHoldRow is not None else None
    msg = f"Returned '{loanRow['title']}' ({loanRow['bookId']}) from {loanRow['memberName']}."
    if fineAmount > 0:
        msg += f" Late fine recorded: {currency}{fineAmount:.2f} ({lateDays} day(s) overdue)."

    return (
        True,
        msg,
        {
            "bookId": loanRow["bookId"],
            "title": loanRow["title"],
            "memberId": loanRow["memberId"],
            "memberName": loanRow["memberName"],
            "lateDays": lateDays,
            "fineAmount": fineAmount,
            "nextHold": nextHold,
        },
    )


def renew_loan(recordId):
    settings = get_settings()
    todayStr = date.today().isoformat()
    renewalDays = int(settings["renewalDays"])
    maxRenewals = int(settings["maxRenewals"])

    conn = get_db_connection()
    try:
        loanRow = conn.execute(
            """
            SELECT
                bh.recordId, bh.bookId, bh.dueDate, bh.returnDate, bh.renewalCount,
                b.title, m.name AS memberName
            FROM borrow_history bh
            JOIN books b ON b.bookId = bh.bookId
            JOIN members m ON m.memberId = bh.memberId
            WHERE bh.recordId = ?
            """,
            (recordId,),
        ).fetchone()

        if loanRow is None:
            return False, "Loan record not found."
        if loanRow["returnDate"] is not None:
            return False, "Cannot renew a book that has already been returned."
        if loanRow["dueDate"] < todayStr:
            return False, "Cannot renew an overdue loan. Return the book and settle fines first."
        if loanRow["renewalCount"] >= maxRenewals:
            return False, f"Maximum renewals ({maxRenewals}) already used for this loan."

        holdCount = conn.execute(
            "SELECT COUNT(*) AS count FROM reservations WHERE bookId = ? AND status = 'active'",
            (loanRow["bookId"],),
        ).fetchone()["count"]
        if holdCount > 0:
            return False, "Cannot renew: another member has an active reservation on this book."

        currentDue = date.fromisoformat(loanRow["dueDate"])
        newDueStr = (currentDue + timedelta(days=renewalDays)).isoformat()

        conn.execute(
            """
            UPDATE borrow_history
            SET dueDate = ?, renewalCount = renewalCount + 1
            WHERE recordId = ?
            """,
            (newDueStr, recordId),
        )
        conn.commit()
    finally:
        conn.close()

    return True, f"Renewed '{loanRow['title']}' for {loanRow['memberName']}. New due date: {newDueStr}."


def mark_fine_paid(recordId):
    settings = get_settings()
    currency = settings["currencySymbol"]

    conn = get_db_connection()
    try:
        row = conn.execute(
            """
            SELECT bh.recordId, bh.fineAmount, bh.finePaid, b.title, m.name AS memberName
            FROM borrow_history bh
            JOIN books b ON b.bookId = bh.bookId
            JOIN members m ON m.memberId = bh.memberId
            WHERE bh.recordId = ?
            """,
            (recordId,),
        ).fetchone()

        if row is None:
            return False, "Fine record not found."
        if row["fineAmount"] <= 0:
            return False, "This record has no fine to settle."
        if row["finePaid"]:
            return False, "This fine is already marked as paid."

        conn.execute(
            "UPDATE borrow_history SET finePaid = 1 WHERE recordId = ?",
            (recordId,),
        )
        conn.commit()
    finally:
        conn.close()

    return (
        True,
        f"Marked {currency}{row['fineAmount']:.2f} fine paid for {row['memberName']} ('{row['title']}').",
    )


def get_desk_summary():
    todayStr = date.today().isoformat()
    conn = get_db_connection()
    try:
        activeLoans = conn.execute(
            "SELECT COUNT(*) AS count FROM borrow_history WHERE returnDate IS NULL"
        ).fetchone()["count"]
        overdueLoans = conn.execute(
            "SELECT COUNT(*) AS count FROM borrow_history WHERE returnDate IS NULL AND dueDate < ?",
            (todayStr,),
        ).fetchone()["count"]
        unpaidFinesTotal = conn.execute(
            """
            SELECT COALESCE(SUM(fineAmount), 0.0) AS total
            FROM borrow_history
            WHERE fineAmount > 0 AND finePaid = 0
            """
        ).fetchone()["total"]
        unpaidFinesCount = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM borrow_history
            WHERE fineAmount > 0 AND finePaid = 0
            """
        ).fetchone()["count"]
        activeHolds = conn.execute(
            "SELECT COUNT(*) AS count FROM reservations WHERE status = 'active'"
        ).fetchone()["count"]
    finally:
        conn.close()

    return {
        "activeLoans": activeLoans,
        "overdueLoans": overdueLoans,
        "unpaidFinesTotal": float(unpaidFinesTotal),
        "unpaidFinesCount": unpaidFinesCount,
        "activeHolds": activeHolds,
    }


def get_active_loans(searchQuery="", onlyOverdue=False):
    settings = get_settings()
    todayDate = date.today()
    todayStr = todayDate.isoformat()
    finePerDay = float(settings["finePerDay"])

    sql = """
        SELECT
            bh.recordId,
            bh.bookId,
            b.title,
            b.author,
            bh.memberId,
            m.name AS memberName,
            bh.borrowDate,
            bh.dueDate,
            bh.renewalCount,
            (
                SELECT COUNT(*)
                FROM reservations r
                WHERE r.bookId = bh.bookId AND r.status = 'active'
            ) AS activeHolds
        FROM borrow_history bh
        JOIN books b ON b.bookId = bh.bookId
        JOIN members m ON m.memberId = bh.memberId
        WHERE bh.returnDate IS NULL
    """
    params = []

    if onlyOverdue:
        sql += " AND bh.dueDate < ?"
        params.append(todayStr)

    cleaned = searchQuery.strip()
    if cleaned:
        likePattern = f"%{cleaned}%"
        sql += """
            AND (
                bh.bookId LIKE ?
                OR b.title LIKE ?
                OR bh.memberId LIKE ?
                OR m.name LIKE ?
            )
        """
        params.extend([likePattern, likePattern, likePattern, likePattern])

    sql += " ORDER BY bh.dueDate ASC, bh.recordId ASC"

    conn = get_db_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    result = []
    for row in rows:
        item = dict(row)
        dueObj = date.fromisoformat(item["dueDate"])
        lateDays = max(0, (todayDate - dueObj).days)
        item["isOverdue"] = item["dueDate"] < todayStr
        item["lateDays"] = lateDays
        item["estimatedFine"] = round(lateDays * finePerDay, 2)
        result.append(item)
    return result


def get_unpaid_fines(searchQuery=""):
    sql = """
        SELECT
            bh.recordId,
            bh.bookId,
            b.title,
            bh.memberId,
            m.name AS memberName,
            bh.dueDate,
            bh.returnDate,
            bh.fineAmount
        FROM borrow_history bh
        JOIN books b ON b.bookId = bh.bookId
        JOIN members m ON m.memberId = bh.memberId
        WHERE bh.fineAmount > 0 AND bh.finePaid = 0
    """
    params = []

    cleaned = searchQuery.strip()
    if cleaned:
        likePattern = f"%{cleaned}%"
        sql += """
            AND (
                bh.bookId LIKE ?
                OR b.title LIKE ?
                OR bh.memberId LIKE ?
                OR m.name LIKE ?
            )
        """
        params.extend([likePattern, likePattern, likePattern, likePattern])

    sql += " ORDER BY bh.returnDate DESC, bh.recordId DESC"

    conn = get_db_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    return [dict(row) for row in rows]


def get_recent_history(searchQuery="", limit=50):
    sql = """
        SELECT
            bh.recordId,
            bh.bookId,
            b.title,
            bh.memberId,
            m.name AS memberName,
            bh.borrowDate,
            bh.dueDate,
            bh.returnDate,
            bh.fineAmount,
            bh.finePaid
        FROM borrow_history bh
        JOIN books b ON b.bookId = bh.bookId
        JOIN members m ON m.memberId = bh.memberId
        WHERE bh.returnDate IS NOT NULL
    """
    params = []

    cleaned = searchQuery.strip()
    if cleaned:
        likePattern = f"%{cleaned}%"
        sql += """
            AND (
                bh.bookId LIKE ?
                OR b.title LIKE ?
                OR bh.memberId LIKE ?
                OR m.name LIKE ?
            )
        """
        params.extend([likePattern, likePattern, likePattern, likePattern])

    sql += " ORDER BY bh.returnDate DESC, bh.recordId DESC LIMIT ?"
    params.append(int(limit))

    conn = get_db_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    return [dict(row) for row in rows]

def get_book_reservation_info(bookId, memberId=None):
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """
            SELECT reservationId, memberId, reservedDate
            FROM reservations
            WHERE bookId = ? AND status = 'active'
            ORDER BY reservedDate ASC, reservationId ASC
            """,
            (bookId,),
        ).fetchall()

        activeCount = len(rows)
        firstMemberId = rows[0]["memberId"] if rows else None
        userReservation = None
        userPosition = None

        if memberId:
            for idx, row in enumerate(rows, start=1):
                if row["memberId"] == memberId:
                    userReservation = dict(row)
                    userPosition = idx
                    break

            holdingRow = conn.execute(
                """
                SELECT recordId
                FROM borrow_history
                WHERE bookId = ? AND memberId = ? AND returnDate IS NULL
                LIMIT 1
                """,
                (bookId, memberId),
            ).fetchone()
            isCurrentBorrower = holdingRow is not None
        else:
            isCurrentBorrower = False
    finally:
        conn.close()

    return {
        "activeCount": activeCount,
        "firstMemberId": firstMemberId,
        "userReservation": userReservation,
        "userPosition": userPosition,
        "isCurrentBorrower": isCurrentBorrower,
    }


def place_reservation(bookId, memberId):
    todayStr = date.today().isoformat()

    conn = get_db_connection()
    memberRow = conn.execute(
            "SELECT memberId, role FROM members WHERE memberId = ?",
            (memberId,),
    ).fetchone()
    if memberRow is None:
        return False, "Account was not found."
    if memberRow["role"] == "librarian":
            return False, "Librarian accounts cannot place reservations."
    try:
        bookRow = conn.execute(
            "SELECT bookId, title, isBorrowed FROM books WHERE bookId = ?",
            (bookId,),
        ).fetchone()
        if bookRow is None:
            return False, f"Book {bookId} was not found."

        existingHold = conn.execute(
            """
            SELECT reservationId
            FROM reservations
            WHERE bookId = ? AND memberId = ? AND status = 'active'
            """,
            (bookId, memberId),
        ).fetchone()
        if existingHold is not None:
            return False, "You already have an active hold on this copy."

        borrowingNow = conn.execute(
            """
            SELECT recordId
            FROM borrow_history
            WHERE bookId = ? AND memberId = ? AND returnDate IS NULL
            """,
            (bookId, memberId),
        ).fetchone()
        if borrowingNow is not None:
            return False, "You already have this copy checked out."

        activeQueueCount = conn.execute(
            "SELECT COUNT(*) AS count FROM reservations WHERE bookId = ? AND status = 'active'",
            (bookId,),
        ).fetchone()["count"]

        if not bookRow["isBorrowed"] and activeQueueCount == 0:
            return False, "This copy is currently on the shelf—you can borrow it directly."

        conn.execute(
            """
            INSERT INTO reservations (bookId, memberId, reservedDate, status)
            VALUES (?, ?, ?, 'active')
            """,
            (bookId, memberId, todayStr),
        )
        conn.commit()
        position = activeQueueCount + 1
    finally:
        conn.close()

    return True, f"Hold placed on '{bookRow['title']}' ({bookId}). You are #{position} in the queue."


def cancel_reservation(reservationId, actingMemberId=None, isLibrarian=False):
    conn = get_db_connection()
    try:
        row = conn.execute(
            """
            SELECT r.reservationId, r.bookId, r.memberId, r.status, b.title
            FROM reservations r
            JOIN books b ON b.bookId = r.bookId
            WHERE r.reservationId = ?
            """,
            (reservationId,),
        ).fetchone()

        if row is None:
            return False, "Reservation was not found."
        if row["status"] != "active":
            return False, "This reservation is no longer active."
        if not isLibrarian and actingMemberId != row["memberId"]:
            return False, "You can only cancel your own reservations."

        conn.execute(
            "UPDATE reservations SET status = 'cancelled' WHERE reservationId = ?",
            (reservationId,),
        )
        conn.commit()
    finally:
        conn.close()

    return True, f"Cancelled hold on '{row['title']}' ({row['bookId']})."


def get_member_dashboard_data(memberId):
    settings = get_settings()
    todayDate = date.today()
    todayStr = todayDate.isoformat()
    finePerDay = float(settings["finePerDay"])
    eligibility = get_member_borrow_eligibility(memberId)

    conn = get_db_connection()
    try:
        activeRows = conn.execute(
            """
            SELECT
                bh.recordId, bh.bookId, b.title, b.author,
                bh.borrowDate, bh.dueDate, bh.renewalCount
            FROM borrow_history bh
            JOIN books b ON b.bookId = bh.bookId
            WHERE bh.memberId = ? AND bh.returnDate IS NULL
            ORDER BY bh.dueDate ASC
            """,
            (memberId,),
        ).fetchall()

        activeLoans = []
        for row in activeRows:
            item = dict(row)
            dueObj = date.fromisoformat(item["dueDate"])
            lateDays = max(0, (todayDate - dueObj).days)
            item["isOverdue"] = item["dueDate"] < todayStr
            item["lateDays"] = lateDays
            item["estimatedFine"] = round(lateDays * finePerDay, 2)
            activeLoans.append(item)

        fineRows = conn.execute(
            """
            SELECT
                bh.recordId, bh.bookId, b.title,
                bh.dueDate, bh.returnDate, bh.fineAmount, bh.finePaid
            FROM borrow_history bh
            JOIN books b ON b.bookId = bh.bookId
            WHERE bh.memberId = ? AND bh.fineAmount > 0
            ORDER BY bh.finePaid ASC, bh.returnDate DESC, bh.recordId DESC
            """,
            (memberId,),
        ).fetchall()
        fines = [dict(row) for row in fineRows]

        resRows = conn.execute(
            """
            SELECT
                r.reservationId, r.bookId, r.reservedDate,
                b.title, b.author, b.isBorrowed,
                (
                    SELECT COUNT(*)
                    FROM reservations r2
                    WHERE r2.bookId = r.bookId
                      AND r2.status = 'active'
                      AND (
                          r2.reservedDate < r.reservedDate
                          OR (r2.reservedDate = r.reservedDate AND r2.reservationId <= r.reservationId)
                      )
                ) AS queuePosition
            FROM reservations r
            JOIN books b ON b.bookId = r.bookId
            WHERE r.memberId = ? AND r.status = 'active'
            ORDER BY r.reservedDate ASC, r.reservationId ASC
            """,
            (memberId,),
        ).fetchall()

        activeReservations = []
        for row in resRows:
            item = dict(row)
            item["isReadyForPickup"] = bool(
                not item["isBorrowed"] and item["queuePosition"] == 1
            )
            activeReservations.append(item)

        historyRows = conn.execute(
            """
            SELECT
                bh.recordId, bh.bookId, b.title, b.author,
                bh.borrowDate, bh.dueDate, bh.returnDate,
                bh.fineAmount, bh.finePaid
            FROM borrow_history bh
            JOIN books b ON b.bookId = bh.bookId
            WHERE bh.memberId = ? AND bh.returnDate IS NOT NULL
            ORDER BY bh.returnDate DESC, bh.recordId DESC
            LIMIT 50
            """,
            (memberId,),
        ).fetchall()
        pastHistory = [dict(row) for row in historyRows]
    finally:
        conn.close()

    return {
        "eligibility": eligibility,
        "activeLoans": activeLoans,
        "fines": fines,
        "activeReservations": activeReservations,
        "pastHistory": pastHistory,
    }