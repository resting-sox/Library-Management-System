import sqlite3

DBName = 'library.db'

def init_db():
    conn = sqlite3.connect(DBName)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS books (
            book_id INTEGER PRIMARY KEY, 
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            language TEXT NOT NULL,
            genre TEXT NOT NULL,
            isBorrowed INTEGER NOT NULL DEFAULT 0);''')
    
    cursor.execute('''CREATE TABLE IF NOT EXISTS borrow_history (
        recordId INTEGER PRIMARY KEY AUTOINCREMENT,
        bookId INTEGER NOT NULL,
        borrowerName TEXT NOT NULL,
        borrowDate TEXT NOT NULL,
        dueDate TEXT NOT NULL,
        returnDate TEXT,
        FOREIGN KEY (bookId) REFERENCES books(book_id
        );''')

    conn.commit()
    conn.close()

