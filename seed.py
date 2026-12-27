from datetime import date, timedelta
from werkzeug.security import generate_password_hash
import config
from database import get_db_connection, init_db, generate_book_id, generate_member_id

def seed_databse():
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
    

