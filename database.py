import sqlite3
import config


def get_db_connection():
    conn = sqlite3.connect(config.dbPath)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')  # Enable foreign key support
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Book Catalog
    cursor.execute('''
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
            coverUrl TEXT DEFAULT '',
            isBorrowed INTEGER NOT NULL DEFAULT 0,
            isProtected INTEGER NOT NULL DEFAULT 0,
            addedDate TEXT NOT NULL
        );
    ''')

    # Library users
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS members (
            memberId TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            passwordHash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'member',
            joinDate TEXT NOT NULL
        );
    ''')

    # Borrow, return, renewal, and fine history
    cursor.execute('''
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
    ''')

    # Book reservations
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reservations (
            reservationId INTEGER PRIMARY KEY AUTOINCREMENT,
            bookId TEXT NOT NULL,
            memberId TEXT NOT NULL,
            reservedDate TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            FOREIGN KEY (bookId) REFERENCES books(bookId),
            FOREIGN KEY (memberId) REFERENCES members(memberId)
        );
    ''')

    # Permanent ID counters
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS prefix_counters (
            prefix TEXT PRIMARY KEY,
            lastSeq INTEGER NOT NULL
        );
    ''')

    conn.commit()
    conn.close()


def generate_book_id(cursor, lastName):
    letters = [ch for ch in lastName.upper() if ch.isalpha()]
    if not letters:
        raise ValueError("The Author's Last name must contain at least one letter.")

    firstNum = ord(letters[0]) - ord('A') + 1
    secondNum = (ord(letters[1]) - ord('A') + 1) if len(letters) > 1 else 0  # First two letters of last name as numbers
    prefix = f"{firstNum:02d}{secondNum:02d}"  # Join the 2 numbers as 2 digits each (4 digits total)

    cursor.execute('SELECT lastSeq FROM prefix_counters WHERE prefix = ?', (prefix,))
    counterRow = cursor.fetchone()
    savedSeq = counterRow["lastSeq"] if counterRow else 0

    cursor.execute(
        "SELECT MAX(bookId) AS maxId FROM books WHERE bookId LIKE ?",
        (prefix + '%',)
    )
    maxId = cursor.fetchone()["maxId"]
    bookSeq = int(maxId[4:]) if maxId else 0

    nextSeq = max(savedSeq, bookSeq) + 1
    if nextSeq > 999:
        raise ValueError(f"Limit of 999 books reached for author prefix {prefix}.")

    cursor.execute(
        "INSERT OR REPLACE INTO prefix_counters (prefix, lastSeq) VALUES (?, ?)",
        (prefix, nextSeq)
    )
    return f"{prefix}{nextSeq:03d}"


def generate_member_id(cursor, role="member"):
    prefix = "LIB" if role == "librarian" else "MEM"

    cursor.execute('SELECT lastSeq FROM prefix_counters WHERE prefix = ?', (prefix,))
    counterRow = cursor.fetchone()
    savedSeq = counterRow["lastSeq"] if counterRow else 0

    nextSeq = savedSeq + 1
    cursor.execute(
        "INSERT OR REPLACE INTO prefix_counters (prefix, lastSeq) VALUES (?, ?)",
        (prefix, nextSeq)
    )
    return f"{prefix}{nextSeq:03d}"