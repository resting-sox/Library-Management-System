import os
from datetime import date
import requests
from core.database import coversDir, get_db_connection


SORT_OPTIONS = {
    "Title (A-Z)": "LOWER(title) ASC, bookId ASC",
    "Title (Z-A)": "LOWER(title) DESC, bookId ASC",
    "Author (A-Z)": "LOWER(author) ASC, LOWER(title) ASC",
    "Book ID (Asc)": "bookId ASC",
    "Newest Added": "addedDate DESC, bookId DESC",
}


def get_filter_options():
    conn = get_db_connection()
    try:
        genreRows = conn.execute(
            "SELECT DISTINCT genre FROM books WHERE TRIM(genre) != '' ORDER BY LOWER(genre) ASC"
        ).fetchall()
        langRows = conn.execute(
            "SELECT DISTINCT language FROM books WHERE TRIM(language) != '' ORDER BY LOWER(language) ASC"
        ).fetchall()
        return {
            "genres": [row["genre"] for row in genreRows],
            "languages": [row["language"] for row in langRows],
        }
    finally:
        conn.close()


def get_catalog_books(
    searchQuery="",
    genreFilter="All",
    languageFilter="All",
    statusFilter="All",
    sortBy="Title (A-Z)",
):
    todayStr = date.today().isoformat()
    orderClause = SORT_OPTIONS.get(sortBy, SORT_OPTIONS["Title (A-Z)"])

    baseSql = """
        WITH indexed_books AS (
            SELECT
                b.*,
                ROW_NUMBER() OVER (
                    PARTITION BY LOWER(TRIM(b.title)), LOWER(TRIM(b.author))
                    ORDER BY b.bookId ASC
                ) AS copyIndex,
                COUNT(*) OVER (
                    PARTITION BY LOWER(TRIM(b.title)), LOWER(TRIM(b.author))
                ) AS totalCopies,
                SUM(CASE WHEN b.isBorrowed = 0 THEN 1 ELSE 0 END) OVER (
                    PARTITION BY LOWER(TRIM(b.title)), LOWER(TRIM(b.author))
                ) AS availableCopies,
                bh.dueDate AS dueDate,
                bh.memberId AS borrowerId
            FROM books b
            LEFT JOIN borrow_history bh
                ON bh.bookId = b.bookId AND bh.returnDate IS NULL
        )
        SELECT *
        FROM indexed_books
        WHERE 1 = 1
    """

    params = []
    cleanedQuery = searchQuery.strip()
    if cleanedQuery:
        likePattern = f"%{cleanedQuery}%"
        baseSql += """
            AND (
                bookId LIKE ?
                OR title LIKE ?
                OR author LIKE ?
                OR genre LIKE ?
                OR isbn LIKE ?
            )
        """
        params.extend([likePattern, likePattern, likePattern, likePattern, likePattern])

    if genreFilter and genreFilter != "All":
        baseSql += " AND genre = ?"
        params.append(genreFilter)

    if languageFilter and languageFilter != "All":
        baseSql += " AND language = ?"
        params.append(languageFilter)

    if statusFilter == "Available":
        baseSql += " AND isBorrowed = 0"
    elif statusFilter == "Checked Out":
        baseSql += " AND isBorrowed = 1"
    elif statusFilter == "Overdue":
        baseSql += " AND isBorrowed = 1 AND dueDate IS NOT NULL AND dueDate < ?"
        params.append(todayStr)

    baseSql += f" ORDER BY {orderClause}"

    conn = get_db_connection()
    try:
        rows = conn.execute(baseSql, params).fetchall()
        totalCount = conn.execute("SELECT COUNT(*) AS count FROM books").fetchone()["count"]
        availableCount = conn.execute(
            "SELECT COUNT(*) AS count FROM books WHERE isBorrowed = 0"
        ).fetchone()["count"]
    finally:
        conn.close()

    booksList = []
    for row in rows:
        item = dict(row)
        isOverdue = bool(
            item["isBorrowed"] and item["dueDate"] and item["dueDate"] < todayStr
        )
        item["isOverdue"] = isOverdue
        booksList.append(item)

    return {
        "books": booksList,
        "totalCatalogCount": totalCount,
        "totalAvailableCount": availableCount,
    }


def get_book_details(bookId):
    todayDate = date.today()
    todayStr = todayDate.isoformat()

    conn = get_db_connection()
    try:
        bookRow = conn.execute(
            """
            WITH indexed_books AS (
                SELECT
                    b.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY LOWER(TRIM(b.title)), LOWER(TRIM(b.author))
                        ORDER BY b.bookId ASC
                    ) AS copyIndex,
                    COUNT(*) OVER (
                        PARTITION BY LOWER(TRIM(b.title)), LOWER(TRIM(b.author))
                    ) AS totalCopies,
                    SUM(CASE WHEN b.isBorrowed = 0 THEN 1 ELSE 0 END) OVER (
                        PARTITION BY LOWER(TRIM(b.title)), LOWER(TRIM(b.author))
                    ) AS availableCopies
                FROM books b
            )
            SELECT * FROM indexed_books WHERE bookId = ?
            """,
            (bookId,),
        ).fetchone()

        if bookRow is None:
            return None

        bookDict = dict(bookRow)

        loanRow = conn.execute(
            """
            SELECT
                bh.recordId,
                bh.memberId,
                m.name AS memberName,
                bh.borrowDate,
                bh.dueDate,
                bh.renewalCount
            FROM borrow_history bh
            JOIN members m ON m.memberId = bh.memberId
            WHERE bh.bookId = ? AND bh.returnDate IS NULL
            ORDER BY bh.recordId DESC
            LIMIT 1
            """,
            (bookId,),
        ).fetchone()

        if loanRow is not None:
            loanDict = dict(loanRow)
            dueObj = date.fromisoformat(loanDict["dueDate"])
            daysOverdue = max(0, (todayDate - dueObj).days)
            loanDict["isOverdue"] = loanDict["dueDate"] < todayStr
            loanDict["daysOverdue"] = daysOverdue
            bookDict["activeLoan"] = loanDict
        else:
            bookDict["activeLoan"] = None

        resCount = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM reservations
            WHERE bookId = ? AND status = 'active'
            """,
            (bookId,),
        ).fetchone()["count"]
        bookDict["activeReservationsCount"] = resCount

        return bookDict
    finally:
        conn.close()


def resolve_book_cover(bookId, coverPath):
    os.makedirs(coversDir, exist_ok=True)
    cachedPath = os.path.join(coversDir, f"{bookId}.jpg")

    if os.path.exists(cachedPath) and os.path.getsize(cachedPath) > 1000:
        return cachedPath

    if not coverPath:
        return None

    # Local file path already stored on disk
    if not coverPath.startswith(("http://", "https://")):
        return coverPath if os.path.exists(coverPath) else None

    # Remote URL (e.g., Open Library cover): download and cache locally
    try:
        response = requests.get(coverPath, timeout=5)
        if response.status_code == 200 and len(response.content) > 1000:
            with open(cachedPath, "wb") as imgFile:
                imgFile.write(response.content)
            return cachedPath
    except Exception:
        return None

    return None