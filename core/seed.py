from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from core.database import (
    generate_book_id,
    generate_member_id,
    get_db_connection,
    init_db,
    save_settings,
)


def seed_demo_library():
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()

    existingMembers = cursor.execute(
        "SELECT COUNT(*) AS count FROM members"
    ).fetchone()["count"]
    if existingMembers > 0:
        conn.close()
        return {"seeded": False, "message": "Database already contains data."}

    todayDate = date.today()
    todayStr = todayDate.isoformat()
    loanDays = 14

    # 1. Demo Library Settings
    save_settings(
        libraryName="Dewey Demo Library",
        currencySymbol="$",
        loanDays=loanDays,
        renewalDays=7,
        maxRenewals=1,
        maxBorrowLimit=3,
        finePerDay=0.50,
        idleTimeoutSec=60,
        allowSelfSignup=1,
        isDemoMode=1,
    )

    # 2. Seed Demo Accounts
    starterUsers = [
        ("Head Librarian", "admin123", "librarian"),
        ("Alice Carter", "member123", "member"),
        ("Rohan Nair", "member123", "member"),
    ]

    userIds = []
    for name, rawPassword, role in starterUsers:
        memberId = generate_member_id(cursor, role)
        passwordHash = generate_password_hash(rawPassword)
        cursor.execute(
            """
            INSERT INTO members (memberId, name, passwordHash, role, joinDate)
            VALUES (?, ?, ?, ?, ?)
            """,
            (memberId, name, passwordHash, role, todayStr),
        )
        userIds.append(memberId)

    librarianId, memberOneId, memberTwoId = userIds

    # 3. Seed 12 Protected Starter Books (includes 2 copies of one title for copy badges)
    starterBooks = [
        (
            "Pride and Prejudice", "Jane", "Austen", "English", "Classic",
            "9780141439518", 1813, 432,
            "Elizabeth Bennet navigates manners, marriage, and misunderstandings in Regency England."
        ),
        (
            "A Good Girl's Guide to Murder", "Holly", "Jackson", "English", "Thriller",
            "9781984896391", 2019, 400,
            "High school senior Pip Fitz-Amobi reopens a closed five-year-old murder case for her capstone project."
        ),
        (
            "A Good Girl's Guide to Murder", "Holly", "Jackson", "English", "Thriller",
            "9781984896391", 2019, 400,
            "High school senior Pip Fitz-Amobi reopens a closed five-year-old murder case for her capstone project."
        ),
        (
            "Good Girl, Bad Blood", "Holly", "Jackson", "English", "Thriller",
            "9781984896421", 2020, 416,
            "Pip vows she is done investigating until someone close to her vanishes."
        ),
        (
            "Dune", "Frank", "Herbert", "English", "Sci-Fi",
            "9780441172719", 1965, 688,
            "On the desert planet Arrakis, young Paul Atreides is drawn into a battle for the universe's rarest resource."
        ),
        (
            "1984", "George", "Orwell", "English", "Dystopian",
            "9780451524935", 1949, 328,
            "Winston Smith quietly rebels against the all-seeing surveillance state of Oceania."
        ),
        (
            "The Hobbit", "J.R.R.", "Tolkien", "English", "Fantasy",
            "9780547928227", 1937, 310,
            "Bilbo Baggins joins thirteen dwarves on a quest to reclaim the Lonely Mountain from Smaug."
        ),
        (
            "To Kill a Mockingbird", "Harper", "Lee", "English", "Classic",
            "9780061120084", 1960, 336,
            "Through the eyes of Scout Finch, a small Alabama town confronts injustice in a landmark trial."
        ),
        (
            "The Great Gatsby", "F. Scott", "Fitzgerald", "English", "Classic",
            "9780743273565", 1925, 180,
            "Nick Carraway observes the dazzling parties and doomed obsession of Jay Gatsby in 1920s Long Island."
        ),
        (
            "Frankenstein", "Mary", "Shelley", "English", "Gothic",
            "9780141439471", 1818, 280,
            "Scientist Victor Frankenstein creates sentient life and faces the consequences of his ambition."
        ),
        (
            "A Brief History of Time", "Stephen", "Hawking", "English", "Science",
            "9780553380163", 1988, 212,
            "An accessible tour of black holes, the Big Bang, time travel, and the laws governing the cosmos."
        ),
        (
            "Sapiens", "Yuval Noah", "Harari", "English", "History",
            "9780062316097", 2011, 464,
            "A sweeping narrative of humankind from the Stone Age to the modern era."
        ),
    ]

    bookIds = []
    for title, firstName, lastName, language, genre, isbn, year, pages, desc in starterBooks:
        bookId = generate_book_id(cursor, lastName)
        author = f"{firstName} {lastName}".strip()
        coverUrl = f"https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg" if isbn else ""

        cursor.execute(
            """
            INSERT INTO books (
                bookId, title, author, language, genre,
                isbn, publishYear, pageCount, description, coverPath,
                isBorrowed, isProtected, addedDate
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?)
            """,
            (bookId, title, author, language, genre, isbn, year, pages, desc, coverUrl, todayStr),
        )
        bookIds.append(bookId)

    # 4. Seed Sample Borrow Records (1 returned, 1 active on-time, 1 active overdue)
    pastBorrow = todayDate - timedelta(days=25)
    pastDue = pastBorrow + timedelta(days=loanDays)
    pastReturn = pastBorrow + timedelta(days=9)
    cursor.execute(
        """
        INSERT INTO borrow_history (bookId, memberId, borrowDate, dueDate, returnDate, fineAmount, finePaid)
        VALUES (?, ?, ?, ?, ?, 0.0, 0)
        """,
        (bookIds[0], memberOneId, pastBorrow.isoformat(), pastDue.isoformat(), pastReturn.isoformat()),
    )

    activeBorrow = todayDate - timedelta(days=4)
    activeDue = activeBorrow + timedelta(days=loanDays)
    cursor.execute("UPDATE books SET isBorrowed = 1 WHERE bookId = ?", (bookIds[4],))
    cursor.execute(
        """
        INSERT INTO borrow_history (bookId, memberId, borrowDate, dueDate)
        VALUES (?, ?, ?, ?)
        """,
        (bookIds[4], memberOneId, activeBorrow.isoformat(), activeDue.isoformat()),
    )

    overdueBorrow = todayDate - timedelta(days=20)
    overdueDue = overdueBorrow + timedelta(days=loanDays)
    cursor.execute("UPDATE books SET isBorrowed = 1 WHERE bookId = ?", (bookIds[5],))
    cursor.execute(
        """
        INSERT INTO borrow_history (bookId, memberId, borrowDate, dueDate)
        VALUES (?, ?, ?, ?)
        """,
        (bookIds[5], memberTwoId, overdueBorrow.isoformat(), overdueDue.isoformat()),
    )

    # 5. Seed 1 Active Reservation (Rohan reserved Dune while Alice has it)
    cursor.execute(
        """
        INSERT INTO reservations (bookId, memberId, reservedDate, status)
        VALUES (?, ?, ?, 'active')
        """,
        (bookIds[4], memberTwoId, (todayDate - timedelta(days=1)).isoformat()),
    )

    conn.commit()
    conn.close()

    return {
        "seeded": True,
        "bookCount": len(bookIds),
        "memberCount": len(userIds),
        "librarianId": librarianId,
        "memberOneId": memberOneId,
        "memberTwoId": memberTwoId,
    }


if __name__ == "__main__":
    result = seed_demo_library()
    if result["seeded"]:
        print(f"Seeded {result['bookCount']} books and {result['memberCount']} accounts.")
        print(f"Demo Librarian -> ID: {result['librarianId']} | Password: admin123")
        print(f"Demo Member    -> ID: {result['memberOneId']} | Password: member123")
    else:
        print(result["message"])