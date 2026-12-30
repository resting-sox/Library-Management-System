import os
import shutil
from datetime import date
import requests
from core.database import coversDir, generate_book_id, get_db_connection


SORT_OPTIONS = {
    "Title (A-Z)": "LOWER(title) ASC, bookId ASC",
    "Title (Z-A)": "LOWER(title) DESC, bookId ASC",
    "Author (A-Z)": "LOWER(author) ASC, LOWER(title) ASC",
    "Book ID (Asc)": "bookId ASC",
    "Newest Added": "addedDate DESC, bookId DESC",
}

LANGUAGE_CODE_MAP = {
    "eng": "English",
    "hin": "Hindi",
    "mal": "Malayalam",
    "tam": "Tamil",
    "fre": "French",
    "fra": "French",
    "spa": "Spanish",
    "ger": "German",
    "deu": "German",
    "ita": "Italian",
    "jpn": "Japanese",
    "rus": "Russian",
    "ara": "Arabic",
    "por": "Portuguese",
    "chi": "Chinese",
    "zho": "Chinese",
}


def compute_author_prefix(lastName):
    letters = [ch for ch in lastName.upper() if ch.isalpha()]
    if not letters:
        return None
    firstNum = ord(letters[0]) - ord("A") + 1
    secondNum = (ord(letters[1]) - ord("A") + 1) if len(letters) > 1 else 0
    return f"{firstNum:02d}{secondNum:02d}"


def extract_last_name(authorName):
    parts = [part for part in authorName.strip().split() if any(ch.isalpha() for ch in part)]
    return parts[-1] if parts else ""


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
    elif statusFilter == "Protected":
        baseSql += " AND isProtected = 1"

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

    if not coverPath.startswith(("http://", "https://")):
        return coverPath if os.path.exists(coverPath) else None

    try:
        response = requests.get(coverPath, timeout=5)
        if response.status_code == 200 and len(response.content) > 1000:
            with open(cachedPath, "wb") as imgFile:
                imgFile.write(response.content)
            return cachedPath
    except Exception:
        return None

    return None


def _fetch_cover_bytes(coverSource):
    cleaned = coverSource.strip()
    if not cleaned:
        return None

    if cleaned.startswith(("http://", "https://")):
        try:
            response = requests.get(cleaned, timeout=6)
            if response.status_code == 200 and len(response.content) > 1000:
                return response.content
        except Exception:
            return None
        return None

    if os.path.isfile(cleaned):
        try:
            with open(cleaned, "rb") as srcFile:
                return srcFile.read()
        except Exception:
            return None

    return None


def _save_cover_bytes_for_id(bookId, coverBytes):
    if not coverBytes:
        return ""
    os.makedirs(coversDir, exist_ok=True)
    targetPath = os.path.join(coversDir, f"{bookId}.jpg")
    try:
        with open(targetPath, "wb") as outFile:
            outFile.write(coverBytes)
        return targetPath
    except Exception:
        return ""


def _parse_optional_int(rawValue, fieldName):
    cleaned = str(rawValue or "").strip()
    if not cleaned:
        return True, None, ""
    try:
        val = int(cleaned)
        if val <= 0:
            return False, None, f"{fieldName} must be a positive whole number."
        return True, val, ""
    except ValueError:
        return False, None, f"{fieldName} must be a whole number."


