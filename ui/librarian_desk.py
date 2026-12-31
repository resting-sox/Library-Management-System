import customtkinter as ctk
import theme
from core.circulation import (
    get_active_loans,
    get_desk_summary,
    get_recent_history,
    get_unpaid_fines,
    mark_fine_paid,
    renew_loan,
    return_book,
)
from core.database import get_settings
from ui.components import ConfirmDialog, attach_active_tab_text_colors, make_button


class LibrarianDeskView(ctk.CTkFrame):
    def __init__(self, parent, onNotify=None, onTrackDialog=None):
        super().__init__(parent, fg_color=theme.COLORS["bg_window"])
        self.onNotify = onNotify
        self.onTrackDialog = onTrackDialog
        self.settings = get_settings()
        self.activeTab = "Active Loans"
        self.searchAfterJob = None

        self.searchVar = ctk.StringVar(value="")
        self.overdueOnlyVar = ctk.BooleanVar(value=False)

        self._build_header()
        self._build_hold_alert_banner()
        self._build_summary_strip()
        self._build_controls_bar()
        self._build_list_shell()

        self.searchVar.trace_add("write", self._on_search_change)
        self.refresh_all()

    def _notify(self, message, level="info"):
        if self.onNotify:
            self.onNotify(message, level=level)

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 10))

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            left,
            text="Circulation & Fines Desk",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            left,
            text="Mark returns, process librarian-only renewals, and settle overdue fines.",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        make_button(
            header,
            "Refresh Desk",
            self.refresh_all,
            variant="outline",
            height=34,
        ).pack(side="right", anchor="s")

    def _build_hold_alert_banner(self):
        # Shown immediately after returning a book that has an active reservation hold
        self.holdBanner = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["warning_bg"],
            border_color=theme.COLORS["warning"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.holdBannerLabel = ctk.CTkLabel(
            self.holdBanner,
            text="",
            font=theme.get_font("body", "bold"),
            text_color=theme.COLORS["warning"],
            anchor="w",
            justify="left",
            wraplength=760,
        )
        self.holdBannerLabel.pack(side="left", fill="x", expand=True, padx=14, pady=10)

        make_button(
            self.holdBanner,
            "Dismiss",
            self.holdBanner.pack_forget,
            variant="outline",
            width=82,
            height=28,
        ).pack(side="right", padx=12, pady=8)

    def _show_hold_alert(self, bookTitle, bookId, nextHold):
        alertText = (
            f"HOLD ALERT — Set aside '{bookTitle}' ({bookId})!\n"
            f"Next member in reservation queue: {nextHold['memberName']} ({nextHold['memberId']}) "
            f"— reserved on {nextHold['reservedDate']}."
        )
        self.holdBannerLabel.configure(text=alertText)
        self.holdBanner.pack(fill="x", pady=(0, 10), before=self.summaryFrame)

    def _build_summary_strip(self):
        self.summaryFrame = ctk.CTkFrame(self, fg_color="transparent")
        self.summaryFrame.pack(fill="x", pady=(0, 12))
        self.summaryFrame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.statLabels = {}
        cards = [
            ("activeLoans", "Active Loans", theme.COLORS["text_main"]),
            ("overdueLoans", "Overdue Now", theme.COLORS["danger"]),
            ("unpaidFinesTotal", "Unpaid Fines", theme.COLORS["warning"]),
            ("activeHolds", "Active Holds", theme.COLORS["accent"]),
        ]
        for colIdx, (key, titleText, valueColor) in enumerate(cards):
            padLeft = 0 if colIdx == 0 else 6
            padRight = 0 if colIdx == 3 else 6
            card = ctk.CTkFrame(
                self.summaryFrame,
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

    def _build_controls_bar(self):
        bar = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        bar.pack(fill="x", pady=(0, 12))

        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)

        self.tabSelector = ctk.CTkSegmentedButton(
            inner,
            values=["Active Loans", "Unpaid Fines", "Return History"],
            command=self._on_tab_change,
            selected_color=theme.COLORS["primary"],
            selected_hover_color=theme.COLORS["primary_hover"],
            unselected_color=theme.COLORS["bg_subtle"],
            unselected_hover_color=theme.COLORS["secondary"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("small", "bold"),
            height=34,
        )
        self.tabSelector.set(self.activeTab)
        self.tabSelector.pack(side="left", padx=(0, 12))
        attach_active_tab_text_colors(self.tabSelector, activeText="#FFFFFF")

        ctk.CTkEntry(
            inner,
            textvariable=self.searchVar,
            placeholder_text="Search by Book ID, title, Member ID, or name...",
            height=34,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.overdueCheck = ctk.CTkCheckBox(
            inner,
            text="Overdue Only",
            variable=self.overdueOnlyVar,
            command=self.refresh_list,
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            fg_color=theme.COLORS["danger"],
            hover_color=theme.COLORS["primary_hover"],
            border_color=theme.COLORS["border"],
        )
        self.overdueCheck.pack(side="right")

    def _build_list_shell(self):
        self.tableCard = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.tableCard.pack(fill="both", expand=True)

        self.headerBar = ctk.CTkFrame(
            self.tableCard,
            fg_color=theme.COLORS["bg_sidebar"],
            corner_radius=0,
            height=38,
        )
        self.headerBar.pack(fill="x", padx=2, pady=(2, 0))
        self.headerBar.grid_propagate(False)

        self.tableScroll = ctk.CTkScrollableFrame(
            self.tableCard,
            fg_color=theme.COLORS["bg_surface"],
            corner_radius=0,
        )
        self.tableScroll.pack(fill="both", expand=True, padx=2, pady=2)

    def _on_tab_change(self, tabName):
        self.activeTab = tabName
        if tabName == "Active Loans":
            self.overdueCheck.pack(side="right")
        else:
            self.overdueCheck.pack_forget()
        self.refresh_list()

    def _on_search_change(self, *_args):
        if self.searchAfterJob is not None:
            self.after_cancel(self.searchAfterJob)
        self.searchAfterJob = self.after(180, self.refresh_list)

    def refresh_all(self):
        self.settings = get_settings()
        summary = get_desk_summary()
        currency = self.settings["currencySymbol"]

        self.statLabels["activeLoans"].configure(text=str(summary["activeLoans"]))
        self.statLabels["overdueLoans"].configure(text=str(summary["overdueLoans"]))
        self.statLabels["unpaidFinesTotal"].configure(
            text=f"{currency}{summary['unpaidFinesTotal']:.2f}"
        )
        self.statLabels["activeHolds"].configure(text=str(summary["activeHolds"]))

        self.refresh_list()

    def refresh_list(self):
        if self.searchAfterJob is not None:
            self.after_cancel(self.searchAfterJob)
            self.searchAfterJob = None

        for child in self.headerBar.winfo_children():
            child.destroy()
        for child in self.tableScroll.winfo_children():
            child.destroy()

        if self.activeTab == "Active Loans":
            self._render_active_loans_tab()
        elif self.activeTab == "Unpaid Fines":
            self._render_unpaid_fines_tab()
        else:
            self._render_history_tab()

    # ------------------------------------------------------------------
    # Tab 1: Active Loans
    # ------------------------------------------------------------------
    def _configure_loans_columns(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=200, weight=3)
        frame.grid_columnconfigure(2, minsize=150, weight=2)
        frame.grid_columnconfigure(3, minsize=115, weight=1)
        frame.grid_columnconfigure(4, minsize=120, weight=1)
        frame.grid_columnconfigure(5, minsize=175, weight=0)

    def _render_active_loans_tab(self):
        self._configure_loans_columns(self.headerBar)
        headers = [
            (0, "Book ID", "w"),
            (1, "Book Title", "w"),
            (2, "Borrower", "w"),
            (3, "Due Date", "w"),
            (4, "Status / Fine", "center"),
            (5, "Desk Actions", "center"),
        ]
        for col, text, anchor in headers:
            ctk.CTkLabel(
                self.headerBar,
                text=text,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        loans = get_active_loans(
            searchQuery=self.searchVar.get(),
            onlyOverdue=self.overdueOnlyVar.get(),
        )
        if not loans:
            msg = (
                "No overdue loans right now."
                if self.overdueOnlyVar.get()
                else "No books are currently checked out."
            )
            ctk.CTkLabel(
                self.tableScroll,
                text=msg,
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
            self._configure_loans_columns(row)

            ctk.CTkLabel(
                row,
                text=loan["bookId"],
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["accent"],
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

            titleCell = ctk.CTkFrame(row, fg_color="transparent")
            titleCell.grid(row=0, column=1, sticky="ew", padx=8, pady=8)

            ctk.CTkLabel(
                titleCell,
                text=loan["title"],
                font=theme.get_font("body", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
                wraplength=220,
                justify="left",
            ).pack(anchor="w")

            subNotes = f"Renewals: {loan['renewalCount']}/{maxRenewals}"
            if loan["activeHolds"] > 0:
                subNotes += f"  •  {loan['activeHolds']} Hold(s)"
            ctk.CTkLabel(
                titleCell,
                text=subNotes,
                font=theme.get_font("small"),
                text_color=theme.COLORS["warning"] if loan["activeHolds"] > 0 else theme.COLORS["text_muted"],
                anchor="w",
            ).pack(anchor="w")

            ctk.CTkLabel(
                row,
                text=f"{loan['memberName']}\n({loan['memberId']})",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
                justify="left",
            ).grid(row=0, column=2, sticky="ew", padx=8, pady=8)

            ctk.CTkLabel(
                row,
                text=f"Due: {loan['dueDate']}\nOut: {loan['borrowDate']}",
                font=theme.get_font("small"),
                text_color=theme.COLORS["danger"] if loan["isOverdue"] else theme.COLORS["text_muted"],
                anchor="w",
                justify="left",
            ).grid(row=0, column=3, sticky="ew", padx=8, pady=8)

            statusBox = ctk.CTkFrame(row, fg_color="transparent")
            statusBox.grid(row=0, column=4, padx=6, pady=8)
            if loan["isOverdue"]:
                pillText = f"  Overdue {loan['lateDays']}d ({currency}{loan['estimatedFine']:.2f})  "
                pBg, pFg = theme.COLORS["danger_bg"], theme.COLORS["danger"]
            else:
                pillText = "  On Time  "
                pBg, pFg = theme.COLORS["success_bg"], theme.COLORS["success"]

            ctk.CTkLabel(
                statusBox,
                text=pillText,
                font=theme.get_font("small", "bold"),
                fg_color=pBg,
                text_color=pFg,
                corner_radius=999,
                height=24,
            ).pack()

            actions = ctk.CTkFrame(row, fg_color="transparent")
            actions.grid(row=0, column=5, padx=8, pady=8)

            canRenew = (
                not loan["isOverdue"]
                and loan["renewalCount"] < maxRenewals
                and loan["activeHolds"] == 0
            )
            make_button(
                actions,
                "Renew",
                lambda l=loan: self.handle_renew(l),
                variant="outline" if canRenew else "secondary",
                width=70,
                height=30,
            ).pack(side="left", padx=(0, 6))

            make_button(
                actions,
                "Return",
                lambda l=loan: self.confirm_return(l),
                variant="primary",
                width=78,
                height=30,
            ).pack(side="left")

    def handle_renew(self, loan):
        ok, msg = renew_loan(loan["recordId"])
        if ok:
            self.refresh_all()
            self._notify(msg, level="success")
        else:
            self._notify(msg, level="warning")

    def confirm_return(self, loan):
        currency = self.settings["currencySymbol"]
        detail = f"Mark '{loan['title']}' ({loan['bookId']}) returned from {loan['memberName']} ({loan['memberId']})?"
        if loan["isOverdue"]:
            detail += (
                f"\n\nThis book is {loan['lateDays']} day(s) overdue. "
                f"A late fine of {currency}{loan['estimatedFine']:.2f} will be added to Unpaid Fines."
            )
        if loan["activeHolds"] > 0:
            detail += "\n\nNote: This book has an active reservation hold."

        def do_return():
            ok, msg, info = return_book(loan["recordId"])
            if not ok:
                self._notify(msg, level="danger")
                return

            self.refresh_all()
            if info and info.get("nextHold"):
                self._show_hold_alert(info["title"], info["bookId"], info["nextHold"])
                self._notify(
                    f"{msg} HOLD ALERT: Reserve for {info['nextHold']['memberName']} ({info['nextHold']['memberId']}).",
                    level="warning",
                )
            else:
                self._notify(msg, level="success")

        dialog = ConfirmDialog(
            self.winfo_toplevel(),
            titleText="Confirm Book Return",
            messageText=detail,
            confirmLabel="Mark Returned",
            confirmVariant="primary",
            onConfirm=do_return,
        )
        if self.onTrackDialog:
            self.onTrackDialog(dialog)

    # ------------------------------------------------------------------
    # Tab 2: Unpaid Fines
    # ------------------------------------------------------------------
    def _configure_fines_columns(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=210, weight=3)
        frame.grid_columnconfigure(2, minsize=160, weight=2)
        frame.grid_columnconfigure(3, minsize=130, weight=1)
        frame.grid_columnconfigure(4, minsize=100, weight=1)
        frame.grid_columnconfigure(5, minsize=120, weight=0)

    def _render_unpaid_fines_tab(self):
        self._configure_fines_columns(self.headerBar)
        headers = [
            (0, "Book ID", "w"),
            (1, "Book Title", "w"),
            (2, "Member", "w"),
            (3, "Due / Returned", "w"),
            (4, "Fine Due", "center"),
            (5, "Action", "center"),
        ]
        for col, text, anchor in headers:
            ctk.CTkLabel(
                self.headerBar,
                text=text,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        fines = get_unpaid_fines(searchQuery=self.searchVar.get())
        if not fines:
            ctk.CTkLabel(
                self.tableScroll,
                text="All overdue fines are settled! No unpaid fines remaining.",
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        currency = self.settings["currencySymbol"]

        for idx, fine in enumerate(fines):
            rowBg = theme.COLORS["bg_surface"] if idx % 2 == 0 else theme.COLORS["bg_subtle"]
            row = ctk.CTkFrame(self.tableScroll, fg_color=rowBg, corner_radius=6)
            row.pack(fill="x", pady=2)
            self._configure_fines_columns(row)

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
                wraplength=230,
                justify="left",
            ).grid(row=0, column=1, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=f"{fine['memberName']} ({fine['memberId']})",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
            ).grid(row=0, column=2, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=f"Due: {fine['dueDate']}\nRet: {fine['returnDate'] or '—'}",
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
                justify="left",
            ).grid(row=0, column=3, sticky="ew", padx=8, pady=8)

            amountBox = ctk.CTkFrame(row, fg_color="transparent")
            amountBox.grid(row=0, column=4, padx=6, pady=8)
            ctk.CTkLabel(
                amountBox,
                text=f"  {currency}{fine['fineAmount']:.2f}  ",
                font=theme.get_font("small", "bold"),
                fg_color=theme.COLORS["danger_bg"],
                text_color=theme.COLORS["danger"],
                corner_radius=999,
                height=24,
            ).pack()

            make_button(
                row,
                "Mark Paid",
                lambda f=fine: self.confirm_mark_paid(f),
                variant="primary",
                width=96,
                height=30,
            ).grid(row=0, column=5, padx=8, pady=8)

    def confirm_mark_paid(self, fine):
        currency = self.settings["currencySymbol"]

        def do_pay():
            ok, msg = mark_fine_paid(fine["recordId"])
            if ok:
                self.refresh_all()
                self._notify(msg, level="success")
            else:
                self._notify(msg, level="danger")

        dialog = ConfirmDialog(
            self.winfo_toplevel(),
            titleText="Mark Fine Paid",
            messageText=(
                f"Confirm payment of {currency}{fine['fineAmount']:.2f} from "
                f"{fine['memberName']} ({fine['memberId']}) for '{fine['title']}'?"
            ),
            confirmLabel="Mark Paid",
            confirmVariant="primary",
            onConfirm=do_pay,
        )
        if self.onTrackDialog:
            self.onTrackDialog(dialog)

    # ------------------------------------------------------------------
    # Tab 3: Return History
    # ------------------------------------------------------------------
    def _configure_history_columns(self, frame):
        frame.grid_columnconfigure(0, minsize=90, weight=0)
        frame.grid_columnconfigure(1, minsize=220, weight=3)
        frame.grid_columnconfigure(2, minsize=160, weight=2)
        frame.grid_columnconfigure(3, minsize=110, weight=1)
        frame.grid_columnconfigure(4, minsize=110, weight=1)
        frame.grid_columnconfigure(5, minsize=120, weight=1)

    def _render_history_tab(self):
        self._configure_history_columns(self.headerBar)
        headers = [
            (0, "Book ID", "w"),
            (1, "Book Title", "w"),
            (2, "Member", "w"),
            (3, "Borrowed", "w"),
            (4, "Returned", "w"),
            (5, "Fine Status", "center"),
        ]
        for col, text, anchor in headers:
            ctk.CTkLabel(
                self.headerBar,
                text=text,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        records = get_recent_history(searchQuery=self.searchVar.get())
        if not records:
            ctk.CTkLabel(
                self.tableScroll,
                text="No completed return records yet.",
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        currency = self.settings["currencySymbol"]

        for idx, rec in enumerate(records):
            rowBg = theme.COLORS["bg_surface"] if idx % 2 == 0 else theme.COLORS["bg_subtle"]
            row = ctk.CTkFrame(self.tableScroll, fg_color=rowBg, corner_radius=6)
            row.pack(fill="x", pady=2)
            self._configure_history_columns(row)

            ctk.CTkLabel(
                row,
                text=rec["bookId"],
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["accent"],
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=rec["title"],
                font=theme.get_font("body", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
                wraplength=240,
                justify="left",
            ).grid(row=0, column=1, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=f"{rec['memberName']} ({rec['memberId']})",
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
            ).grid(row=0, column=2, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=rec["borrowDate"],
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=3, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=rec["returnDate"],
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=4, sticky="ew", padx=8, pady=10)

            fineBox = ctk.CTkFrame(row, fg_color="transparent")
            fineBox.grid(row=0, column=5, padx=6, pady=8)

            if rec["fineAmount"] <= 0:
                fText, fBg, fFg = "  No Fine  ", theme.COLORS["bg_subtle"], theme.COLORS["text_muted"]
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