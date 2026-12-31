import threading
from tkinter import filedialog
import customtkinter as ctk
import theme
from core.books import (
    compute_author_prefix,
    delete_book,
    extract_last_name,
    fetch_open_library_description,
    get_book_details,
    get_catalog_books,
    lookup_open_library,
    register_book,
    update_book,
)
from ui.components import ConfirmDialog, make_button


class LibrarianBooksView(ctk.CTkFrame):
    def __init__(self, parent, onNotify=None, onTrackDialog=None):
        super().__init__(parent, fg_color=theme.COLORS["bg_window"])
        self.onNotify = onNotify
        self.onTrackDialog = onTrackDialog
        self.searchAfterJob = None

        self.searchVar = ctk.StringVar(value="")
        self.statusVar = ctk.StringVar(value="All")

        self._build_header()
        self._build_toolbar()
        self._build_table_shell()

        self.searchVar.trace_add("write", self._on_search_change)
        self.refresh_table()

    def _notify(self, message, level="info"):
        if self.onNotify:
            self.onNotify(message, level=level)

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 12))

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            left,
            text="Manage Books",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")

        self.summaryLabel = ctk.CTkLabel(
            left,
            text="Loading catalog...",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        )
        self.summaryLabel.pack(fill="x", pady=(2, 0))

        make_button(
            header,
            "+ Register New Book",
            self.open_register_dialog,
            variant="primary",
            width=180,
            height=38,
        ).pack(side="right", anchor="s")

    def _build_toolbar(self):
        bar = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        bar.pack(fill="x", pady=(0, 12))

        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=12)

        ctk.CTkEntry(
            inner,
            textvariable=self.searchVar,
            placeholder_text="Filter by Book ID, title, author, genre, or ISBN...",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))

        ctk.CTkOptionMenu(
            inner,
            values=["All", "Available", "Checked Out", "Overdue", "Protected"],
            variable=self.statusVar,
            command=lambda _choice: self.refresh_table(),
            width=150,
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            fg_color=theme.COLORS["bg_subtle"],
            button_color=theme.COLORS["secondary"],
            button_hover_color=theme.COLORS["secondary_hover"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("small", "bold"),
        ).pack(side="left")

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
        self._configure_columns(headerBar)

        headers = [
            (0, "Book ID", "w"),
            (1, "Title & Copy", "w"),
            (2, "Author", "w"),
            (3, "Genre", "w"),
            (4, "Status", "center"),
            (5, "Actions", "center"),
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

    def _configure_columns(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=230, weight=4)
        frame.grid_columnconfigure(2, minsize=140, weight=2)
        frame.grid_columnconfigure(3, minsize=95, weight=1)
        frame.grid_columnconfigure(4, minsize=110, weight=1)
        frame.grid_columnconfigure(5, minsize=160, weight=0)

    def _on_search_change(self, *_args):
        if self.searchAfterJob is not None:
            self.after_cancel(self.searchAfterJob)
        self.searchAfterJob = self.after(180, self.refresh_table)

    def refresh_table(self):
        if self.searchAfterJob is not None:
            self.after_cancel(self.searchAfterJob)
            self.searchAfterJob = None

        data = get_catalog_books(
            searchQuery=self.searchVar.get(),
            statusFilter=self.statusVar.get(),
            sortBy="Newest Added",
        )
        booksList = data["books"]
        totalCount = data["totalCatalogCount"]
        availCount = data["totalAvailableCount"]

        self.summaryLabel.configure(
            text=(
                f"{totalCount} total copies ({availCount} available, "
                f"{totalCount - availCount} checked out)  •  Showing {len(booksList)}"
            )
        )

        for child in self.tableScroll.winfo_children():
            child.destroy()

        if not booksList:
            emptyMsg = (
                "Your library has no books yet. Click '+ Register New Book' to add your first copy."
                if totalCount == 0
                else "No books match your filter."
            )
            ctk.CTkLabel(
                self.tableScroll,
                text=emptyMsg,
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        for idx, book in enumerate(booksList):
            self._render_row(book, idx)

    def _render_row(self, book, rowIndex):
        rowBg = theme.COLORS["bg_surface"] if rowIndex % 2 == 0 else theme.COLORS["bg_subtle"]

        row = ctk.CTkFrame(self.tableScroll, fg_color=rowBg, corner_radius=6, height=1)
        row.pack(fill="x", pady=2)
        self._configure_columns(row)

        ctk.CTkLabel(
            row,
            text=book["bookId"],
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["accent"],
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

        titleCell = ctk.CTkFrame(row, fg_color="transparent", height=1)
        titleCell.grid(row=0, column=1, sticky="ew", padx=8, pady=8)

        ctk.CTkLabel(
            titleCell,
            text=book["title"],
            font=theme.get_font("body", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            wraplength=250,
            justify="left",
        ).pack(anchor="w")

        if book["totalCopies"] > 1 or book["isProtected"]:
            tagRow = ctk.CTkFrame(titleCell, fg_color="transparent", height=1)
            tagRow.pack(anchor="w", pady=(3, 0))

            if book["totalCopies"] > 1:
                ctk.CTkLabel(
                    tagRow,
                    text=f" Copy {book['copyIndex']} of {book['totalCopies']} ",
                    font=theme.get_font("small", "bold"),
                    fg_color=theme.COLORS["secondary"],
                    text_color=theme.COLORS["secondary_text"],
                    corner_radius=6,
                ).pack(side="left", padx=(0, 6))

            if book["isProtected"]:
                ctk.CTkLabel(
                    tagRow,
                    text=" Demo Protected ",
                    font=theme.get_font("small", "bold"),
                    fg_color=theme.COLORS["bg_sidebar"],
                    text_color=theme.COLORS["text_muted"],
                    corner_radius=6,
                ).pack(side="left")

        ctk.CTkLabel(
            row,
            text=book["author"],
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            wraplength=150,
            justify="left",
        ).grid(row=0, column=2, sticky="ew", padx=8, pady=10)

        ctk.CTkLabel(
            row,
            text=book["genre"],
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).grid(row=0, column=3, sticky="ew", padx=8, pady=10)

        if not book["isBorrowed"]:
            statusText = "Available"
            pillBg, pillFg = theme.COLORS["success_bg"], theme.COLORS["success"]
        elif book["isOverdue"]:
            statusText = "Overdue"
            pillBg, pillFg = theme.COLORS["danger_bg"], theme.COLORS["danger"]
        else:
            statusText = "Checked Out"
            pillBg, pillFg = theme.COLORS["warning_bg"], theme.COLORS["warning"]

        statusHolder = ctk.CTkFrame(row, fg_color="transparent", height=1)
        statusHolder.grid(row=0, column=4, padx=6, pady=8)

        ctk.CTkLabel(
            statusHolder,
            text=f"  {statusText}  ",
            font=theme.get_font("small", "bold"),
            fg_color=pillBg,
            text_color=pillFg,
            corner_radius=999,
            height=24,
        ).pack()

        actions = ctk.CTkFrame(row, fg_color="transparent", height=1)
        actions.grid(row=0, column=5, padx=8, pady=8)

        make_button(
            actions,
            "Edit",
            lambda bid=book["bookId"]: self.open_edit_dialog(bid),
            variant="outline",
            width=64,
            height=30,
        ).pack(side="left", padx=(0, 6))

        removeBtn = make_button(
            actions,
            "Remove",
            lambda b=book: self.confirm_remove_book(b),
            variant="danger" if not (book["isBorrowed"] or book["isProtected"]) else "secondary",
            width=74,
            height=30,
        )
        removeBtn.pack(side="left")

    def open_register_dialog(self):
        dialog = BookFormDialog(
            self.winfo_toplevel(),
            mode="register",
            onSaved=self._handle_saved,
        )
        if self.onTrackDialog:
            self.onTrackDialog(dialog)

    def open_edit_dialog(self, bookId):
        bookData = get_book_details(bookId)
        if bookData is None:
            self._notify("Book could not be loaded.", level="danger")
            return

        dialog = BookFormDialog(
            self.winfo_toplevel(),
            mode="edit",
            bookData=bookData,
            onSaved=self._handle_saved,
        )
        if self.onTrackDialog:
            self.onTrackDialog(dialog)

    def _handle_saved(self, message):
        self.refresh_table()
        self._notify(message, level="success")

    def confirm_remove_book(self, book):
        if book["isProtected"]:
            self._notify("Starter demo books are protected and cannot be removed.", level="warning")
            return
        if book["isBorrowed"]:
            self._notify(
                f"Cannot remove '{book['title']}' ({book['bookId']}) while it is checked out.",
                level="warning",
            )
            return

        def do_delete():
            ok, msg = delete_book(book["bookId"])
            if ok:
                self.refresh_table()
                self._notify(msg, level="success")
            else:
                self._notify(msg, level="danger")

        dialog = ConfirmDialog(
            self.winfo_toplevel(),
            titleText="Remove Book",
            messageText=(
                f"Permanently remove '{book['title']}' (ID {book['bookId']}) from the catalog?\n\n"
                "Its 7-digit Book ID will be permanently retired and never reused for future books."
            ),
            confirmLabel="Remove Book",
            confirmVariant="danger",
            onConfirm=do_delete,
        )
        if self.onTrackDialog:
            self.onTrackDialog(dialog)


class BookFormDialog(ctk.CTkToplevel):
    def __init__(self, parent, mode="register", bookData=None, onSaved=None):
        super().__init__(parent)
        self.mode = mode
        self.bookData = bookData or {}
        self.onSaved = onSaved
        self.lastNameManuallyEdited = False

        isEdit = mode == "edit"
        self.title(
            f"Dewey — Edit Book ({self.bookData.get('bookId', '')})"
            if isEdit
            else "Dewey — Register New Book"
        )
        self.geometry("760x680")
        self.minsize(680, 560)
        self.configure(fg_color=theme.COLORS["bg_window"])
        self.transient(parent)
        self.grab_set()

        outer = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        outer.pack(fill="both", expand=True, padx=18, pady=18)

        # Header
        head = ctk.CTkFrame(outer, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(16, 6))

        ctk.CTkLabel(
            head,
            text="Edit Book Metadata" if isEdit else "Register New Book",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(side="left")

        if isEdit:
            ctk.CTkLabel(
                head,
                text=f"  Permanent ID: {self.bookData['bookId']}  ",
                font=theme.get_font("small", "bold"),
                fg_color=theme.COLORS["secondary"],
                text_color=theme.COLORS["secondary_text"],
                corner_radius=999,
                height=24,
            ).pack(side="right")

        # Scrollable form body
        self.scrollBody = ctk.CTkScrollableFrame(
            outer,
            fg_color=theme.COLORS["bg_surface"],
        )
        self.scrollBody.pack(fill="both", expand=True, padx=14, pady=(4, 8))

        self._build_open_library_box()
        self._build_fields(isEdit)

        # Footer
        footer = ctk.CTkFrame(outer, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(6, 16))

        self.errorLabel = ctk.CTkLabel(
            footer,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["danger"],
            anchor="w",
            wraplength=420,
        )
        self.errorLabel.pack(side="left", fill="x", expand=True)

        make_button(
            footer,
            "Save Changes" if isEdit else "Register Book",
            self.handle_save,
            variant="primary",
            width=145,
            height=36,
        ).pack(side="right", padx=(8, 0))

        make_button(
            footer,
            "Cancel",
            self.destroy,
            variant="outline",
            width=95,
            height=36,
        ).pack(side="right")

        if isEdit:
            self._prefill_edit_data()

        self.after(80, self._focus_dialog)

    def _focus_dialog(self):
        if self.winfo_exists():
            self.lift()
            self.lookupEntry.focus_set() if self.mode == "register" else self.titleEntry.focus_set()

    def _build_open_library_box(self):
        box = ctk.CTkFrame(
            self.scrollBody,
            fg_color=theme.COLORS["bg_subtle"],
            border_color=theme.COLORS["border"],
            border_width=1,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        box.pack(fill="x", padx=6, pady=(4, 14))

        ctk.CTkLabel(
            box,
            text="Open Library Auto-Fill (Optional)",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=12, pady=(10, 4))

        searchRow = ctk.CTkFrame(box, fg_color="transparent")
        searchRow.pack(fill="x", padx=12, pady=(0, 8))

        self.lookupEntry = ctk.CTkEntry(
            searchRow,
            placeholder_text="Enter ISBN (e.g. 9780141439518) or book title...",
            height=34,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_surface"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.lookupEntry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.lookupEntry.bind("<Return>", lambda _e: self.handle_lookup())

        self.lookupBtn = make_button(
            searchRow,
            "Lookup Online",
            self.handle_lookup,
            variant="secondary",
            width=130,
            height=34,
        )
        self.lookupBtn.pack(side="right")

        self.lookupStatusLabel = ctk.CTkLabel(
            box,
            text="",
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        )
        self.lookupStatusLabel.pack(fill="x", padx=12, pady=(0, 6))

        self.resultsContainer = ctk.CTkFrame(box, fg_color="transparent", height=1)

    def _build_fields(self, isEdit):
        form = ctk.CTkFrame(self.scrollBody, fg_color="transparent")
        form.pack(fill="x", padx=6)
        form.grid_columnconfigure((0, 1, 2), weight=1)

        # Row 0: Title (full width)
        self.titleEntry = self._add_entry(
            form, "Book Title *", "e.g. The Alchemist", row=0, col=0, colSpan=3
        )

        # Row 1: Author + Filing Last Name (Register mode)
        if not isEdit:
            self.authorEntry = self._add_entry(
                form, "Author Full Name *", "e.g. Paulo Coelho", row=1, col=0, colSpan=2
            )
            self.lastNameEntry = self._add_entry(
                form, "Filing Last Name (for 7-digit ID) *", "e.g. Coelho", row=1, col=2
            )
            self.authorEntry.bind("<KeyRelease>", self._on_author_typed)
            self.lastNameEntry.bind("<KeyRelease>", self._on_last_name_typed)

            self.prefixPreviewLabel = ctk.CTkLabel(
                form,
                text="ID Prefix Preview: enter author last name",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["accent"],
                anchor="w",
            )
            self.prefixPreviewLabel.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(0, 10))
            nextRow = 3
        else:
            self.authorEntry = self._add_entry(
                form, "Author Full Name *", "e.g. Paulo Coelho", row=1, col=0, colSpan=3
            )
            self.lastNameEntry = None
            self.prefixPreviewLabel = None
            nextRow = 2

        # Genre, Language, Copies (or ISBN)
        self.genreEntry = self._add_entry(
            form, "Genre *", "e.g. Fiction, Sci-Fi, History", row=nextRow, col=0
        )
        self.languageEntry = self._add_entry(
            form, "Language *", "English", row=nextRow, col=1, defaultValue="English"
        )
        if not isEdit:
            self.copiesEntry = self._add_entry(
                form, "Number of Copies (1-20)", "1", row=nextRow, col=2, defaultValue="1"
            )
        else:
            self.copiesEntry = None

        nextRow += 1

        # ISBN, Publish Year, Page Count
        self.isbnEntry = self._add_entry(
            form, "ISBN (Optional)", "e.g. 9780062315007", row=nextRow, col=0
        )
        self.yearEntry = self._add_entry(
            form, "Publish Year (Optional)", "e.g. 1988", row=nextRow, col=1
        )
        self.pagesEntry = self._add_entry(
            form, "Page Count (Optional)", "e.g. 208", row=nextRow, col=2
        )

        nextRow += 1

        # Cover Path / URL + Browse button
        coverBox = ctk.CTkFrame(form, fg_color="transparent")
        coverBox.grid(row=nextRow, column=0, columnspan=3, sticky="ew", pady=(0, 10))

        ctk.CTkLabel(
            coverBox,
            text="Cover Image URL or Local File (Optional)",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")

        coverRow = ctk.CTkFrame(coverBox, fg_color="transparent")
        coverRow.pack(fill="x", pady=(4, 0))

        self.coverEntry = ctk.CTkEntry(
            coverRow,
            placeholder_text="Auto-filled from Open Library, or choose an image file...",
            height=34,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.coverEntry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        make_button(
            coverRow,
            "Browse Image...",
            self.browse_cover_file,
            variant="outline",
            width=130,
            height=34,
        ).pack(side="right")

        nextRow += 1

        # Description
        descBox = ctk.CTkFrame(form, fg_color="transparent")
        descBox.grid(row=nextRow, column=0, columnspan=3, sticky="ew", pady=(0, 6))

        ctk.CTkLabel(
            descBox,
            text="Description / Synopsis (Optional)",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")

        self.descTextbox = ctk.CTkTextbox(
            descBox,
            height=95,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            border_width=1,
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
            wrap="word",
        )
        self.descTextbox.pack(fill="x", pady=(4, 0))

    def _add_entry(self, parent, labelText, placeholder, row, col, colSpan=1, defaultValue=""):
        padLeft = 0 if col == 0 else 6
        padRight = 0 if (col + colSpan) >= 3 else 6

        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(
            row=row,
            column=col,
            columnspan=colSpan,
            sticky="ew",
            padx=(padLeft, padRight),
            pady=(0, 10),
        )

        ctk.CTkLabel(
            box,
            text=labelText,
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")

        entry = ctk.CTkEntry(
            box,
            placeholder_text=placeholder,
            height=34,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        if defaultValue:
            entry.insert(0, defaultValue)
        entry.pack(fill="x", pady=(4, 0))
        return entry

    def _prefill_edit_data(self):
        self._set_entry(self.titleEntry, self.bookData.get("title", ""))
        self._set_entry(self.authorEntry, self.bookData.get("author", ""))
        self._set_entry(self.genreEntry, self.bookData.get("genre", ""))
        self._set_entry(self.languageEntry, self.bookData.get("language", "English"))
        self._set_entry(self.isbnEntry, self.bookData.get("isbn", ""))
        if self.bookData.get("publishYear"):
            self._set_entry(self.yearEntry, str(self.bookData["publishYear"]))
        if self.bookData.get("pageCount"):
            self._set_entry(self.pagesEntry, str(self.bookData["pageCount"]))
        self._set_entry(self.coverEntry, self.bookData.get("coverPath", ""))
        self.descTextbox.delete("1.0", "end")
        self.descTextbox.insert("1.0", self.bookData.get("description", ""))

    def _set_entry(self, entry, value):
        entry.delete(0, "end")
        if value is not None and str(value) != "":
            entry.insert(0, str(value))

    def _on_author_typed(self, _event=None):
        if self.lastNameEntry is None:
            return
        if not self.lastNameManuallyEdited:
            guessed = extract_last_name(self.authorEntry.get())
            self._set_entry(self.lastNameEntry, guessed)
        self._update_prefix_preview()

    def _on_last_name_typed(self, _event=None):
        self.lastNameManuallyEdited = bool(self.lastNameEntry.get().strip())
        self._update_prefix_preview()

    def _update_prefix_preview(self):
        if self.prefixPreviewLabel is None or self.lastNameEntry is None:
            return
        lastName = self.lastNameEntry.get().strip() or extract_last_name(self.authorEntry.get())
        prefix = compute_author_prefix(lastName)
        if prefix:
            self.prefixPreviewLabel.configure(
                text=f"ID Prefix Preview: {prefix}xxx  (from '{lastName}')"
            )
        else:
            self.prefixPreviewLabel.configure(text="ID Prefix Preview: enter author last name")

    def browse_cover_file(self):
        selectedPath = filedialog.askopenfilename(
            parent=self,
            title="Select Book Cover Image",
            filetypes=[("Image Files", "*.jpg *.jpeg *.png *.webp"), ("All Files", "*.*")],
        )
        if selectedPath:
            self._set_entry(self.coverEntry, selectedPath)

    # ------------------------------------------------------------------
    # Open Library Lookup (Threaded so window never freezes)
    # ------------------------------------------------------------------
    def _clear_lookup_results(self):
        for child in self.resultsContainer.winfo_children():
            child.destroy()
        self.resultsContainer.pack_forget()

    def handle_lookup(self):
        query = self.lookupEntry.get().strip()
        if not query:
            self.lookupStatusLabel.configure(
                text="Enter an ISBN or title first.", text_color=theme.COLORS["warning"]
            )
            return

        self.lookupBtn.configure(state="disabled", text="Searching...")
        self.lookupStatusLabel.configure(
            text="Searching Open Library...", text_color=theme.COLORS["text_muted"]
        )
        self._clear_lookup_results()

        def worker():
            ok, results, errMsg = lookup_open_library(query)
            if self.winfo_exists():
                self.after(0, lambda: self._on_lookup_done(ok, results, errMsg))

        threading.Thread(target=worker, daemon=True).start()

    def _on_lookup_done(self, ok, results, errMsg):
        if not self.winfo_exists():
            return

        self.lookupBtn.configure(state="normal", text="Lookup Online")
        if not ok:
            self.lookupStatusLabel.configure(text=errMsg, text_color=theme.COLORS["danger"])
            return

        if len(results) == 1:
            self.lookupStatusLabel.configure(
                text="Match found and auto-filled! Review details below before saving.",
                text_color=theme.COLORS["success"],
            )
            self._apply_lookup_result(results[0])
            return

        self.lookupStatusLabel.configure(
            text=f"Found {len(results)} matches — click one to auto-fill:",
            text_color=theme.COLORS["success"],
        )

        self.resultsContainer.pack(fill="x", padx=12, pady=(0, 8))
        for item in results:
            yearPart = f" ({item['publishYear']})" if item["publishYear"] else ""
            authorPart = f" — {item['author']}" if item["author"] else ""
            btnLabel = f"{item['title']}{authorPart}{yearPart}"

            ctk.CTkButton(
                self.resultsContainer,
                text=btnLabel,
                anchor="w",
                height=30,
                fg_color=theme.COLORS["bg_surface"],
                hover_color=theme.COLORS["secondary"],
                text_color=theme.COLORS["text_main"],
                border_color=theme.COLORS["border"],
                border_width=1,
                corner_radius=6,
                font=theme.get_font("small"),
                command=lambda res=item: self._apply_lookup_result(res),
            ).pack(fill="x", pady=2)

    def _apply_lookup_result(self, item):
        self._set_entry(self.titleEntry, item["title"])
        if item["author"]:
            self._set_entry(self.authorEntry, item["author"])
            if self.lastNameEntry is not None:
                self.lastNameManuallyEdited = False
                self._set_entry(self.lastNameEntry, extract_last_name(item["author"]))
                self._update_prefix_preview()
        if item["genre"] and not self.genreEntry.get().strip():
            self._set_entry(self.genreEntry, item["genre"])
        if item["language"]:
            self._set_entry(self.languageEntry, item["language"])
        if item["isbn"]:
            self._set_entry(self.isbnEntry, item["isbn"])
        if item["publishYear"]:
            self._set_entry(self.yearEntry, item["publishYear"])
        if item["pageCount"]:
            self._set_entry(self.pagesEntry, item["pageCount"])
        if item["coverUrl"]:
            self._set_entry(self.coverEntry, item["coverUrl"])

        self._clear_lookup_results()

        self.lookupStatusLabel.configure(
            text=f"Auto-filled '{item['title']}'. Fetching synopsis...",
            text_color=theme.COLORS["success"],
        )

        # Fetch work description in background if available
        workKey = item.get("workKey", "")
        if workKey:
            def desc_worker():
                descText = fetch_open_library_description(workKey)
                if self.winfo_exists():
                    self.after(0, lambda: self._apply_description(descText, item["title"]))

            threading.Thread(target=desc_worker, daemon=True).start()
        else:
            self.lookupStatusLabel.configure(
                text=f"Auto-filled '{item['title']}'. Review fields below and save.",
                text_color=theme.COLORS["success"],
            )

    def _apply_description(self, descText, title):
        if not self.winfo_exists():
            return
        if descText and not self.descTextbox.get("1.0", "end").strip():
            self.descTextbox.delete("1.0", "end")
            self.descTextbox.insert("1.0", descText)
        self.lookupStatusLabel.configure(
            text=f"Auto-filled '{title}'. Review fields below and save.",
            text_color=theme.COLORS["success"],
        )

    # ------------------------------------------------------------------
    # Save Action
    # ------------------------------------------------------------------
    def handle_save(self):
        description = self.descTextbox.get("1.0", "end").strip()

        if self.mode == "register":
            ok, createdIds, errMsg = register_book(
                title=self.titleEntry.get(),
                author=self.authorEntry.get(),
                filingLastName=self.lastNameEntry.get(),
                language=self.languageEntry.get(),
                genre=self.genreEntry.get(),
                isbn=self.isbnEntry.get(),
                publishYearText=self.yearEntry.get(),
                pageCountText=self.pagesEntry.get(),
                description=description,
                coverSource=self.coverEntry.get(),
                copyCountText=self.copiesEntry.get(),
            )
            if not ok:
                self.errorLabel.configure(text=errMsg)
                return

            if len(createdIds) == 1:
                successMsg = f"Registered '{self.titleEntry.get().strip()}' with Book ID {createdIds[0]}."
            else:
                successMsg = (
                    f"Registered {len(createdIds)} copies of '{self.titleEntry.get().strip()}' "
                    f"({createdIds[0]} – {createdIds[-1]})."
                )
        else:
            bookId = self.bookData["bookId"]
            ok, errMsg = update_book(
                bookId=bookId,
                title=self.titleEntry.get(),
                author=self.authorEntry.get(),
                language=self.languageEntry.get(),
                genre=self.genreEntry.get(),
                isbn=self.isbnEntry.get(),
                publishYearText=self.yearEntry.get(),
                pageCountText=self.pagesEntry.get(),
                description=description,
                coverSource=self.coverEntry.get(),
            )
            if not ok:
                self.errorLabel.configure(text=errMsg)
                return
            successMsg = f"Updated metadata for Book ID {bookId}."

        self.destroy()
        if self.onSaved:
            self.onSaved(successMsg)