def register_book(
    title,
    author,
    filingLastName,
    language,
    genre,
    isbn="",
    publishYearText="",
    pageCountText="",
    description="",
    coverSource="",
    copyCountText="1",
):
    cleanedTitle = title.strip()
    cleanedAuthor = author.strip()
    cleanedLastName = filingLastName.strip() or extract_last_name(cleanedAuthor)
    cleanedLang = language.strip() or "English"
    cleanedGenre = genre.strip()
    cleanedIsbn = isbn.strip()
    cleanedDesc = description.strip()
    cleanedCover = coverSource.strip()

    if not cleanedTitle:
        return False, [], "Book title is required."
    if not cleanedAuthor:
        return False, [], "Author name is required."
    if not compute_author_prefix(cleanedLastName):
        return False, [], "Filing last name must contain at least one letter."
    if not cleanedGenre:
        return False, [], "Genre is required."

    okYear, publishYear, errYear = _parse_optional_int(publishYearText, "Publish year")
    if not okYear:
        return False, [], errYear

    okPages, pageCount, errPages = _parse_optional_int(pageCountText, "Page count")
    if not okPages:
        return False, [], errPages

    try:
        copyCount = int(str(copyCountText or "1").strip())
    except ValueError:
        return False, [], "Number of copies must be a whole number."
    if copyCount < 1 or copyCount > 20:
        return False, [], "Number of copies must be between 1 and 20."

    # Download or read cover once so multi-copy inserts stay fast
    coverBytes = _fetch_cover_bytes(cleanedCover)
    todayStr = date.today().isoformat()
    createdIds = []

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        for _ in range(copyCount):
            newBookId = generate_book_id(cursor, cleanedLastName)
            storedCoverPath = _save_cover_bytes_for_id(newBookId, coverBytes)
            if not storedCoverPath and cleanedCover.startswith(("http://", "https://")):
                storedCoverPath = cleanedCover

            cursor.execute(
                """
                INSERT INTO books (
                    bookId, title, author, language, genre,
                    isbn, publishYear, pageCount, description, coverPath,
                    isBorrowed, isProtected, addedDate
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
                """,
                (
                    newBookId,
                    cleanedTitle,
                    cleanedAuthor,
                    cleanedLang,
                    cleanedGenre,
                    cleanedIsbn,
                    publishYear,
                    pageCount,
                    cleanedDesc,
                    storedCoverPath,
                    todayStr,
                ),
            )
            createdIds.append(newBookId)
        conn.commit()
    except ValueError as err:
        conn.rollback()
        return False, [], str(err)
    finally:
        conn.close()

    return True, createdIds, ""


