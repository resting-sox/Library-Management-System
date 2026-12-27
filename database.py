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

    #Book Catalog
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS books (
            bookId INTEGER PRIMARY KEY AUTOINCREMENT,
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
        )
    ''')

    #Library users
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS members(
            memberId TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            passwordHash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'member',
            joinDate TEXT NOT NULL,);''')

    #Borrow return renewal and fine history
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS borrow_history(
            recordId INTEGER PRIMARY KEY AUTOINCREMENT,
            bookId TEXT NOT NULL,
            memberId TEXT NOT NULL,
            borrowDate TEXT NOT NULL,
            dueDate TEXT NOT NULL,
            returnDate TEXT ,
            renewalCount INTEGER NOT NULL DEFAULT 0,
            fineAmount REAL NOT NULL DEFAULT 0.0
            finePaid INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (bookId) REFERENCES books(bookId),
            FOREIGN KEY (memberId) REFERENCES members(memberId)
           
        );
    ''')

    #Book reservations
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reservations(
            reservationId INTEGER PRIMARY KEY AUTOINCREMENT,
            bookId TEXT NOT NULL,
            memberId TEXT NOT NULL,
            reservationDate TEXT NOT NULL,
            FOREIGN KEY (bookId) REFERENCES books(bookId),
            FOREIGN KEY (memberId) REFERENCES members(memberId)
        );
    ''')

    #Permanent Id counters
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS prefix_counters(
            prefix TEXT PRIMARY KEY,
            lastSeq INTEGER NOT NULL
        );
    ''')

    conn.commit()
    conn.close()

