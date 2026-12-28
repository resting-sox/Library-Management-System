from flask import Flask
import config
from database import init_db, get_db_connection

app = Flask(__name__)
app.secret_key = config.secretKey

init_db()

@app.route("/")
def home():
    conn = get_db_connection()
    bookCount = conn.execute("SELECT COUNT(*) AS count FROM books").fetchone()["count"]
    memberCount = conn.execute("SELECT COUNT(*) AS count FROM members").fetchone()["count"]
    conn.close()

    return(
        f"<h1>Library Web App is Live</h1>"
        f"<p>Connected to SQLite successfully : <b>{bookCount}</b> books and <b>{memberCount}</b> accounts loaded.</p>"
    )

if __name__ == "__main__":
    app.run(debug=True)