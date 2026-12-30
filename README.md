# Dewey: Desktop Library Management & Kiosk Software

Dewey is a desktop app for running a library from a local computer or a kiosk screen. It's written in Python with CustomTkinter and SQLite, so there's no web server to set up.

The app has two modes:

* **Member Kiosk Mode (default).** Anyone can walk up and search the catalog. After logging in with a Member ID (`MEMxxx`), they can borrow or reserve books, check their account, or play the Library Quiz. After 60 seconds of inactivity, Dewey logs them out and returns to the kiosk screen.
* **Librarian Desk Mode.** Signing in with a Librarian ID (`LIBxxx`) lets you add, edit and remove books, mark returns, renew loans, settle fines, manage members and change library rules.

## Why I Built Dewey

I was reading the 12th book of A Series of Unfortunate Events (The Penultimate Peril) when I learned about the Dewey Decimal System. I found it so interesting that I went and researched it, and it turned out to be really cool.

Around the same time, my school computer project was due, so I decided to make a library management system. It started out very small. Then I saw Hack Club's BattleTown program and decided to turn it into something fully fledged. I tried building it as a website, but about 10% of the way in I realized that might not be my thing, so I switched to desktop software.

I wouldn't call this the best thing in the world, or even my greatest project, but it's one of my major ones and I'll keep it close to my heart. The idea, the whole book ID system and almost 90% of the features are my own ideas. I'm very proud that I didn't use AI to come up with them.

## Quick Start for Reviewers

If there's no `library.db` when Dewey starts, the First-Run Setup Wizard opens with two options.

### Option A: Launch Demo Library (fastest way to test everything)

Click **Launch Demo Library** to load sample data:

* 12 books, including 2 copies of *A Good Girl's Guide to Murder* so you can see the Copy Count badges.
* 1 returned loan, 1 active on-time loan (*Dune*, `MEM001`), 1 overdue loan (*1984*, `MEM002`) and 1 active reservation (*Dune*, reserved by `MEM002`).
* Demo Quick-Fill buttons in the Sign In dialog, so you don't have to remember these logins:

| Role | Account ID | Password | What to test |
| ----- | ----- | ----- | ----- |
| Head Librarian | `LIB001` | `admin123` | Circulation & Fines Desk (returns, renewals, hold alerts, marking fines paid), Manage Books (Open Library auto-fill, multi-copy add, safe delete), Library Settings and Member Directory. |
| Member (good standing) | `MEM001` | `member123` | Borrow an available book, place or cancel a hold on a checked-out book, look through the My Account tabs. |
| Member (overdue) | `MEM002` | `member123` | Try to borrow a book and you'll be blocked for being overdue. Return *1984* as `LIB001` to create an unpaid fine, see that it blocks borrowing too, then mark it paid. |

### Option B: Set Up a Fresh Library

Click **Set Up a New Library** to choose your own library name, currency (`$`, `₹`, `€`, `£`), loan window, borrow limit, daily fine rate, idle auto-logout timer and Head Librarian (`LIB001`) account.

To get back to the Setup Wizard later, delete `library.db` from the app folder and relaunch.

## Book and Account IDs

Every book copy and every account gets a permanent, readable ID.

### Book IDs (7 digits, `AABBCCC`)

The first four digits come from the first two letters of the author's last name, using each letter's position in the alphabet (`A = 01` through `Z = 26`):

* `AA` is the first letter (`A` is `01`, `H` is `08`).
* `BB` is the second letter (`U` is `21`, `E` is `05`), or `00` if the name is a single letter.
* `CCC` is a copy number for that prefix, counting up from `001` to `999`.

For example:

* Jane **Au**sten: `A (01)` + `U (21)` + `001` = `0121001`
* Frank **He**rbert: `H (08)` + `E (05)` + `001` = `0805001`

Dewey keeps a count for each prefix in a `prefix_counters` table. If you remove a copy from the catalog, its ID is retired and never given to another book.

### Account IDs (`MEMxxx` and `LIBxxx`)

Members are numbered from `MEM001` and librarians from `LIB001`, assigned automatically. Passwords are salted and hashed with `werkzeug.security`, never stored as plain text.

