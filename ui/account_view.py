import customtkinter as ctk
import theme
from core.circulation import (
    borrow_book,
    cancel_reservation,
    get_member_dashboard_data,
)
from core.database import get_settings
from ui.components import ConfirmDialog, attach_active_tab_text_colors, make_button


class AccountView(ctk.CTkFrame):
    def __init__(self, parent, currentUser, onNotify=None, onTrackDialog=None):
        super().__init__(parent, fg_color=theme.COLORS["bg_window"])
        self.currentUser = currentUser
        self.onNotify = onNotify
        self.onTrackDialog = onTrackDialog
        self.settings = get_settings()
        self.activeTab = "Active Loans"
        self.dashboardData = None

        self._build_profile_card()
        self._build_summary_strip()
        self._build_tab_bar()
        self._build_table_shell()

        self.refresh_all()

    def _notify(self, message, level="info"):
        if self.onNotify:
            self.onNotify(message, level=level)

    def _build_profile_card(self):
        card = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(fill="x", pady=(0, 12))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=16)

        left = ctk.CTkFrame(row, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            left,
            text=self.currentUser["name"],
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")

        metaLine = (
            f"Card ID: {self.currentUser['memberId']}   •   "
            f"Role: {self.currentUser['role'].capitalize()}   •   "
            f"Joined: {self.currentUser['joinDate']}"
        )
        ctk.CTkLabel(
            left,
            text=metaLine,
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        self.statusPill = ctk.CTkLabel(
            row,
            text="  Checking status...  ",
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["bg_subtle"],
            text_color=theme.COLORS["text_muted"],
            corner_radius=999,
            height=28,
        )
        self.statusPill.pack(side="right", anchor="center")

    def _build_summary_strip(self):
        strip = ctk.CTkFrame(self, fg_color="transparent")
        strip.pack(fill="x", pady=(0, 12))
        strip.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.statLabels = {}
        cards = [
            ("activeLoans", "Active Loans", theme.COLORS["text_main"]),
            ("unpaidFines", "Unpaid Fines", theme.COLORS["danger"]),
            ("activeHolds", "Active Holds", theme.COLORS["accent"]),
            ("booksRead", "Books Returned", theme.COLORS["success"]),
        ]
        for colIdx, (key, titleText, valueColor) in enumerate(cards):
            padLeft = 0 if colIdx == 0 else 6
            padRight = 0 if colIdx == 3 else 6
            card = ctk.CTkFrame(
                strip,
                fg_color=theme.COLORS["bg_surface"],
                border_color=theme.COLORS["border"],
                border_width=theme.LAYOUT["border_width"],
                corner_radius=theme.LAYOUT["corner_radius"],
            )
            card.grid(row=0, column=colIdx, sticky="ew", padx=(padLeft, padRight))

            ctk.CTkLabel(
                card,
                text=titleText.upper(),
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).pack(fill="x", padx=14, pady=(10, 2))

            valLabel = ctk.CTkLabel(
                card,
                text="0",
                font=theme.get_font("title", "bold"),
                text_color=valueColor,
                anchor="w",
            )
            valLabel.pack(fill="x", padx=14, pady=(0, 10))
            self.statLabels[key] = valLabel

    def _build_tab_bar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 10))

        self.tabSelector = ctk.CTkSegmentedButton(
            bar,
            values=["Active Loans", "Reservations", "Fines", "Borrow History"],
            command=self._on_tab_change,
            selected_color=theme.COLORS["secondary_hover"],
            selected_hover_color=theme.COLORS["secondary"],
            unselected_color=theme.COLORS["bg_surface"],
            unselected_hover_color=theme.COLORS["bg_subtle"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("small", "bold"),
            height=34,
        )
        self.tabSelector.set(self.activeTab)
        self.tabSelector.pack(side="left")
        attach_active_tab_text_colors(self.tabSelector, activeText="#FFFFFF")

        make_button(
            bar,
            "Refresh",
            self.refresh_all,
            variant="outline",
            width=90,
            height=32,
        ).pack(side="right")

    def _build_table_shell(self):
        tableCard = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        tableCard.pack(fill="both", expand=True)

        self.headerBar = ctk.CTkFrame(
            tableCard,
            fg_color=theme.COLORS["bg_sidebar"],
            corner_radius=0,
            height=38,
        )
        self.headerBar.pack(fill="x", padx=2, pady=(2, 0))
        self.headerBar.grid_propagate(False)

        self.tableScroll = ctk.CTkScrollableFrame(
            tableCard,
            fg_color=theme.COLORS["bg_surface"],
            corner_radius=0,
        )
        self.tableScroll.pack(fill="both", expand=True, padx=2, pady=2)

    def _on_tab_change(self, tabName):
        self.activeTab = tabName
        self._render_active_tab()

    def refresh_all(self):
        self.settings = get_settings()
        self.dashboardData = get_member_dashboard_data(self.currentUser["memberId"])

        elig = self.dashboardData["eligibility"]
        currency = self.settings["currencySymbol"]

        if elig["canBorrow"]:
            self.statusPill.configure(
                text=f"  Eligible to Borrow ({elig['activeCount']}/{elig['maxBorrowLimit']} active)  ",
                fg_color=theme.COLORS["success_bg"],
                text_color=theme.COLORS["success"],
            )
        else:
            self.statusPill.configure(
                text=f"  Borrowing Paused: {elig['reasons'][0]}  ",
                fg_color=theme.COLORS["danger_bg"],
                text_color=theme.COLORS["danger"],
            )

        self.statLabels["activeLoans"].configure(
            text=f"{elig['activeCount']}/{elig['maxBorrowLimit']}"
        )
        self.statLabels["unpaidFines"].configure(
            text=f"{currency}{elig['unpaidFineTotal']:.2f}"
        )
        self.statLabels["activeHolds"].configure(
            text=str(len(self.dashboardData["activeReservations"]))
        )
        self.statLabels["booksRead"].configure(
            text=str(len(self.dashboardData["pastHistory"]))
        )

        self._render_active_tab()

    def _render_active_tab(self):
        for child in self.headerBar.winfo_children():
            child.destroy()
        for child in self.tableScroll.winfo_children():
            child.destroy()

        if self.activeTab == "Active Loans":
            self._render_active_loans()
        elif self.activeTab == "Reservations":
            self._render_reservations()
        elif self.activeTab == "Fines":
            self._render_fines()
        else:
            self._render_history()

    # ------------------------------------------------------------------
    # Tab 1: Active Loans
    # ------------------------------------------------------------------
    def _configure_loans_cols(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=240, weight=4)
        frame.grid_columnconfigure(2, minsize=120, weight=1)
        frame.grid_columnconfigure(3, minsize=120, weight=1)
        frame.grid_columnconfigure(4, minsize=150, weight=1)

    def _render_active_loans(self):
        self._configure_loans_cols(self.headerBar)
        for col, text, anchor in [
            (0, "Book ID", "w"),
            (1, "Title & Author", "w"),
            (2, "Borrowed", "w"),
            (3, "Due Date", "w"),
            (4, "Status", "center"),
        ]:
            ctk.CTkLabel(
                self.headerBar,
                text=text,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        loans = self.dashboardData["activeLoans"]
        if not loans:
            ctk.CTkLabel(
                self.tableScroll,
                text="You have no books checked out right now. Browse the Catalog to borrow a book!",
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        currency = self.settings["currencySymbol"]
        maxRenewals = int(self.settings["maxRenewals"])

        for idx, loan in enumerate(loans):
            rowBg = theme.COLORS["bg_surface"] if idx % 2 == 0 else theme.COLORS["bg_subtle"]
            row = ctk.CTkFrame(self.tableScroll, fg_color=rowBg, corner_radius=6)
            row.pack(fill="x", pady=2)
            self._configure_loans_cols(row)

            ctk.CTkLabel(
                row,
                text=loan["bookId"],
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["accent"],
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=f"{loan['title']}\nby {loan['author']}  •  Renewals: {loan['renewalCount']}/{maxRenewals}",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
                justify="left",
            ).grid(row=0, column=1, sticky="ew", padx=8, pady=8)

            ctk.CTkLabel(
                row,
                text=loan["borrowDate"],
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=2, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=loan["dueDate"],
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["danger"] if loan["isOverdue"] else theme.COLORS["text_main"],
                anchor="w",
            ).grid(row=0, column=3, sticky="ew", padx=8, pady=10)

            statusBox = ctk.CTkFrame(row, fg_color="transparent")
            statusBox.grid(row=0, column=4, padx=6, pady=8)
            if loan["isOverdue"]:
                pText = f"  Overdue {loan['lateDays']}d ({currency}{loan['estimatedFine']:.2f})  "
                pBg, pFg = theme.COLORS["danger_bg"], theme.COLORS["danger"]
            else:
                pText = "  On Time  "
                pBg, pFg = theme.COLORS["success_bg"], theme.COLORS["success"]

            ctk.CTkLabel(
                statusBox,
                text=pText,
                font=theme.get_font("small", "bold"),
                fg_color=pBg,
                text_color=pFg,
                corner_radius=999,
                height=24,
            ).pack()

    # ------------------------------------------------------------------
    # Tab 2: Reservations (with Claim & Borrow + Cancel Hold)
    # ------------------------------------------------------------------
    def _configure_res_cols(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=230, weight=3)
        frame.grid_columnconfigure(2, minsize=110, weight=1)
        frame.grid_columnconfigure(3, minsize=170, weight=1)
        frame.grid_columnconfigure(4, minsize=210, weight=0)

    def _render_reservations(self):
        self._configure_res_cols(self.headerBar)
        for col, text, anchor in [
            (0, "Book ID", "w"),
            (1, "Title & Author", "w"),
            (2, "Reserved", "w"),
            (3, "Queue Status", "center"),
            (4, "Action", "center"),
        ]:
            ctk.CTkLabel(
                self.headerBar,
                text=text,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        holds = self.dashboardData["activeReservations"]
        if not holds:
            ctk.CTkLabel(
                self.tableScroll,
                text="You have no active reservations. Open any checked-out book in the Catalog to place a hold.",
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        for idx, hold in enumerate(holds):
            rowBg = theme.COLORS["bg_surface"] if idx % 2 == 0 else theme.COLORS["bg_subtle"]
            row = ctk.CTkFrame(self.tableScroll, fg_color=rowBg, corner_radius=6)
            row.pack(fill="x", pady=2)
            self._configure_res_cols(row)

            ctk.CTkLabel(
                row,
                text=hold["bookId"],
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["accent"],
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=f"{hold['title']}\nby {hold['author']}",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
                justify="left",
            ).grid(row=0, column=1, sticky="ew", padx=8, pady=8)

            ctk.CTkLabel(
                row,
                text=hold["reservedDate"],
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=2, sticky="ew", padx=8, pady=10)

            statusBox = ctk.CTkFrame(row, fg_color="transparent")
            statusBox.grid(row=0, column=3, padx=6, pady=8)
            if hold["isReadyForPickup"]:
                pText = "  #1 — Ready for Pickup!  "
                pBg, pFg = theme.COLORS["success_bg"], theme.COLORS["success"]
            else:
                pText = f"  #{hold['queuePosition']} in Queue  "
                pBg, pFg = theme.COLORS["warning_bg"], theme.COLORS["warning"]

            ctk.CTkLabel(
                statusBox,
                text=pText,
                font=theme.get_font("small", "bold"),
                fg_color=pBg,
                text_color=pFg,
                corner_radius=999,
                height=24,
            ).pack()

            actions = ctk.CTkFrame(row, fg_color="transparent")
            actions.grid(row=0, column=4, padx=8, pady=8)

            if hold["isReadyForPickup"]:
                make_button(
                    actions,
                    "Claim & Borrow",
                    lambda h=hold: self._handle_claim_hold(h),
                    variant="primary",
                    width=120,
                    height=30,
                ).pack(side="left", padx=(0, 6))

            make_button(
                actions,
                "Cancel",
                lambda h=hold: self._confirm_cancel_hold(h),
                variant="outline",
                width=74,
                height=30,
            ).pack(side="left")

    def _handle_claim_hold(self, hold):
        ok, msg, _info = borrow_book(hold["bookId"], self.currentUser["memberId"])
        if ok:
            self.refresh_all()
            self._notify(msg, level="success")
        else:
            self._notify(msg, level="warning")

    def _confirm_cancel_hold(self, hold):
        def do_cancel():
            ok, msg = cancel_reservation(
                hold["reservationId"],
                actingMemberId=self.currentUser["memberId"],
                isLibrarian=(self.currentUser["role"] == "librarian"),
            )
            if ok:
                self.refresh_all()
                self._notify(msg, level="info")
            else:
                self._notify(msg, level="danger")

        dialog = ConfirmDialog(
            self.winfo_toplevel(),
            titleText="Cancel Reservation",
            messageText=f"Remove your reservation hold on '{hold['title']}' ({hold['bookId']})?",
            confirmLabel="Cancel Hold",
            confirmVariant="danger",
            onConfirm=do_cancel,
        )
        if self.onTrackDialog:
            self.onTrackDialog(dialog)

    # ------------------------------------------------------------------
    # Tab 3: Fines
    # ------------------------------------------------------------------
    def _configure_fines_cols(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=250, weight=4)
        frame.grid_columnconfigure(2, minsize=120, weight=1)
        frame.grid_columnconfigure(3, minsize=110, weight=1)
        frame.grid_columnconfigure(4, minsize=110, weight=1)

    def _render_fines(self):
        self._configure_fines_cols(self.headerBar)
        for col, text, anchor in [
            (0, "Book ID", "w"),
            (1, "Book Title", "w"),
            (2, "Returned", "w"),
            (3, "Amount", "center"),
            (4, "Status", "center"),
        ]:
            ctk.CTkLabel(
                self.headerBar,
                text=text,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        fines = self.dashboardData["fines"]
        if not fines:
            ctk.CTkLabel(
                self.tableScroll,
                text="Clean record! You have no unpaid or past overdue fines.",
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        currency = self.settings["currencySymbol"]

        for idx, fine in enumerate(fines):
            rowBg = theme.COLORS["bg_surface"] if idx % 2 == 0 else theme.COLORS["bg_subtle"]
            row = ctk.CTkFrame(self.tableScroll, fg_color=rowBg, corner_radius=6)
            row.pack(fill="x", pady=2)
            self._configure_fines_cols(row)

            ctk.CTkLabel(
                row,
                text=fine["bookId"],
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["accent"],
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=fine["title"],
                font=theme.get_font("body", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
            ).grid(row=0, column=1, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=fine["returnDate"] or "—",
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=2, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=f"{currency}{fine['fineAmount']:.2f}",
                font=theme.get_font("body", "bold"),
                text_color=theme.COLORS["danger"] if not fine["finePaid"] else theme.COLORS["text_main"],
            ).grid(row=0, column=3, padx=8, pady=10)

            pillBox = ctk.CTkFrame(row, fg_color="transparent")
            pillBox.grid(row=0, column=4, padx=6, pady=8)
            if fine["finePaid"]:
                pText, pBg, pFg = "  Paid  ", theme.COLORS["success_bg"], theme.COLORS["success"]
            else:
                pText, pBg, pFg = "  Pay at Desk  ", theme.COLORS["danger_bg"], theme.COLORS["danger"]

            ctk.CTkLabel(
                pillBox,
                text=pText,
                font=theme.get_font("small", "bold"),
                fg_color=pBg,
                text_color=pFg,
                corner_radius=999,
                height=24,
            ).pack()

    # ------------------------------------------------------------------
    # Tab 4: Borrow History
    # ------------------------------------------------------------------
    def _configure_history_cols(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=250, weight=4)
        frame.grid_columnconfigure(2, minsize=120, weight=1)
        frame.grid_columnconfigure(3, minsize=120, weight=1)
        frame.grid_columnconfigure(4, minsize=120, weight=1)

    def _render_history(self):
        self._configure_history_cols(self.headerBar)
        for col, text, anchor in [
            (0, "Book ID", "w"),
            (1, "Title & Author", "w"),
            (2, "Borrowed", "w"),
            (3, "Returned", "w"),
            (4, "Fine", "center"),
        ]:
            ctk.CTkLabel(
                self.headerBar,
                text=text,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        records = self.dashboardData["pastHistory"]
        if not records:
            ctk.CTkLabel(
                self.tableScroll,
                text="No completed reading history yet.",
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        currency = self.settings["currencySymbol"]

        for idx, rec in enumerate(records):
            rowBg = theme.COLORS["bg_surface"] if idx % 2 == 0 else theme.COLORS["bg_subtle"]
            row = ctk.CTkFrame(self.tableScroll, fg_color=rowBg, corner_radius=6)
            row.pack(fill="x", pady=2)
            self._configure_history_cols(row)

            ctk.CTkLabel(
                row,
                text=rec["bookId"],
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["accent"],
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=f"{rec['title']}\nby {rec['author']}",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
                justify="left",
            ).grid(row=0, column=1, sticky="ew", padx=8, pady=8)

            ctk.CTkLabel(
                row,
                text=rec["borrowDate"],
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=2, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=rec["returnDate"],
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=3, sticky="ew", padx=8, pady=10)

            fineBox = ctk.CTkFrame(row, fg_color="transparent")
            fineBox.grid(row=0, column=4, padx=6, pady=8)

            if rec["fineAmount"] <= 0:
                fText, fBg, fFg = "  None  ", theme.COLORS["bg_subtle"], theme.COLORS["text_muted"]
            elif rec["finePaid"]:
                fText = f"  Paid ({currency}{rec['fineAmount']:.2f})  "
                fBg, fFg = theme.COLORS["success_bg"], theme.COLORS["success"]
            else:
                fText = f"  Unpaid ({currency}{rec['fineAmount']:.2f})  "
                fBg, fFg = theme.COLORS["danger_bg"], theme.COLORS["danger"]

            ctk.CTkLabel(
                fineBox,
                text=fText,
                font=theme.get_font("small", "bold"),
                fg_color=fBg,
                text_color=fFg,
                corner_radius=999,
                height=24,
            ).pack()