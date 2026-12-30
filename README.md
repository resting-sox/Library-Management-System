# Dewey — Desktop Library Management & Kiosk Software

**Dewey** is a standalone Python desktop application built with CustomTkinter and SQLite that allows any library owner to manage their own library from local computers or kiosk displays—no web server or HTML required.

It runs as a single desktop application with two seamless modes:

* **Member Kiosk Mode (Default):** Anyone walking up to a display can browse and search the catalog immediately, log in with their Member ID (`MEMxxx`) to self-borrow or reserve books, check their account, or play the Library Quiz. An automatic **60-second inactivity timer** logs users out and resets the screen to Kiosk Mode.

* **Librarian Desk Mode:** Signing in with a Librarian ID (`LIBxxx`) unlocks full library management—registering books with Open Library auto-fill, editing/safely removing copies, marking returns, renewing loans, settling overdue fines, managing members, and customizing library rules.

## Quick Start for Reviewers

When you launch Dewey for the first time (with no `library.db` present), the **First-Run Setup Wizard** opens automatically with two options:

### Option A: Launch Demo Library (Fastest Way to Test Everything)

Click **Launch Demo Library** to immediately seed a ready-to-test sample library containing:

* **12 pre-cataloged books** (including 2 copies of *A Good Girl's Guide to Murder* to demonstrate Copy Count badges).

* **1 returned loan**, **1 active on-time loan** (*Dune* → `MEM001`), **1 overdue loan** (*1984* → `MEM002`), and **1 active reservation** (*Dune* reserved by `MEM002`).

* **Demo Quick-Fill buttons** inside the Sign In dialog so you don't have to memorize credentials:

| Role | Account ID | Password | What to Test | 
| ----- | ----- | ----- | ----- | 
| **Head Librarian** | `LIB001` | `admin123` | Circulation & Fines Desk (returns, renewals, hold alerts, marking fines paid), Manage Books (Open Library auto-fill, multi-copy add, safe delete), Library Settings & Member Directory. | 
| **Member (Good Standing)** | `MEM001` | `member123` | Self-borrow an available book, place/cancel a hold on a checked-out book, view **My Account** tabs. | 
| **Member (Overdue)** | `MEM002` | `member123` | Try borrowing a book to see the automatic **overdue borrow block**; return *1984* as `LIB001` to trigger an unpaid fine and see the **unpaid fine block**, then mark it paid. | 

### Option B: Set Up a Fresh Library

Click **Set Up a New Library** on the welcome screen to configure your own Library Name, Currency (`$`, `₹`, `€`, `£`), Loan Window, Borrow Limit, Daily Fine Rate, Idle Auto-Logout timer, and Head Librarian (`LIB001`) account from scratch.

*(To return to the Setup Wizard at any time, simply delete `library.db` in the app folder and relaunch Dewey.)*

## How Dewey's Code System Works

Dewey assigns permanent, human-readable IDs to every book copy and account:

### 1. 7-Digit Book IDs (`AABBCCC`)

Every physical copy registered in the library gets a unique 7-digit ID based on the **first two letters of the author's filing last name** (`A = 01` through `Z = 26`):

* **`AA`** — Alphabet position of the 1st letter of the author's last name (e.g., `A` → `01`, `H` → `08`).

* **`BB`** — Alphabet position of the 2nd letter of the author's last name (e.g., `U` → `21`, `E` → `05`; `00` if single-letter).

* **`CCC`** — 3-digit sequential copy number (`001`–`999`) for that prefix.

**Examples:**

* Jane **Au**sten → `A (01)` + `U (21)` + `001` = **`0121001`**

* Frank **He**rbert → `H (08)` + `E (05)` + `001` = **`0805001`**

**Permanent ID Retirement:** Dewey tracks every prefix in a dedicated `prefix_counters` table. If a book copy is removed from the catalog, its 7-digit ID is **permanently retired** and will never be reused for future books.

### 2. Account IDs (`MEMxxx` & `LIBxxx`)

* **Members** are automatically assigned sequential IDs starting at **`MEM001`**.

* **Librarians** are automatically assigned sequential IDs starting at **`LIB001`**.

* Passwords are never stored in plain text—all accounts use salted password hashing via `werkzeug.security`.

## Core Features

* **Kiosk Catalog & Live Search:** Instant search across Title, Author, 7-digit Book ID, Genre, and ISBN, paired with Genre, Language, Status, and Sort filters, Copy Count badges (`Copy 1 of 2`), and a Book Details modal with cached offline covers.

* **Librarian Book Management:** Register 1–20 copies at once with live `AABB` prefix preview, **Open Library API** lookup (auto-fills metadata, synopsis, and cover art by ISBN or title), edit metadata without altering permanent IDs, and safe removal guards (blocks removing checked-out, reserved, or demo-protected books).

* **Circulation Engine:** Member self-borrowing with automatic borrow-limit, overdue, and unpaid-fine blocks; Librarian-only returns with automatic late fine calculation; Librarian-only renewals (blocked if overdue, maxed out, or reserved); and reservation queues with hold alerts on return.

* **Role Separation:** Librarian accounts are strictly for management (no borrowing or personal loan clutter), while Members have a dedicated **My Account** dashboard for active loans, reservations (with one-click **Claim & Borrow** when ready), fines, and reading history.

## Hack Club Battle Town Quests Included

### 1. Ad Break (+5%)

* Look at the bottom of the left sidebar for the **AD BREAK** bulletin card.

* Click **Next →** to cycle through 4 ridiculous made-up library products (*Shush-O-Matic 3000*, *Eau de 1894 Dust Spray*, *PageTurn™ Pro Turbo*, and *ExcuseBot Pocket Ed.*).

* Click **View Ridiculous Ad** to open the full spoof product modal complete with absurd specs, fake reviews, and a joke checkout button.

### 2. Library Quiz Show (+15%)

* Open **Library Quiz** from the left sidebar (available to both guests and signed-in users).

* Pick a quiz length (**5**, **8**, or **10 questions**) and click **Start Quiz Show**.

* Questions are dynamically generated from your live `library.db` catalog (author match, genre match, publish year, and **7-digit `AABB` Book ID decoding**) blended with built-in library and literature trivia.

* Features a progress bar, live score & streak counter, instant explanations after every answer, and a **Final Score Summary** with earned rank and full answer recap.

## How to Run Dewey

### Option 1: Download Standalone Windows App (itch.io / GitHub Releases)

> * **GitHub Releases:** `[Link coming soon]`
>
> * **itch.io Page:** `[Link coming soon]`

1. Download the latest `Dewey-Windows.zip` release and extract the folder.

2. Double-click **`Dewey.exe`** inside the extracted folder.

3. **Windows SmartScreen Note:** Because this is an unsigned indie desktop build, Windows may show *"Windows protected your PC."* Click **More info → Run anyway** to launch Dewey.

### Option 2: Run from Source (Windows / macOS / Linux)

Requires **Python 3.10+**.

```
# 1. Clone the repository
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Launch Dewey
python main.py

```

## Project Structure

```
Dewey/
├── main.py                  # App entry point (Setup Wizard vs. Main Window)
├── theme.py                 # Centralized colors, fonts, layout & asset paths
├── requirements.txt
├── assets/                  # Logos, icons, default cover & cached book covers
├── core/                    # Pure Python + SQLite business logic
│   ├── database.py          # Schema, settings, and permanent ID generators
│   ├── auth.py              # Password hashing, login, signup & member directory
│   ├── books.py             # Catalog queries, CRUD, cover cache & Open Library API
│   ├── circulation.py       # Borrow checks, returns, renewals, fines & holds
│   ├── quiz.py              # Dynamic catalog + trivia quiz generator
│   └── seed.py              # One-click Demo Library seeder
└── ui/                      # CustomTkinter screens & reusable components
    ├── app_window.py        # Main shell, top bar, sidebar & 60s idle timer
    ├── setup_wizard.py      # First-run New Library vs. Demo Library screen
    ├── catalog_view.py      # Kiosk catalog table, filters & Book Details modal
    ├── account_view.py      # Member loans, holds, fines & borrow history
    ├── librarian_desk.py    # Returns, renewals, unpaid fines & hold alerts
    ├── librarian_books.py   # Register/Edit/Remove books & Open Library lookup
    ├── librarian_settings.py# Live library rules & member directory
    ├── quiz_view.py         # Library Quiz Show UI
    ├── ad_widget.py         # Sidebar Ad Break card & spoof ad modal
    └── components.py        # Reusable buttons, toasts, login/signup/confirm modals

```