import os
import sqlite3
import sys


def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


dbPath = os.path.join(get_app_dir(), "library.db")
coversDir = os.path.join(get_app_dir(), "assets", "covers")


def get_db_connection():
    conn = sqlite3.connect(dbPath)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    os.makedirs(coversDir, exist_ok=True)
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Library Settings (single-row configuration edited by Librarian)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            libraryName TEXT NOT NULL DEFAULT 'My Library',
            currencySymbol TEXT NOT NULL DEFAULT '$',
            loanDays INTEGER NOT NULL DEFAULT 14,
            renewalDays INTEGER NOT NULL DEFAULT 7,
            maxRenewals INTEGER NOT NULL DEFAULT 1,
            maxBorrowLimit INTEGER NOT NULL DEFAULT 3,
            finePerDay REAL NOT NULL DEFAULT 0.50,
            idleTimeoutSec INTEGER NOT NULL DEFAULT 60,
            allowSelfSignup INTEGER NOT NULL DEFAULT 1,
            isDemoMode INTEGER NOT NULL DEFAULT 0
        );
    """)

    # 2. Book Catalog
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS books (
            bookId TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            language TEXT NOT NULL,
            genre TEXT NOT NULL,
            isbn TEXT DEFAULT '',
            publishYear INTEGER,
            pageCount INTEGER,
            description TEXT DEFAULT '',
            coverPath TEXT DEFAULT '',
            isBorrowed INTEGER NOT NULL DEFAULT 0,
            isProtected INTEGER NOT NULL DEFAULT 0,
            addedDate TEXT NOT NULL
        );
    """)

    # 3. Members & Librarians
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS members (
            memberId TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            passwordHash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'member',
            joinDate TEXT NOT NULL
        );
    """)

    # 4. Borrow, Return, Renewal & Fine History
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS borrow_history (
            recordId INTEGER PRIMARY KEY AUTOINCREMENT,
            bookId TEXT NOT NULL,
            memberId TEXT NOT NULL,
            borrowDate TEXT NOT NULL,
            dueDate TEXT NOT NULL,
            returnDate TEXT,
            renewalCount INTEGER NOT NULL DEFAULT 0,
            fineAmount REAL NOT NULL DEFAULT 0.0,
            finePaid INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (bookId) REFERENCES books(bookId),
            FOREIGN KEY (memberId) REFERENCES members(memberId)
        );
    """)

    # 5. Book Reservations / Waitlist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reservations (
            reservationId INTEGER PRIMARY KEY AUTOINCREMENT,
            bookId TEXT NOT NULL,
            memberId TEXT NOT NULL,
            reservedDate TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            FOREIGN KEY (bookId) REFERENCES books(bookId),
            FOREIGN KEY (memberId) REFERENCES members(memberId)
        );
    """)

    # 6. Permanent ID Counters (books AABB prefixes + MEM / LIB prefixes)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS prefix_counters (
            prefix TEXT PRIMARY KEY,
            lastSeq INTEGER NOT NULL
        );
    """)

    conn.commit()
    conn.close()


def is_library_initialized():
    if not os.path.exists(dbPath):
        return False

    conn = get_db_connection()
    try:
        tableRow = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='settings'"
        ).fetchone()
        if tableRow is None:
            return False

        settingsRow = conn.execute("SELECT id FROM settings WHERE id = 1").fetchone()
        librarianRow = conn.execute(
            "SELECT memberId FROM members WHERE role = 'librarian' LIMIT 1"
        ).fetchone()
        return settingsRow is not None and librarianRow is not None
    finally:
        conn.close()


def get_settings():
    conn = get_db_connection()
    try:
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        if row is None:
            return {
                "libraryName": "Dewey Library",
                "currencySymbol": "$",
                "loanDays": 14,
                "renewalDays": 7,
                "maxRenewals": 1,
                "maxBorrowLimit": 3,
                "finePerDay": 0.50,
                "idleTimeoutSec": 60,
                "allowSelfSignup": 1,
                "isDemoMode": 0,
            }
        return dict(row)
    finally:
        conn.close()


def save_settings(
    libraryName,
    currencySymbol="$",
    loanDays=14,
    renewalDays=7,
    maxRenewals=1,
    maxBorrowLimit=3,
    finePerDay=0.50,
    idleTimeoutSec=60,
    allowSelfSignup=1,
    isDemoMode=0,
):
    conn = get_db_connection()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO settings (
                id, libraryName, currencySymbol, loanDays, renewalDays,
                maxRenewals, maxBorrowLimit, finePerDay, idleTimeoutSec,
                allowSelfSignup, isDemoMode
            )
            VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                libraryName.strip(),
                currencySymbol.strip() or "$",
                int(loanDays),
                int(renewalDays),
                int(maxRenewals),
                int(maxBorrowLimit),
                float(finePerDay),
                int(idleTimeoutSec),
                int(bool(allowSelfSignup)),
                int(bool(isDemoMode)),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def generate_book_id(cursor, lastName):
    letters = [ch for ch in lastName.upper() if ch.isalpha()]
    if not letters:
        raise ValueError("Author's last name must contain at least one letter.")

    firstNum = ord(letters[0]) - ord("A") + 1
    secondNum = (ord(letters[1]) - ord("A") + 1) if len(letters) > 1 else 0
    prefix = f"{firstNum:02d}{secondNum:02d}"

    cursor.execute(
        "SELECT lastSeq FROM prefix_counters WHERE prefix = ?",
        (prefix,),
    )
    counterRow = cursor.fetchone()
    savedSeq = counterRow["lastSeq"] if counterRow else 0

    cursor.execute(
        "SELECT MAX(bookId) AS maxId FROM books WHERE bookId LIKE ?",
        (prefix + "%",),
    )
    maxId = cursor.fetchone()["maxId"]
    bookSeq = int(maxId[4:]) if maxId else 0

    nextSeq = max(savedSeq, bookSeq) + 1
    if nextSeq > 999:
        raise ValueError(f"Limit of 999 books reached for author prefix {prefix}.")

    cursor.execute(
        "INSERT OR REPLACE INTO prefix_counters (prefix, lastSeq) VALUES (?, ?)",
        (prefix, nextSeq),
    )
    return f"{prefix}{nextSeq:03d}"


def generate_member_id(cursor, role="member"):
    prefix = "LIB" if role == "librarian" else "MEM"

    cursor.execute(
        "SELECT lastSeq FROM prefix_counters WHERE prefix = ?",
        (prefix,),
    )
    counterRow = cursor.fetchone()
    savedSeq = counterRow["lastSeq"] if counterRow else 0

    nextSeq = savedSeq + 1
    cursor.execute(
        "INSERT OR REPLACE INTO prefix_counters (prefix, lastSeq) VALUES (?, ?)",
        (prefix, nextSeq),
    )
    return f"{prefix}{nextSeq:03d}"