def update_book(
    bookId,
    title,
    author,
    language,
    genre,
    isbn="",
    publishYearText="",
    pageCountText="",
    description="",
    coverSource="",
):
    cleanedTitle = title.strip()
    cleanedAuthor = author.strip()
    cleanedLang = language.strip() or "English"
    cleanedGenre = genre.strip()
    cleanedIsbn = isbn.strip()
    cleanedDesc = description.strip()
    cleanedCover = coverSource.strip()

    if not cleanedTitle:
        return False, "Book title is required."
    if not cleanedAuthor:
        return False, "Author name is required."
    if not cleanedGenre:
        return False, "Genre is required."

    okYear, publishYear, errYear = _parse_optional_int(publishYearText, "Publish year")
    if not okYear:
        return False, errYear

    okPages, pageCount, errPages = _parse_optional_int(pageCountText, "Page count")
    if not okPages:
        return False, errPages

    conn = get_db_connection()
    try:
        existing = conn.execute(
            "SELECT coverPath FROM books WHERE bookId = ?",
            (bookId,),
        ).fetchone()
        if existing is None:
            return False, f"Book {bookId} was not found."

        storedCoverPath = existing["coverPath"] or ""
        cachedTarget = os.path.join(coversDir, f"{bookId}.jpg")

        if cleanedCover != storedCoverPath:
            if not cleanedCover:
                storedCoverPath = ""
                if os.path.exists(cachedTarget):
                    try:
                        os.remove(cachedTarget)
                    except OSError:
                        pass
            else:
                coverBytes = _fetch_cover_bytes(cleanedCover)
                savedLocal = _save_cover_bytes_for_id(bookId, coverBytes)
                if savedLocal:
                    storedCoverPath = savedLocal
                elif cleanedCover.startswith(("http://", "https://")):
                    storedCoverPath = cleanedCover
                elif os.path.isfile(cleanedCover):
                    os.makedirs(coversDir, exist_ok=True)
                    shutil.copyfile(cleanedCover, cachedTarget)
                    storedCoverPath = cachedTarget

        conn.execute(
            """
            UPDATE books
            SET title = ?, author = ?, language = ?, genre = ?,
                isbn = ?, publishYear = ?, pageCount = ?,
                description = ?, coverPath = ?
            WHERE bookId = ?
            """,
            (
                cleanedTitle,
                cleanedAuthor,
                cleanedLang,
                cleanedGenre,
                cleanedIsbn,
                publishYear,
                pageCount,
                cleanedDesc,
                storedCoverPath,
                bookId,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return True, ""


def delete_book(bookId):
    conn = get_db_connection()
    try:
        bookRow = conn.execute(
            "SELECT bookId, title, isBorrowed, isProtected FROM books WHERE bookId = ?",
            (bookId,),
        ).fetchone()

        if bookRow is None:
            return False, f"Book {bookId} was not found."
        if bookRow["isProtected"]:
            return False, "This starter demo book is protected and cannot be removed."
        if bookRow["isBorrowed"]:
            return False, "Cannot remove a book while it is currently checked out."

        activeHolds = conn.execute(
            "SELECT COUNT(*) AS count FROM reservations WHERE bookId = ? AND status = 'active'",
            (bookId,),
        ).fetchone()["count"]
        if activeHolds > 0:
            return False, "Cannot remove a book that has active reservations."

        # Clear closed historical rows so foreign key constraints allow removal;
        # prefix_counters stays untouched so this 7-digit ID is permanently retired.
        conn.execute(
            "DELETE FROM reservations WHERE bookId = ? AND status != 'active'",
            (bookId,),
        )
        conn.execute(
            "DELETE FROM borrow_history WHERE bookId = ? AND returnDate IS NOT NULL",
            (bookId,),
        )
        conn.execute("DELETE FROM books WHERE bookId = ?", (bookId,))
        conn.commit()
    finally:
        conn.close()

    cachedPath = os.path.join(coversDir, f"{bookId}.jpg")
    if os.path.exists(cachedPath):
        try:
            os.remove(cachedPath)
        except OSError:
            pass

    return True, f"Removed '{bookRow['title']}' (ID {bookId} permanently retired)."


def lookup_open_library(queryText):
    cleaned = queryText.strip()
    if not cleaned:
        return False, [], "Enter an ISBN or book title to search Open Library."

    digitsOnly = "".join(ch for ch in cleaned if ch.isdigit() or ch.upper() == "X")
    isIsbn = len(digitsOnly) in (10, 13) and digitsOnly[:-1].isdigit()

    params = {
        "limit": 6,
        "fields": "key,title,author_name,first_publish_year,number_of_pages_median,isbn,cover_i,subject,language",
    }
    if isIsbn:
        params["isbn"] = digitsOnly
    else:
        params["q"] = cleaned

    try:
        response = requests.get(
            "https://openlibrary.org/search.json",
            params=params,
            timeout=8,
            headers={"User-Agent": "DeweyLibraryApp/1.0"},
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException:
        return False, [], "Could not reach Open Library. Check your internet connection."
    except ValueError:
        return False, [], "Received an unexpected response from Open Library."

    docs = payload.get("docs", [])
    if not docs:
        return False, [], "No matching books found on Open Library."

    results = []
    for doc in docs:
        title = doc.get("title", "").strip()
        if not title:
            continue

        authors = doc.get("author_name") or []
        authorStr = authors[0] if authors else ""

        isbnList = doc.get("isbn") or []
        bestIsbn = ""
        if isIsbn:
            bestIsbn = digitsOnly
        elif isbnList:
            isbn13 = [code for code in isbnList if len(code) == 13]
            bestIsbn = isbn13[0] if isbn13 else isbnList[0]

        coverId = doc.get("cover_i")
        if coverId:
            coverUrl = f"https://covers.openlibrary.org/b/id/{coverId}-M.jpg"
        elif bestIsbn:
            coverUrl = f"https://covers.openlibrary.org/b/isbn/{bestIsbn}-M.jpg"
        else:
            coverUrl = ""

        languages = doc.get("language") or []
        mappedLang = "English"
        for langCode in languages:
            if langCode in LANGUAGE_CODE_MAP:
                mappedLang = LANGUAGE_CODE_MAP[langCode]
                break

        subjects = doc.get("subject") or []
        genreGuess = ""
        for subj in subjects:
            if isinstance(subj, str) and 2 < len(subj) <= 24:
                genreGuess = subj.strip()
                break

        results.append(
            {
                "workKey": doc.get("key", ""),
                "title": title,
                "author": authorStr,
                "isbn": bestIsbn,
                "publishYear": doc.get("first_publish_year") or "",
                "pageCount": doc.get("number_of_pages_median") or "",
                "language": mappedLang,
                "genre": genreGuess,
                "coverUrl": coverUrl,
            }
        )

    return True, results, ""


def fetch_open_library_description(workKey):
    if not workKey:
        return ""
    try:
        response = requests.get(
            f"https://openlibrary.org{workKey}.json",
            timeout=6,
            headers={"User-Agent": "DeweyLibraryApp/1.0"},
        )
        if response.status_code != 200:
            return ""
        data = response.json()
        rawDesc = data.get("description", "")
        if isinstance(rawDesc, dict):
            rawDesc = rawDesc.get("value", "")
        if isinstance(rawDesc, str):
            cleaned = rawDesc.strip()
            return cleaned[:600] + ("..." if len(cleaned) > 600 else "")
    except Exception:
        return ""
    return ""