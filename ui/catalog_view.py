import threading
import customtkinter as ctk
import theme
from core.books import (
    SORT_OPTIONS,
    get_book_details,
    get_catalog_books,
    get_filter_options,
    resolve_book_cover,
)
from core.circulation import borrow_book, get_member_borrow_eligibility
from ui.components import load_ctk_image, make_button
from core.circulation import (
    borrow_book,
    cancel_reservation,
    get_book_reservation_info,
    get_member_borrow_eligibility,
    place_reservation,
)


class CatalogView(ctk.CTkFrame):
    def __init__(
        self,
        parent,
        currentUser=None,
        settings=None,
        onNotify=None,
        onRequireLogin=None,
        onTrackDialog=None,
    ):
        super().__init__(parent, fg_color=theme.COLORS["bg_window"])
        self.currentUser = currentUser
        self.settings = settings or {}
        self.onNotify = onNotify
        self.onRequireLogin = onRequireLogin
        self.onTrackDialog = onTrackDialog
        self.searchAfterJob = None

        self.searchVar = ctk.StringVar(value="")
        self.genreVar = ctk.StringVar(value="All")
        self.languageVar = ctk.StringVar(value="All")
        self.statusVar = ctk.StringVar(value="All")
        self.sortVar = ctk.StringVar(value="Title (A-Z)")

        self._build_header()
        self._build_filter_bar()
        self._build_table_shell()

        self.searchVar.trace_add("write", self._on_search_change)
        self.refresh_catalog()

    def _notify(self, message, level="info"):
        if self.onNotify:
            self.onNotify(message, level=level)

    def _build_header(self):
        headerRow = ctk.CTkFrame(self, fg_color="transparent")
        headerRow.pack(fill="x", pady=(0, 12))

        titleCol = ctk.CTkFrame(headerRow, fg_color="transparent")
        titleCol.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            titleCol,
            text="Book Catalog",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")

        self.summaryLabel = ctk.CTkLabel(
            titleCol,
            text="Loading catalog...",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        )
        self.summaryLabel.pack(fill="x", pady=(2, 0))

        make_button(
            headerRow,
            "Reset Filters",
            self.reset_filters,
            variant="outline",
            height=34,
        ).pack(side="right", anchor="s")

    def _build_filter_bar(self):
        filterCard = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        filterCard.pack(fill="x", pady=(0, 12))

        searchRow = ctk.CTkFrame(filterCard, fg_color="transparent")
        searchRow.pack(fill="x", padx=14, pady=(12, 8))

        self.searchEntry = ctk.CTkEntry(
            searchRow,
            textvariable=self.searchVar,
            placeholder_text="Search by title, author, 7-digit Book ID, genre, or ISBN...",
            height=38,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.searchEntry.pack(side="left", fill="x", expand=True)

        options = get_filter_options()
        genreValues = ["All"] + options["genres"]
        langValues = ["All"] + options["languages"]
        statusValues = ["All", "Available", "Checked Out", "Overdue"]
        sortValues = list(SORT_OPTIONS.keys())

        dropdownRow = ctk.CTkFrame(filterCard, fg_color="transparent")
        dropdownRow.pack(fill="x", padx=14, pady=(0, 12))
        dropdownRow.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.genreMenu = self._make_filter_dropdown(
            dropdownRow, "Genre", genreValues, self.genreVar, col=0
        )
        self.languageMenu = self._make_filter_dropdown(
            dropdownRow, "Language", langValues, self.languageVar, col=1
        )
        self.statusMenu = self._make_filter_dropdown(
            dropdownRow, "Status", statusValues, self.statusVar, col=2
        )
        self.sortMenu = self._make_filter_dropdown(
            dropdownRow, "Sort By", sortValues, self.sortVar, col=3
        )

    def _make_filter_dropdown(self, parent, labelText, values, variable, col):
        padX = (0, 6) if col == 0 else ((6, 0) if col == 3 else (6, 6))
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=0, column=col, sticky="ew", padx=padX)

        ctk.CTkLabel(
            box,
            text=labelText,
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x", pady=(0, 3))

        menu = ctk.CTkOptionMenu(
            box,
            values=values,
            variable=variable,
            command=lambda _choice: self.refresh_catalog(),
            height=32,
            corner_radius=theme.LAYOUT["corner_radius"],
            fg_color=theme.COLORS["bg_subtle"],
            button_color=theme.COLORS["secondary"],
            button_hover_color=theme.COLORS["secondary_hover"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("small", "bold"),
        )
        menu.pack(fill="x")
        return menu

    def _build_table_shell(self):
        tableCard = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        tableCard.pack(fill="both", expand=True)

        headerBar = ctk.CTkFrame(
            tableCard,
            fg_color=theme.COLORS["bg_sidebar"],
            corner_radius=0,
            height=38,
        )
        headerBar.pack(fill="x", padx=2, pady=(2, 0))
        headerBar.grid_propagate(False)
        self._configure_table_columns(headerBar)

        headers = [
            (0, "Book ID", "w"),
            (1, "Title & Copy", "w"),
            (2, "Author", "w"),
            (3, "Genre", "w"),
            (4, "Language", "w"),
            (5, "Status", "center"),
            (6, "Details", "center"),
        ]
        for colIndex, titleText, anchor in headers:
            ctk.CTkLabel(
                headerBar,
                text=titleText,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=colIndex, sticky="ew", padx=8, pady=8)

        self.tableScroll = ctk.CTkScrollableFrame(
            tableCard,
            fg_color=theme.COLORS["bg_surface"],
            corner_radius=0,
        )
        self.tableScroll.pack(fill="both", expand=True, padx=2, pady=2)

    def _configure_table_columns(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=230, weight=4)
        frame.grid_columnconfigure(2, minsize=140, weight=2)
        frame.grid_columnconfigure(3, minsize=95, weight=1)
        frame.grid_columnconfigure(4, minsize=85, weight=1)
        frame.grid_columnconfigure(5, minsize=110, weight=1)
        frame.grid_columnconfigure(6, minsize=90, weight=0)

    def _on_search_change(self, *_args):
        if self.searchAfterJob is not None:
            self.after_cancel(self.searchAfterJob)
        self.searchAfterJob = self.after(180, self.refresh_catalog)

    def reset_filters(self):
        self.searchVar.set("")
        self.genreVar.set("All")
        self.languageVar.set("All")
        self.statusVar.set("All")
        self.sortVar.set("Title (A-Z)")
        self.refresh_catalog()

    def refresh_catalog(self):
        if self.searchAfterJob is not None:
            self.after_cancel(self.searchAfterJob)
            self.searchAfterJob = None

        data = get_catalog_books(
            searchQuery=self.searchVar.get(),
            genreFilter=self.genreVar.get(),
            languageFilter=self.languageVar.get(),
            statusFilter=self.statusVar.get(),
            sortBy=self.sortVar.get(),
        )
        booksList = data["books"]
        totalCount = data["totalCatalogCount"]
        availableCount = data["totalAvailableCount"]

        self.summaryLabel.configure(
            text=(
                f"Showing {len(booksList)} of {totalCount} copies  •  "
                f"{availableCount} currently available on the shelves"
            )
        )

        for child in self.tableScroll.winfo_children():
            child.destroy()

        if not booksList:
            emptyMsg = (
                "No books are in the catalog yet. Sign in as a Librarian to register your first book."
                if totalCount == 0
                else "No books matched your current search or filters."
            )
            ctk.CTkLabel(
                self.tableScroll,
                text=emptyMsg,
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        for idx, book in enumerate(booksList):
            self._render_book_row(book, idx)

    def _render_book_row(self, book, rowIndex):
        rowBg = theme.COLORS["bg_surface"] if rowIndex % 2 == 0 else theme.COLORS["bg_subtle"]

        rowFrame = ctk.CTkFrame(
            self.tableScroll,
            fg_color=rowBg,
            corner_radius=6,
        )
        rowFrame.pack(fill="x", pady=2)
        self._configure_table_columns(rowFrame)

        ctk.CTkLabel(
            rowFrame,
            text=book["bookId"],
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["accent"],
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

        titleCell = ctk.CTkFrame(rowFrame, fg_color="transparent")
        titleCell.grid(row=0, column=1, sticky="ew", padx=8, pady=8)

        ctk.CTkLabel(
            titleCell,
            text=book["title"],
            font=theme.get_font("body", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            wraplength=260,
            justify="left",
        ).pack(anchor="w")

        if book["totalCopies"] > 1:
            copyText = (
                f"Copy {book['copyIndex']} of {book['totalCopies']}  "
                f"({book['availableCopies']} avail.)"
            )
            ctk.CTkLabel(
                titleCell,
                text=f" {copyText} ",
                font=theme.get_font("small", "bold"),
                fg_color=theme.COLORS["secondary"],
                text_color=theme.COLORS["secondary_text"],
                corner_radius=6,
            ).pack(anchor="w", pady=(3, 0))

        ctk.CTkLabel(
            rowFrame,
            text=book["author"],
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            wraplength=160,
            justify="left",
        ).grid(row=0, column=2, sticky="ew", padx=8, pady=10)

        ctk.CTkLabel(
            rowFrame,
            text=book["genre"],
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).grid(row=0, column=3, sticky="ew", padx=8, pady=10)

        ctk.CTkLabel(
            rowFrame,
            text=book["language"],
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).grid(row=0, column=4, sticky="ew", padx=8, pady=10)

        if not book["isBorrowed"]:
            statusText = "Available"
            pillBg = theme.COLORS["success_bg"]
            pillFg = theme.COLORS["success"]
        elif book["isOverdue"]:
            statusText = "Overdue"
            pillBg = theme.COLORS["danger_bg"]
            pillFg = theme.COLORS["danger"]
        else:
            statusText = "Checked Out"
            pillBg = theme.COLORS["warning_bg"]
            pillFg = theme.COLORS["warning"]

        statusHolder = ctk.CTkFrame(rowFrame, fg_color="transparent")
        statusHolder.grid(row=0, column=5, padx=6, pady=8)

        ctk.CTkLabel(
            statusHolder,
            text=f"  {statusText}  ",
            font=theme.get_font("small", "bold"),
            fg_color=pillBg,
            text_color=pillFg,
            corner_radius=999,
            height=24,
        ).pack()

        make_button(
            rowFrame,
            "View",
            lambda bid=book["bookId"]: self.open_book_details(bid),
            variant="outline",
            width=72,
            height=30,
        ).grid(row=0, column=6, padx=8, pady=8)

    def open_book_details(self, bookId):
        details = get_book_details(bookId)
        if details is None:
            return

        dialog = BookDetailsDialog(
            self.winfo_toplevel(),
            book=details,
            currentUser=self.currentUser,
            settings=self.settings,
            onBorrowComplete=self._on_borrow_complete,
            onRequireLogin=self._request_login_for_borrow,
        )
        if self.onTrackDialog is not None:
            self.onTrackDialog(dialog)

    def _on_borrow_complete(self, message, level="success"):
        self.refresh_catalog()
        self._notify(message, level=level)

    def _request_login_for_borrow(self, bookTitle, actionWord="borrow"):
        if self.onRequireLogin:
            self.onRequireLogin(
                promptTitle=f"Sign In to {actionWord.capitalize()}",
                promptSubtitle=f"Sign in with your Member ID to {actionWord} '{bookTitle}'.",
                afterLoginPage="catalog",
            )


class BookDetailsDialog(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        book,
        currentUser=None,
        settings=None,
        onBorrowComplete=None,
        onRequireLogin=None,
    ):
        super().__init__(parent)
        self.book = book
        self.currentUser = currentUser
        self.settings = settings or {}
        self.onBorrowComplete = onBorrowComplete
        self.onRequireLogin = onRequireLogin
        self.coverRef = None

        self.title(f"Dewey — {book['title']}")
        self.geometry("720x580")
        self.minsize(650, 510)
        self.configure(fg_color=theme.COLORS["bg_window"])
        self.transient(parent)
        self.grab_set()

        outerCard = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        outerCard.pack(fill="both", expand=True, padx=20, pady=20)

        body = ctk.CTkFrame(outerCard, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(20, 10))
        body.grid_columnconfigure(0, weight=0)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self._build_cover_column(body)
        self._build_info_column(body)
        self._build_footer(outerCard)

        self.after(80, self._focus_dialog)
        self._load_cover_async()

    def _focus_dialog(self):
        if self.winfo_exists():
            self.lift()

    def _build_cover_column(self, parent):
        leftCol = ctk.CTkFrame(parent, fg_color="transparent")
        leftCol.grid(row=0, column=0, sticky="n", padx=(0, 20))

        self.coverBox = ctk.CTkFrame(
            leftCol,
            width=170,
            height=250,
            fg_color=theme.COLORS["bg_subtle"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.coverBox.pack()
        self.coverBox.pack_propagate(False)

        self.coverLabel = ctk.CTkLabel(
            self.coverBox,
            text=f"{self.book['title']}\n\n— {self.book['author']} —",
            font=theme.get_font("subheading", "bold"),
            text_color=theme.COLORS["text_muted"],
            wraplength=145,
            justify="center",
        )
        self.coverLabel.pack(fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(
            leftCol,
            text=f"ID: {self.book['bookId']}",
            font=theme.get_font("body", "bold"),
            fg_color=theme.COLORS["secondary"],
            text_color=theme.COLORS["secondary_text"],
            corner_radius=theme.LAYOUT["corner_radius"],
            height=30,
        ).pack(fill="x", pady=(10, 0))

    def _build_info_column(self, parent):
        infoScroll = ctk.CTkScrollableFrame(
            parent,
            fg_color=theme.COLORS["bg_surface"],
        )
        infoScroll.grid(row=0, column=1, sticky="nsew")

        badgeRow = ctk.CTkFrame(infoScroll, fg_color="transparent")
        badgeRow.pack(fill="x", pady=(0, 8))

        activeLoan = self.book["activeLoan"]
        if not self.book["isBorrowed"]:
            statusText = "Available"
            sBg, sFg = theme.COLORS["success_bg"], theme.COLORS["success"]
        elif activeLoan and activeLoan["isOverdue"]:
            statusText = f"Overdue ({activeLoan['daysOverdue']}d)"
            sBg, sFg = theme.COLORS["danger_bg"], theme.COLORS["danger"]
        else:
            statusText = "Checked Out"
            sBg, sFg = theme.COLORS["warning_bg"], theme.COLORS["warning"]

        ctk.CTkLabel(
            badgeRow,
            text=f"  {statusText}  ",
            font=theme.get_font("small", "bold"),
            fg_color=sBg,
            text_color=sFg,
            corner_radius=999,
            height=24,
        ).pack(side="left", padx=(0, 6))

        copySummary = (
            f"  Copy {self.book['copyIndex']} of {self.book['totalCopies']}  "
            if self.book["totalCopies"] > 1
            else "  Single Copy  "
        )
        ctk.CTkLabel(
            badgeRow,
            text=copySummary,
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["bg_subtle"],
            text_color=theme.COLORS["text_main"],
            corner_radius=999,
            height=24,
        ).pack(side="left", padx=(0, 6))

        if self.book["activeReservationsCount"] > 0:
            ctk.CTkLabel(
                badgeRow,
                text=f"  {self.book['activeReservationsCount']} Hold(s)  ",
                font=theme.get_font("small", "bold"),
                fg_color=theme.COLORS["warning_bg"],
                text_color=theme.COLORS["warning"],
                corner_radius=999,
                height=24,
            ).pack(side="left")

        ctk.CTkLabel(
            infoScroll,
            text=self.book["title"],
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            justify="left",
            wraplength=410,
        ).pack(fill="x", pady=(2, 2))

        ctk.CTkLabel(
            infoScroll,
            text=f"by {self.book['author']}",
            font=theme.get_font("subheading"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x", pady=(0, 12))

        metaCard = ctk.CTkFrame(
            infoScroll,
            fg_color=theme.COLORS["bg_subtle"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        metaCard.pack(fill="x", pady=(0, 12))
        metaCard.grid_columnconfigure((0, 1, 2), weight=1)

        metaItems = [
            ("Genre", self.book["genre"] or "—"),
            ("Language", self.book["language"] or "—"),
            ("Published", str(self.book["publishYear"]) if self.book["publishYear"] else "—"),
            ("Pages", str(self.book["pageCount"]) if self.book["pageCount"] else "—"),
            ("ISBN", self.book["isbn"] or "—"),
            ("Added", self.book["addedDate"] or "—"),
        ]
        for idx, (labelText, valueText) in enumerate(metaItems):
            r = idx // 3
            c = idx % 3
            cell = ctk.CTkFrame(metaCard, fg_color="transparent")
            cell.grid(row=r, column=c, sticky="ew", padx=10, pady=8)

            ctk.CTkLabel(
                cell,
                text=labelText.upper(),
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).pack(fill="x")
            ctk.CTkLabel(
                cell,
                text=valueText,
                font=theme.get_font("body", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
            ).pack(fill="x")

        ctk.CTkLabel(
            infoScroll,
            text="About This Book",
            font=theme.get_font("body", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", pady=(2, 4))

        description = self.book["description"].strip() or "No description recorded for this book."
        ctk.CTkLabel(
            infoScroll,
            text=description,
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=410,
        ).pack(fill="x", pady=(0, 12))

        statusBox = ctk.CTkFrame(
            infoScroll,
            fg_color=theme.COLORS["bg_window"],
            border_color=theme.COLORS["border"],
            border_width=1,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        statusBox.pack(fill="x", pady=(0, 6))

        if not self.book["isBorrowed"]:
            loanDays = self.settings.get("loanDays", 14)
            statusDetail = f"On the shelf and ready for self-checkout ({loanDays}-day loan)."
            if self.book["totalCopies"] > 1:
                statusDetail += (
                    f"\n{self.book['availableCopies']} of {self.book['totalCopies']} "
                    "copies of this title are currently available."
                )
        elif activeLoan is not None:
            statusDetail = f"Currently checked out. Due back on {activeLoan['dueDate']}."
            if activeLoan["isOverdue"]:
                statusDetail += f" (Overdue by {activeLoan['daysOverdue']} day(s))"
            if self.currentUser and self.currentUser["role"] == "librarian":
                statusDetail += (
                    f"\nBorrowed by: {activeLoan['memberName']} ({activeLoan['memberId']})"
                )
        else:
            statusDetail = "Currently marked as checked out."

        ctk.CTkLabel(
            statusBox,
            text=statusDetail,
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            justify="left",
            wraplength=390,
        ).pack(fill="x", padx=12, pady=10)

    def _build_footer(self, parent):
        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(6, 16))

        self.actionNoteLabel = ctk.CTkLabel(
            footer,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=370,
        )
        self.actionNoteLabel.pack(side="left", fill="x", expand=True, padx=(0, 12))

        make_button(
            footer,
            "Close",
            self.destroy,
            variant="outline",
            width=95,
            height=36,
        ).pack(side="right")

        if self.currentUser and self.currentUser["role"] == "librarian":
                    self.actionNoteLabel.configure(
                        text="Librarian view — self-borrowing and reservations are for Member cards only."
                    )
                    return

        memberId = self.currentUser["memberId"] if self.currentUser else None
        resInfo = get_book_reservation_info(self.book["bookId"], memberId=memberId)

        if not self.book["isBorrowed"]:
            if self.currentUser is None:
                if resInfo["activeCount"] > 0:
                    self.actionNoteLabel.configure(
                        text="On hold for a reserved member. Sign in if you are next in line."
                    )
                else:
                    self.actionNoteLabel.configure(
                        text="Sign in with your Member ID to borrow this copy at the kiosk."
                    )
                make_button(
                    footer,
                    "Sign In to Borrow",
                    lambda: self._handle_guest_action("borrow"),
                    variant="primary",
                    width=165,
                    height=36,
                ).pack(side="right", padx=(0, 8))
                return

            # Copy is on the shelf, but reserved by someone else first in queue
            if resInfo["firstMemberId"] and resInfo["firstMemberId"] != memberId:
                if resInfo["userReservation"] is not None:
                    self.actionNoteLabel.configure(
                        text=f"Held for #1 in queue. You are #{resInfo['userPosition']} in line.",
                        text_color=theme.COLORS["warning"],
                    )
                    make_button(
                        footer,
                        "Cancel Hold",
                        lambda rid=resInfo["userReservation"]["reservationId"]: self._handle_cancel_hold(rid),
                        variant="outline",
                        width=130,
                        height=36,
                    ).pack(side="right", padx=(0, 8))
                else:
                    self.actionNoteLabel.configure(
                        text="Currently held for another member. You can join the waitlist.",
                        text_color=theme.COLORS["warning"],
                    )
                    make_button(
                        footer,
                        "Join Waitlist",
                        self._handle_reserve,
                        variant="secondary",
                        width=135,
                        height=36,
                    ).pack(side="right", padx=(0, 8))
                return

            eligibility = get_member_borrow_eligibility(memberId)
            if eligibility["canBorrow"]:
                if resInfo["firstMemberId"] == memberId:
                    self.actionNoteLabel.configure(
                        text="Your reserved copy is ready! Claim and check it out now.",
                        text_color=theme.COLORS["success"],
                    )
                    btnText = "Claim & Borrow"
                else:
                    self.actionNoteLabel.configure(
                        text=(
                            f"Borrowing as {self.currentUser['name']} "
                            f"({eligibility['activeCount']}/{eligibility['maxBorrowLimit']} active loans)"
                        ),
                        text_color=theme.COLORS["success"],
                    )
                    btnText = "Borrow Book"

                make_button(
                    footer,
                    btnText,
                    self._handle_borrow,
                    variant="primary",
                    width=145,
                    height=36,
                ).pack(side="right", padx=(0, 8))
            else:
                self.actionNoteLabel.configure(
                    text=f"Cannot borrow: {eligibility['reasons'][0]}",
                    text_color=theme.COLORS["danger"],
                )
                blockedBtn = make_button(
                    footer,
                    "Borrow Blocked",
                    lambda: None,
                    variant="secondary",
                    width=145,
                    height=36,
                )
                blockedBtn.configure(state="disabled")
                blockedBtn.pack(side="right", padx=(0, 8))
        else:
            # Book is currently checked out -> reservation flow
            if self.currentUser is None:
                self.actionNoteLabel.configure(
                    text="Checked out. Sign in with your Member ID to reserve the next return."
                )
                make_button(
                    footer,
                    "Sign In to Reserve",
                    lambda: self._handle_guest_action("reserve"),
                    variant="secondary",
                    width=165,
                    height=36,
                ).pack(side="right", padx=(0, 8))
            elif resInfo["isCurrentBorrower"]:
                self.actionNoteLabel.configure(
                    text="You currently have this copy checked out.",
                    text_color=theme.COLORS["accent"],
                )
            elif resInfo["userReservation"] is not None:
                self.actionNoteLabel.configure(
                    text=f"You are #{resInfo['userPosition']} in the reservation queue for this copy.",
                    text_color=theme.COLORS["warning"],
                )
                make_button(
                    footer,
                    "Cancel Hold",
                    lambda rid=resInfo["userReservation"]["reservationId"]: self._handle_cancel_hold(rid),
                    variant="outline",
                    width=130,
                    height=36,
                ).pack(side="right", padx=(0, 8))
            else:
                queueMsg = (
                    "Checked out — no one is in the waitlist yet."
                    if resInfo["activeCount"] == 0
                    else f"Checked out — {resInfo['activeCount']} member(s) ahead in queue."
                )
                self.actionNoteLabel.configure(text=queueMsg)
                make_button(
                    footer,
                    "Place Hold",
                    self._handle_reserve,
                    variant="primary",
                    width=135,
                    height=36,
                ).pack(side="right", padx=(0, 8))

    def _handle_guest_action(self, actionWord):
        title = self.book["title"]
        self.destroy()
        if self.onRequireLogin:
            self.onRequireLogin(title, actionWord)

    def _handle_borrow(self):
        ok, msg, _info = borrow_book(self.book["bookId"], self.currentUser["memberId"])
        if not ok:
            self.actionNoteLabel.configure(text=msg, text_color=theme.COLORS["danger"])
            return

        self.destroy()
        if self.onBorrowComplete:
            self.onBorrowComplete(msg, level="success")

    def _handle_reserve(self):
        ok, msg = place_reservation(self.book["bookId"], self.currentUser["memberId"])
        if not ok:
            self.actionNoteLabel.configure(text=msg, text_color=theme.COLORS["danger"])
            return

        self.destroy()
        if self.onBorrowComplete:
            self.onBorrowComplete(msg, level="success")

    def _handle_cancel_hold(self, reservationId):
        ok, msg = cancel_reservation(
            reservationId,
            actingMemberId=self.currentUser["memberId"],
            isLibrarian=(self.currentUser["role"] == "librarian"),
        )
        if not ok:
            self.actionNoteLabel.configure(text=msg, text_color=theme.COLORS["danger"])
            return

        self.destroy()
        if self.onBorrowComplete:
            self.onBorrowComplete(msg, level="info")

    def _load_cover_async(self):
        bookId = self.book["bookId"]
        coverPath = self.book.get("coverPath", "")

        def worker():
            localPath = resolve_book_cover(bookId, coverPath)
            if not localPath:
                localPath = theme.get_asset_path("default_cover")
            if localPath and self.winfo_exists():
                self.after(0, lambda p=localPath: self._apply_cover_image(p))

        threading.Thread(target=worker, daemon=True).start()

    def _apply_cover_image(self, imagePath):
        if not self.winfo_exists():
            return
        coverImg = load_ctk_image(imagePath, (164, 244))
        if coverImg is not None:
            self.coverRef = coverImg
            self.coverLabel.configure(text="", image=coverImg)