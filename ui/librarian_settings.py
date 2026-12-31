import customtkinter as ctk
import theme
from core.auth import get_all_members, register_member, update_library_settings
from core.database import get_settings
from ui.components import attach_active_tab_text_colors, make_button


class LibrarianSettingsView(ctk.CTkFrame):
    def __init__(self, parent, onSettingsSaved=None, onNotify=None, onTrackDialog=None):
        super().__init__(parent, fg_color=theme.COLORS["bg_window"])
        self.onSettingsSaved = onSettingsSaved
        self.onNotify = onNotify
        self.onTrackDialog = onTrackDialog
        self.activeTab = "Library Rules & Kiosk"
        self.searchAfterJob = None

        self.searchVar = ctk.StringVar(value="")
        self.roleFilterVar = ctk.StringVar(value="All")

        self._build_header()
        self._build_tab_bar()

        self.contentHolder = ctk.CTkFrame(self, fg_color=theme.COLORS["bg_window"])
        self.contentHolder.pack(fill="both", expand=True)

        self.searchVar.trace_add("write", self._on_search_change)
        self._render_active_tab()

    def _notify(self, message, level="info"):
        if self.onNotify:
            self.onNotify(message, level=level)

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            header,
            text="Library Settings & Member Directory",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            header,
            text="Customize circulation policies, kiosk behavior, and manage library accounts.",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

    def _build_tab_bar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 12))

        self.tabSelector = ctk.CTkSegmentedButton(
            bar,
            values=["Library Rules & Kiosk", "Member Directory"],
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

    def _on_tab_change(self, tabName):
        self.activeTab = tabName
        self._render_active_tab()

    def _render_active_tab(self):
        for child in self.contentHolder.winfo_children():
            child.destroy()

        if self.activeTab == "Library Rules & Kiosk":
            self._build_rules_tab()
        else:
            self._build_members_tab()

    # ------------------------------------------------------------------
    # Tab 1: Library Rules & Kiosk Settings
    # ------------------------------------------------------------------
    def _build_rules_tab(self):
        settings = get_settings()

        scroll = ctk.CTkScrollableFrame(
            self.contentHolder,
            fg_color=theme.COLORS["bg_window"],
        )
        scroll.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            scroll,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(fill="x", padx=2, pady=2)

        ctk.CTkLabel(
            card,
            text="General & Circulation Rules",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(18, 12))

        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(fill="x", padx=22, pady=(0, 16))
        form.grid_columnconfigure((0, 1, 2), weight=1)

        # Row 0: Library Name + Currency
        self.libNameEntry = self._add_field(
            form, "Library Name", settings["libraryName"], row=0, col=0, colSpan=2
        )

        currBox = ctk.CTkFrame(form, fg_color="transparent")
        currBox.grid(row=0, column=2, sticky="ew", padx=(6, 0), pady=(0, 12))
        ctk.CTkLabel(
            currBox,
            text="Currency Symbol",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.currencyMenu = ctk.CTkOptionMenu(
            currBox,
            values=["$", "₹", "€", "£"],
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            fg_color=theme.COLORS["bg_subtle"],
            button_color=theme.COLORS["secondary"],
            button_hover_color=theme.COLORS["secondary_hover"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.currencyMenu.set(settings["currencySymbol"])
        self.currencyMenu.pack(fill="x", pady=(4, 0))

        # Row 1: Loan Window, Renewal Window, Max Renewals
        self.loanDaysEntry = self._add_field(
            form, "Loan Window (Days)", str(settings["loanDays"]), row=1, col=0
        )
        self.renewalDaysEntry = self._add_field(
            form, "Renewal Extension (Days)", str(settings["renewalDays"]), row=1, col=1
        )
        self.maxRenewalsEntry = self._add_field(
            form, "Max Renewals Per Loan", str(settings["maxRenewals"]), row=1, col=2
        )

        # Row 2: Borrow Limit, Fine Rate, Idle Auto-Logout
        self.borrowLimitEntry = self._add_field(
            form, "Max Books Per Member", str(settings["maxBorrowLimit"]), row=2, col=0
        )
        self.fineEntry = self._add_field(
            form, "Daily Late Fine", f"{settings['finePerDay']:.2f}", row=2, col=1
        )
        self.idleEntry = self._add_field(
            form, "Kiosk Auto-Logout (Seconds)", str(settings["idleTimeoutSec"]), row=2, col=2
        )

        # Row 3: Self-signup switch
        toggleRow = ctk.CTkFrame(
            form,
            fg_color=theme.COLORS["bg_subtle"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        toggleRow.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(4, 14))

        self.selfSignupVar = ctk.BooleanVar(value=bool(settings.get("allowSelfSignup", 1)))
        ctk.CTkSwitch(
            toggleRow,
            text="Allow readers to create new Member Cards themselves at the Kiosk",
            variable=self.selfSignupVar,
            font=theme.get_font("body", "bold"),
            text_color=theme.COLORS["text_main"],
            progress_color=theme.COLORS["primary"],
            button_color=theme.COLORS["bg_surface"],
        ).pack(anchor="w", padx=14, pady=12)

        # Save bar
        footer = ctk.CTkFrame(form, fg_color="transparent")
        footer.grid(row=4, column=0, columnspan=3, sticky="ew")

        self.settingsErrorLabel = ctk.CTkLabel(
            footer,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["danger"],
            anchor="w",
        )
        self.settingsErrorLabel.pack(side="left", fill="x", expand=True)

        make_button(
            footer,
            "Save Settings",
            self._handle_save_settings,
            variant="primary",
            width=150,
            height=38,
        ).pack(side="right")

    def _add_field(self, parent, labelText, valueText, row, col, colSpan=1):
        padLeft = 0 if col == 0 else 6
        padRight = 0 if (col + colSpan) >= 3 else 6

        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(
            row=row,
            column=col,
            columnspan=colSpan,
            sticky="ew",
            padx=(padLeft, padRight),
            pady=(0, 12),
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
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        entry.insert(0, valueText)
        entry.pack(fill="x", pady=(4, 0))
        return entry

    def _handle_save_settings(self):
        ok, msg = update_library_settings(
            libraryName=self.libNameEntry.get(),
            currencySymbol=self.currencyMenu.get(),
            loanDaysText=self.loanDaysEntry.get(),
            renewalDaysText=self.renewalDaysEntry.get(),
            maxRenewalsText=self.maxRenewalsEntry.get(),
            maxBorrowLimitText=self.borrowLimitEntry.get(),
            finePerDayText=self.fineEntry.get(),
            idleTimeoutText=self.idleEntry.get(),
            allowSelfSignup=self.selfSignupVar.get(),
        )
        if not ok:
            self.settingsErrorLabel.configure(text=msg)
            return

        self.settingsErrorLabel.configure(text="")
        if self.onSettingsSaved:
            self.onSettingsSaved(msg)
        else:
            self._notify(msg, level="success")

    # ------------------------------------------------------------------
    # Tab 2: Member Directory
    # ------------------------------------------------------------------
    def _build_members_tab(self):
        toolbar = ctk.CTkFrame(
            self.contentHolder,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        toolbar.pack(fill="x", pady=(0, 10))

        inner = ctk.CTkFrame(toolbar, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)

        ctk.CTkEntry(
            inner,
            textvariable=self.searchVar,
            placeholder_text="Search by Member/Librarian ID or name...",
            height=34,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))

        ctk.CTkOptionMenu(
            inner,
            values=["All", "Member", "Librarian"],
            variable=self.roleFilterVar,
            command=lambda _c: self._refresh_members_list(),
            width=125,
            height=34,
            corner_radius=theme.LAYOUT["corner_radius"],
            fg_color=theme.COLORS["bg_subtle"],
            button_color=theme.COLORS["secondary"],
            button_hover_color=theme.COLORS["secondary_hover"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("small", "bold"),
        ).pack(side="left", padx=(0, 10))

        make_button(
            inner,
            "+ Add Account",
            self._open_add_user_dialog,
            variant="primary",
            width=140,
            height=34,
        ).pack(side="right")

        tableCard = ctk.CTkFrame(
            self.contentHolder,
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
        self._configure_member_cols(headerBar)

        for col, text, anchor in [
            (0, "Account ID", "w"),
            (1, "Name", "w"),
            (2, "Role", "center"),
            (3, "Joined", "w"),
            (4, "Loans", "center"),
            (5, "Holds", "center"),
            (6, "Unpaid Fines", "center"),
        ]:
            ctk.CTkLabel(
                headerBar,
                text=text,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor=anchor,
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        self.membersScroll = ctk.CTkScrollableFrame(
            tableCard,
            fg_color=theme.COLORS["bg_surface"],
            corner_radius=0,
        )
        self.membersScroll.pack(fill="both", expand=True, padx=2, pady=2)

        self._refresh_members_list()

    def _configure_member_cols(self, frame):
        frame.grid_columnconfigure(0, minsize=95, weight=0)
        frame.grid_columnconfigure(1, minsize=180, weight=3)
        frame.grid_columnconfigure(2, minsize=100, weight=1)
        frame.grid_columnconfigure(3, minsize=105, weight=1)
        frame.grid_columnconfigure(4, minsize=90, weight=1)
        frame.grid_columnconfigure(5, minsize=80, weight=1)
        frame.grid_columnconfigure(6, minsize=110, weight=1)

    def _on_search_change(self, *_args):
        if self.activeTab != "Member Directory":
            return
        if self.searchAfterJob is not None:
            self.after_cancel(self.searchAfterJob)
        self.searchAfterJob = self.after(180, self._refresh_members_list)

    def _refresh_members_list(self):
        if not hasattr(self, "membersScroll") or not self.membersScroll.winfo_exists():
            return

        for child in self.membersScroll.winfo_children():
            child.destroy()

        members = get_all_members(
            searchQuery=self.searchVar.get(),
            roleFilter=self.roleFilterVar.get(),
        )
        if not members:
            ctk.CTkLabel(
                self.membersScroll,
                text="No accounts matched your search.",
                font=theme.get_font("body"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=42)
            return

        currency = get_settings()["currencySymbol"]

        for idx, m in enumerate(members):
            rowBg = theme.COLORS["bg_surface"] if idx % 2 == 0 else theme.COLORS["bg_subtle"]
            row = ctk.CTkFrame(self.membersScroll, fg_color=rowBg, corner_radius=6)
            row.pack(fill="x", pady=2)
            self._configure_member_cols(row)

            ctk.CTkLabel(
                row,
                text=m["memberId"],
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["accent"],
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=8, pady=10)

            ctk.CTkLabel(
                row,
                text=m["name"],
                font=theme.get_font("body", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
            ).grid(row=0, column=1, sticky="ew", padx=8, pady=10)

            roleBox = ctk.CTkFrame(row, fg_color="transparent")
            roleBox.grid(row=0, column=2, padx=6, pady=8)
            isLib = m["role"] == "librarian"
            ctk.CTkLabel(
                roleBox,
                text=f"  {m['role'].capitalize()}  ",
                font=theme.get_font("small", "bold"),
                fg_color=theme.COLORS["warning_bg"] if isLib else theme.COLORS["secondary"],
                text_color=theme.COLORS["warning"] if isLib else theme.COLORS["secondary_text"],
                corner_radius=999,
                height=24,
            ).pack()

            ctk.CTkLabel(
                row,
                text=m["joinDate"],
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=3, sticky="ew", padx=8, pady=10)

            loanText = str(m["activeLoans"])
            if m["overdueLoans"] > 0:
                loanText += f" ({m['overdueLoans']} late)"
            ctk.CTkLabel(
                row,
                text=loanText,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["danger"] if m["overdueLoans"] > 0 else theme.COLORS["text_main"],
            ).grid(row=0, column=4, padx=6, pady=10)

            ctk.CTkLabel(
                row,
                text=str(m["activeHolds"]),
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
            ).grid(row=0, column=5, padx=6, pady=10)

            fineVal = float(m["unpaidFines"])
            ctk.CTkLabel(
                row,
                text=f"{currency}{fineVal:.2f}" if fineVal > 0 else "—",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["danger"] if fineVal > 0 else theme.COLORS["text_muted"],
            ).grid(row=0, column=6, padx=6, pady=10)

    def _open_add_user_dialog(self):
        def handle_created(userDict):
            self._refresh_members_list()
            self._notify(
                f"Created {userDict['role']} account {userDict['memberId']} for {userDict['name']}.",
                level="success",
            )

        dialog = AddUserDialog(self.winfo_toplevel(), onUserCreated=handle_created)
        if self.onTrackDialog:
            self.onTrackDialog(dialog)


class AddUserDialog(ctk.CTkToplevel):
    def __init__(self, parent, onUserCreated):
        super().__init__(parent)
        self.onUserCreated = onUserCreated

        self.title("Dewey — Add Member or Librarian")
        self.geometry("480x560")
        self.minsize(460, 520)
        self.configure(fg_color=theme.COLORS["bg_window"])
        self.transient(parent)
        self.grab_set()

        card = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(
            card,
            text="Add Library Account",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack(pady=(18, 4))

        ctk.CTkLabel(
            card,
            text="Create a new Member (MEMxxx) or Co-Librarian (LIBxxx) account.",
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
        ).pack(pady=(0, 14))

        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(fill="x", padx=24)

        ctk.CTkLabel(
            form,
            text="Account Role",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.roleMenu = ctk.CTkOptionMenu(
            form,
            values=["Member", "Librarian"],
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            fg_color=theme.COLORS["bg_subtle"],
            button_color=theme.COLORS["secondary"],
            button_hover_color=theme.COLORS["secondary_hover"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.roleMenu.set("Member")
        self.roleMenu.pack(fill="x", pady=(4, 12))

        ctk.CTkLabel(
            form,
            text="Full Name",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.nameEntry = ctk.CTkEntry(
            form,
            placeholder_text="e.g. Meera Menon",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.nameEntry.pack(fill="x", pady=(4, 12))

        ctk.CTkLabel(
            form,
            text="Initial Password (6+ characters)",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.passwordEntry = ctk.CTkEntry(
            form,
            placeholder_text="Enter password",
            show="*",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.passwordEntry.pack(fill="x", pady=(4, 12))

        ctk.CTkLabel(
            form,
            text="Confirm Password",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.confirmEntry = ctk.CTkEntry(
            form,
            placeholder_text="Re-enter password",
            show="*",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.confirmEntry.pack(fill="x", pady=(4, 8))

        self.errorLabel = ctk.CTkLabel(
            form,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["danger"],
            wraplength=360,
        )
        self.errorLabel.pack(fill="x", pady=(2, 10))

        make_button(
            form,
            "Create Account",
            self._handle_create,
            variant="primary",
            height=38,
        ).pack(fill="x", pady=(0, 14))

        self.bind("<Return>", lambda _e: self._handle_create())
        self.after(80, self._focus_dialog)

    def _focus_dialog(self):
        if self.winfo_exists():
            self.lift()
            self.nameEntry.focus_set()

    def _handle_create(self):
        rawPassword = self.passwordEntry.get()
        if rawPassword != self.confirmEntry.get():
            self.errorLabel.configure(text="Passwords do not match.")
            return

        roleValue = "librarian" if self.roleMenu.get() == "Librarian" else "member"
        ok, userDict, errMsg = register_member(
            self.nameEntry.get(),
            rawPassword,
            role=roleValue,
        )
        if not ok:
            self.errorLabel.configure(text=errMsg)
            return

        self.destroy()
        self.onUserCreated(userDict)