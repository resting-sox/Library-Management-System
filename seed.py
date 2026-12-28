from datetime import date, timedelta
from werkzeug.security import generate_password_hash
import config
from database import get_db_connection, init_db, generate_book_id, generate_member_id

def seed_database():
    init_db()  # Initialise databses
    conn = get_db_connection()
    cursor = conn.cursor()

    existingMembers = cursor.execute('SELECT COUNT(*) AS count FROM members').fetchone()['count']
    if existingMembers > 0:
        print("Database already seeded. Skipping seeding process.")
        conn.close()
        return
    todayDate = date.today()
    todayStr  = todayDate.isoformat()

    #Demo accounts
    starterUsers = [
        ("Head Librarian", "admin123","librarian"),
        ("John Doe", "member123","member"),
        ("Alice Carter", "member123","member")
    ]

    userIds = []
    for name,rawPassword,role in starterUsers:
        memberId = generate_member_id(cursor, role)
        passwordHash = generate_password_hash(rawPassword)
        cursor.execute(
            "INSERT INTO members (memberId, name, passwordHash, role, joinDate) VALUES (?, ?, ?, ?, ?)",
            (memberId, name, passwordHash, role, todayStr)
        )
        userIds.append(memberId)
    librarianId,memberOneId,memberTwoId = userIds

    starterBooks = [
        (
            "Pride and Prejudice", "Jane", "Austen", "English", "Classic",
            "9780141439518", 1813, 432,
            "A sharp social comedy following Elizabeth Bennet as she navigates manners, marriage, and misunderstandings in Regency England."
        ),
        (
            "A Good Girl's Guide to Murder", "Holly", "Jackson", "English", "Thriller",
            "9781984896391", 2019, 400,
            "High school senior Pip Fitz-Amobi reopens a closed five-year-old murder case for her final-year capstone project."
        ),
        (
            "A Good Girl's Guide to Murder", "Holly", "Jackson", "English", "Thriller",
            "9781984896391", 2019, 400,
            "High school senior Pip Fitz-Amobi reopens a closed five-year-old murder case for her final-year capstone project."
        ),
        (
            "Good Girl, Bad Blood", "Holly", "Jackson", "English", "Thriller",
            "9781984896421", 2020, 416,
            "Pip vows she is done investigating—until someone close to her vanishes and the police refuse to act."
        ),
        (
            "Dune", "Frank", "Herbert", "English", "Sci-Fi",
            "9780441172719", 1965, 688,
            "On the desert planet Arrakis, young Paul Atreides is thrust into a fierce struggle for control of the universe's rarest resource."
        ),
        (
            "1984", "George", "Orwell", "English", "Dystopian",
            "9780451524935", 1949, 328,
            "Winston Smith quietly rebels against the all-seeing surveillance state of Oceania and its mysterious leader, Big Brother."
        ),
        (
            "The Hobbit", "J.R.R.", "Tolkien", "English", "Fantasy",
            "9780547928227", 1937, 310,
            "Reluctant homebody Bilbo Baggins joins thirteen dwarves on a quest to reclaim the Lonely Mountain from the dragon Smaug."
        ),
        (
            "To Kill a Mockingbird", "Harper", "Lee", "English", "Classic",
            "9780061120084", 1960, 336,
            "Through the eyes of Scout Finch, a small Alabama town confronts injustice during an unforgettable courtroom trial."
        ),
        (
            "The Great Gatsby", "F. Scott", "Fitzgerald", "English", "Classic",
            "9780743273565", 1925, 180,
            "Nick Carraway observes the dazzling parties and doomed obsession of mysterious millionaire Jay Gatsby in 1920s Long Island."
        ),
        (
            "Frankenstein", "Mary", "Shelley", "English", "Gothic",
            "9780141439471", 1818, 280,
            "Young scientist Victor Frankenstein succeeds in creating sentient life—only to be haunted by the consequences of his ambition."
        ),
        (
            "A Brief History of Time", "Stephen", "Hawking", "English", "Science",
            "9780553380163", 1988, 212,
            "An accessible exploration of black holes, the Big Bang, time travel, and the fundamental laws governing the cosmos."
        ),
        (
            "Sapiens", "Yuval Noah", "Harari", "English", "History",
            "9780062316097", 2011, 464,
            "A sweeping narrative of humankind from the Stone Age to the twenty-first century and the ideas that shaped civilization."
        ),
    ]

    bookIds = []
    for title, firstName, lastName, language, genre, isbn, year, pages, desc in starterBooks:
        bookId = generate_book_id(cursor, lastName)
        author = f"{firstName} {lastName}".strip()
        coverUrl = f"https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg" if isbn else ""

        cursor.execute(
            "INSERT INTO books (bookId, title, author, language, genre, isbn, publishYear, pageCount, description, coverUrl, isBorrowed, isProtected, addedDate) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?)",
            (bookId, title, author, language, genre, isbn, year, pages, desc, coverUrl, todayStr)
        )
        bookIds.append(bookId)

    pastBorrow = todayDate - timedelta(days=25)
    pastDue = pastBorrow + timedelta(days=config.loanDays)
    pastReturn = pastBorrow + timedelta(days=9)
    cursor.execute("""
        INSERT INTO borrow_history (bookId, memberId, borrowDate, dueDate, returnDate, fineAmount,finePaid)
        VALUES (?,?,?,?,?,0.0,0)
        """, (bookIds[0], memberOneId, pastBorrow.isoformat(), pastDue.isoformat(), pastReturn.isoformat()))

    activeBorrow = todayDate-timedelta(days=4)
    activeDue = activeBorrow + timedelta(days=config.loanDays)
    cursor.execute("UPDATE books SET isBORROWED = 1 WHERE bookId = ?",(bookIds[4],))
    cursor.execute("""
        INSERT INTO borrow_history(bookId, memberId,borrowDate,dueDate)
        VALUES (?,?,?,?)
        """,
        (bookIds[4],memberOneId,activeBorrow.isoformat(),activeDue.isoformat()))

    overdueBorrow = todayDate-timedelta(days=20)
    overdueDue= overdueBorrow+timedelta(config.loanDays)
    cursor.execute("UPDATE books SET isBorrowed = 1 WHERE bookID = ?",(bookIds[5],))
    cursor.execute("""
        INSERT INTO borrow_history (bookId,memberId,borrowDate,dueDate)
        VALUES (?,?,?,?)
        """,
        (bookIds[5],memberTwoId,overdueBorrow.isoformat(),overdueDue.isoformat()))

    cursor.execute("""
        INSERT INTO reservations (bookId,memberId,reservedDate,status)
        VALUES (?,?,?,'active')""",
        (bookIds[4],memberTwoId,(todayDate-timedelta(days=1)).isoformat()))

    conn.commit()
    conn.close()
    print(f"Seeded {len(bookIds)} books and {len(userIds)} accounts successfully.")
    print(f"Demo Librarian -> ID : {librarianId} | Password : admin123")
    print(f"Demo Member -> ID : {memberOneId} | Password: member123")

if __name__ == "__main__":
    seed_database()