## Features

* **Catalog search.** Results update as you type, searching title, author, Book ID, genre and ISBN. You can filter by genre, language and status, and sort the list. Books show Copy Count badges (`Copy 1 of 2`), and the Book Details window shows covers cached for offline use.
* **Book management.** Add 1–20 copies at once, with a live preview of the `AABB` prefix. Look up a book by ISBN or title through the Open Library API to fill in its details, synopsis and cover. Editing a book doesn't change its ID. You can't remove a book that's checked out, reserved or demo-protected.
* **Circulation.** Members borrow books themselves, but not if they've hit the borrow limit, have something overdue or owe a fine. Only librarians can return or renew. Late fines are calculated on return. A loan can't be renewed if it's overdue, out of renewals or reserved. Reservations are queued, and the librarian gets an alert when a held book comes back.
* **Renewing and reserving.** Renewing a book adds 7 more days to the loan, and by default you can only do this once. Reserving is for a book someone else has borrowed: when it's returned, only the person who reserved it can take it.
* **Separate roles.** Librarian accounts can't borrow. Members get a My Account page with their loans, reservations (with a Claim & Borrow button when a book is ready), fines and reading history.

## Hack Club Battle Town Quests

### 1. Ad Break (+5%)

The **AD BREAK** card is at the bottom of the left sidebar. **Next →** cycles through 4 made-up library products: *Shush-O-Matic 3000*, *Eau de 1894 Dust Spray*, *PageTurn™ Pro Turbo* and *ExcuseBot Pocket Ed.* Click **View Ridiculous Ad** for the full spoof listing, with silly specs, fake reviews and a joke checkout button.

### 2. Library Quiz Show (+15%)

Open **Library Quiz** from the left sidebar (no sign-in needed), pick 5, 8 or 10 questions and click **Start Quiz Show**.

Some questions are built from the books in your `library.db` (author, genre, publish year and decoding the `AABB` part of a Book ID), mixed with built-in library and literature trivia. There's a progress bar, a live score and streak counter, an explanation after each answer, and a final summary with your rank and a recap of every answer.

## How to Run Dewey

### Windows app (itch.io or GitHub Releases)

* GitHub Releases: `[Link coming soon]`
* itch.io: `[Link coming soon]`

1. Download `Dewey-Windows.zip` and extract it.
2. Double-click `Dewey.exe` in the extracted folder.
3. The build isn't code-signed, so Windows may say "Windows protected your PC." Click **More info → Run anyway**.

## Project Structure

```
Dewey/
├── main.py                  # App entry point (Setup Wizard vs. Main Window)
├── theme.py                 # Colors, fonts, layout and asset paths
├── requirements.txt
├── assets/                  # Logos, icons, default cover and cached book covers
├── core/                    # Business logic (pure Python + SQLite)
│   ├── database.py          # Schema, settings and permanent ID generators
│   ├── auth.py              # Password hashing, login, signup and member directory
│   ├── books.py             # Catalog queries, CRUD, cover cache and Open Library API
│   ├── circulation.py       # Borrow checks, returns, renewals, fines and holds
│   ├── quiz.py              # Quiz generator (catalog questions and trivia)
│   └── seed.py              # Demo Library seeder
└── ui/                      # CustomTkinter screens and reusable components
    ├── app_window.py        # Main shell, top bar, sidebar and 60s idle timer
    ├── setup_wizard.py      # First-run New Library vs. Demo Library screen
    ├── catalog_view.py      # Kiosk catalog table, filters and Book Details window
    ├── account_view.py      # Member loans, holds, fines and borrow history
    ├── librarian_desk.py    # Returns, renewals, unpaid fines and hold alerts
    ├── librarian_books.py   # Add/edit/remove books and Open Library lookup
    ├── librarian_settings.py# Library rules and member directory
    ├── quiz_view.py         # Library Quiz Show screen
    ├── ad_widget.py         # Sidebar Ad Break card and spoof ad window
    └── components.py        # Buttons, toasts and login/signup/confirm dialogs
```