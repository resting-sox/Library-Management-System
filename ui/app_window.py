import time
import customtkinter as ctk
import theme
from core.database import get_db_connection, get_settings
from ui.components import LoginDialog, SignupDialog, ToastBanner, load_ctk_image, make_button
from ui.catalog_view import CatalogView
from ui.librarian_books import LibrarianBooksView
from ui.librarian_desk import LibrarianDeskView
from ui.account_view import AccountView
from ui.librarian_settings import LibrarianSettingsView
from ui.quiz_view import QuizView
from ui.ad_widget import FakeAdDialog, SidebarAdCard, pick_random_ad
from ui.cutout_text import CutoutTitleLabel


class AppWindow(ctk.CTkFrame):
    def __init__(self, rootWindow, initialUser=None, welcomeMessage=None):
        super().__init__(rootWindow, fg_color=theme.COLORS["bg_window"])
        self.rootWindow = rootWindow
        self.settings = get_settings()
        self.currentUser = initialUser
        self.activePageKey = "librarian_desk" if (initialUser and initialUser["role"] == "librarian") else "catalog"
        self.openDialogs = []
        self.navButtons = {}

        # Idle auto-logout tracking
        self.lastActivityTime = time.monotonic()
        self.idleJob = None
        self._bind_activity_listeners()

        # Layout: Top Bar + Body (Sidebar | Content)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.topBar = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=0,
            height=62,
        )
        self.topBar.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.topBar.grid_propagate(False)

        self.sidebar = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_sidebar"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=0,
            width=theme.LAYOUT["sidebar_width"],
        )
        self.sidebar.grid(row=1, column=0, sticky="nsw")
        self.sidebar.grid_propagate(False)

        self.mainArea = ctk.CTkFrame(self, fg_color=theme.COLORS["bg_window"], corner_radius=0)
        self.mainArea.grid(row=1, column=1, sticky="nsew")

        self.toast = ToastBanner(self.mainArea)
        self.pageContainer = ctk.CTkFrame(self.mainArea, fg_color=theme.COLORS["bg_window"])
        self.pageContainer.pack(
            fill="both",
            expand=True,
            padx=theme.LAYOUT["padding"],
            pady=theme.LAYOUT["padding"],
        )

        self.refresh_chrome()
        self.navigate(self.activePageKey)

        if welcomeMessage:
            self.toast.show(welcomeMessage, level="success", durationMs=6500)

        self._schedule_idle_check()

    # ------------------------------------------------------------------
    # Activity & Idle Auto-Logout
    # ------------------------------------------------------------------
    def _bind_activity_listeners(self):
        for eventName in ("<Motion>", "<KeyPress>", "<ButtonPress>", "<MouseWheel>"):
            self.rootWindow.bind_all(eventName, self.reset_idle_timer, add="+")

    def reset_idle_timer(self, _event=None):
        self.lastActivityTime = time.monotonic()
        if hasattr(self, "idleStatusLabel") and self.idleStatusLabel.winfo_exists():
            self.idleStatusLabel.configure(text="")

    def _schedule_idle_check(self):
        if self.winfo_exists():
            self.idleJob = self.after(1000, self._idle_tick)

    def _idle_tick(self):
        if not self.winfo_exists():
            return

        if self.currentUser is not None:
            idleLimit = max(15, int(self.settings.get("idleTimeoutSec", 60)))
            elapsed = time.monotonic() - self.lastActivityTime
            remaining = int(idleLimit - elapsed)

            if remaining <= 0:
                self.logout_user(reason="Session timed out due to inactivity. Returned to Kiosk Mode.")
            elif remaining <= 15 and hasattr(self, "idleStatusLabel") and self.idleStatusLabel.winfo_exists():
                self.idleStatusLabel.configure(text=f"Auto-logout in {remaining}s")

        self._schedule_idle_check()

    # ------------------------------------------------------------------
    # Top Bar & Sidebar Rendering
    # ------------------------------------------------------------------
    def refresh_chrome(self):
        self.settings = get_settings()
        self.rootWindow.title(f"Dewey — {self.settings['libraryName']}")
        self._build_top_bar()
        self._build_sidebar()

    def _build_top_bar(self):
        for child in self.topBar.winfo_children():
            child.destroy()

        leftBox = ctk.CTkFrame(self.topBar, fg_color="transparent")
        leftBox.pack(side="left", padx=18, pady=10)

        logoImg = load_ctk_image(theme.get_asset_path("logo"), (32, 32))
        if logoImg:
            self.logoRef = logoImg
            ctk.CTkLabel(leftBox, text="", image=logoImg).pack(side="left", padx=(0, 10))

        self.topTitleRef = CutoutTitleLabel(
            leftBox,
            text=self.settings["libraryName"],
            letterHeight=28,
            letterGap=3,
            wordGap=12,
            maxWidth=470,
        )
        self.topTitleRef.pack(side="left")

        isLibrarian = self.currentUser is not None and self.currentUser["role"] == "librarian"
        modeText = "Librarian Desk" if isLibrarian else "Kiosk Mode"
        modeBg = theme.COLORS["warning_bg"] if isLibrarian else theme.COLORS["bg_subtle"]
        modeFg = theme.COLORS["warning"] if isLibrarian else theme.COLORS["text_muted"]

        modeBadge = ctk.CTkLabel(
            leftBox,
            text=f"  {modeText}  ",
            font=theme.get_font("small", "bold"),
            fg_color=modeBg,
            text_color=modeFg,
            corner_radius=999,
            height=24,
        )
        modeBadge.pack(side="left", padx=(12, 0))

        rightBox = ctk.CTkFrame(self.topBar, fg_color="transparent")
        rightBox.pack(side="right", padx=18, pady=10)

        self.idleStatusLabel = ctk.CTkLabel(
            rightBox,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["warning"],
        )
        self.idleStatusLabel.pack(side="left", padx=(0, 12))

        if self.currentUser is None:
            if self.settings.get("allowSelfSignup", 1):
                make_button(
                    rightBox,
                    "Get Member Card",
                    self.open_signup_dialog,
                    variant="outline",
                    height=34,
                ).pack(side="left", padx=(0, 8))

            make_button(
                rightBox,
                "Sign In",
                self.open_login_dialog,
                variant="primary",
                height=34,
            ).pack(side="left")
        else:
            userSummary = f"{self.currentUser['name']} ({self.currentUser['memberId']})"
            ctk.CTkLabel(
                rightBox,
                text=userSummary,
                font=theme.get_font("body", "bold"),
                text_color=theme.COLORS["text_main"],
            ).pack(side="left", padx=(0, 12))

            make_button(
                rightBox,
                "Switch User / Log Out",
                lambda: self.logout_user("You have been logged out."),
                variant="outline",
                height=34,
            ).pack(side="left")

    def _build_sidebar(self):
        for child in self.sidebar.winfo_children():
            child.destroy()
        self.navButtons = {}

        topSection = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        topSection.pack(fill="both", expand=True, padx=12, pady=16)

        ctk.CTkLabel(
            topSection,
            text="LIBRARY KIOSK",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x", padx=8, pady=(0, 6))

        isLibrarian = self.currentUser is not None and self.currentUser["role"] == "librarian"

        self._add_nav_button(topSection, "catalog", "Browse Catalog")
        if not isLibrarian:
            self._add_nav_button(topSection, "account", "My Account")
        self._add_nav_button(topSection, "quiz", "Library Quiz")

        if isLibrarian:
            ctk.CTkFrame(topSection, height=1, fg_color=theme.COLORS["border"]).pack(
                fill="x", padx=6, pady=14
            )

        if self.currentUser and self.currentUser["role"] == "librarian":
            ctk.CTkFrame(topSection, height=1, fg_color=theme.COLORS["border"]).pack(
                fill="x", padx=6, pady=14
            )
            ctk.CTkLabel(
                topSection,
                text="LIBRARIAN DESK",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            ).pack(fill="x", padx=8, pady=(0, 6))

            self._add_nav_button(topSection, "librarian_desk", "Circulation & Fines")
            self._add_nav_button(topSection, "librarian_books", "Manage Books")
            self._add_nav_button(topSection, "librarian_settings", "Library Settings")

        # Bottom sidebar quick action
        bottomSection = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        bottomSection.pack(fill="x", side="bottom", padx=12, pady=14)

        SidebarAdCard(bottomSection, onTrackDialog=self._track_dialog).pack(
            fill="x", pady=(0, 10)
        )

        if self.currentUser is None:
            make_button(
                bottomSection,
                "Librarian Login",
                lambda: self.open_login_dialog(
                    promptTitle="Librarian Login",
                    promptSubtitle="Sign in with your Librarian ID (e.g. LIB001) to access management tools.",
                ),
                variant="secondary",
                height=34,
            ).pack(fill="x")

        idleSec = self.settings.get("idleTimeoutSec", 60)
        ctk.CTkLabel(
            bottomSection,
            text=f"Auto-logout: {idleSec}s idle",
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
        ).pack(pady=(8, 0))

        self._highlight_active_nav()

    def _add_nav_button(self, parent, pageKey, label):
        btn = ctk.CTkButton(
            parent,
            text=label,
            anchor="w",
            height=38,
            corner_radius=theme.LAYOUT["corner_radius"],
            font=theme.get_font("body", "bold"),
            command=lambda key=pageKey: self.navigate(key),
        )
        btn.pack(fill="x", pady=3)
        self.navButtons[pageKey] = btn

    def _highlight_active_nav(self):
        for pageKey, btn in self.navButtons.items():
            if pageKey == self.activePageKey:
                btn.configure(
                    fg_color=theme.COLORS["primary"],
                    hover_color=theme.COLORS["primary_hover"],
                    text_color=theme.COLORS["primary_text"],
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=theme.COLORS["secondary"],
                    text_color=theme.COLORS["text_main"],
                )

    # ------------------------------------------------------------------
    # Authentication Flows
    # ------------------------------------------------------------------
    def _track_dialog(self, dialog):
        self.openDialogs = [d for d in self.openDialogs if d.winfo_exists()]
        self.openDialogs.append(dialog)

    def open_login_dialog(
        self,
        promptTitle="Sign In",
        promptSubtitle="Enter your Member ID or Librarian ID and password.",
        afterLoginPage=None,
    ):
        def handle_success(userDict):
            self.currentUser = userDict
            self.reset_idle_timer()
            self.refresh_chrome()
            self.toast.show(f"Welcome, {userDict['name']} ({userDict['memberId']})!", level="success")
            if afterLoginPage:
                self.navigate(afterLoginPage)
            elif userDict["role"] == "librarian":
                self.navigate("librarian_desk")
            else:
                self.navigate("catalog")
            self.after(
                200,
                lambda: self.show_random_ad_popup(
                    "SIGNED IN • SPONSORED AD BREAK"
                ),
            )

        dialog = LoginDialog(
            self.rootWindow,
            onLoginSuccess=handle_success,
            isDemoMode=bool(self.settings.get("isDemoMode", 0)),
            allowSelfSignup=bool(self.settings.get("allowSelfSignup", 1)),
            onOpenSignup=self.open_signup_dialog,
            promptTitle=promptTitle,
            promptSubtitle=promptSubtitle,
        )
        self._track_dialog(dialog)

    def open_signup_dialog(self):
        def handle_success(userDict):
            self.currentUser = userDict
            self.reset_idle_timer()
            self.refresh_chrome()
            self.toast.show(
                f"Member card {userDict['memberId']} created and signed in!",
                level="success",
            )
            self.navigate("account")

        dialog = SignupDialog(self.rootWindow, onSignupSuccess=handle_success)
        self._track_dialog(dialog)

    def logout_user(self, reason="You have been logged out."):
        for dialog in list(self.openDialogs):
            if dialog.winfo_exists():
                dialog.destroy()
        self.openDialogs.clear()

        self.currentUser = None
        self.activePageKey = "catalog"
        self.refresh_chrome()
        self.navigate("catalog")
        self.toast.show(reason, level="info")
        self.after(
            200,
            lambda: self.show_random_ad_popup(
                "LOGGED OUT • SPONSORED AD BREAK"
            ),
        )

    def handle_settings_saved(self, message):
        self.refresh_chrome()
        self.toast.show(message, level="success")

    def show_random_ad_popup(self, headerNote=None):
        if not self.winfo_exists():
            return
        ad, adIndex = pick_random_ad(excludeIndex=getattr(self, "_lastAdIndex", None))
        self._lastAdIndex = adIndex
        dialog = FakeAdDialog(
            self.winfo_toplevel(),
            ad=ad,
            headerNote=headerNote,
        )
        self._track_dialog(dialog)

    # ------------------------------------------------------------------
    # Navigation & Milestone 2 Views
    # ------------------------------------------------------------------
    def navigate(self, pageKey):
        # Protect account & librarian routes
        if pageKey == "account" and self.currentUser is None:
            self.open_login_dialog(
                promptTitle="Sign In for My Account",
                promptSubtitle="Log in with your Member ID to view your loans, fines, and reservations.",
                afterLoginPage="account",
            )
            return

        if pageKey.startswith("librarian_"):
            if self.currentUser is None or self.currentUser["role"] != "librarian":
                self.toast.show("Librarian permissions are required to access that section.", level="danger")
                return

        self.activePageKey = pageKey
        self._highlight_active_nav()

        for child in self.pageContainer.winfo_children():
            child.destroy()

        if pageKey == "catalog":
            catalogScreen = CatalogView(
                self.pageContainer,
                currentUser=self.currentUser,
                settings=self.settings,
                onNotify=self.toast.show,
                onRequireLogin=self.open_login_dialog,
                onTrackDialog=self._track_dialog,
            )
            catalogScreen.pack(fill="both", expand=True)
        elif pageKey == "account":
            accountScreen = AccountView(
                self.pageContainer,
                currentUser=self.currentUser,
                onNotify=self.toast.show,
                onTrackDialog=self._track_dialog,
            )
            accountScreen.pack(fill="both", expand=True)
        elif pageKey == "quiz":
            quizScreen = QuizView(
                self.pageContainer,
                currentUser=self.currentUser,
                onReturnToCatalog=lambda: self.navigate("catalog"),
            )
            quizScreen.pack(fill="both", expand=True)
        elif pageKey == "librarian_desk":
            deskScreen = LibrarianDeskView(
                self.pageContainer,
                onNotify=self.toast.show,
                onTrackDialog=self._track_dialog,
            )
            deskScreen.pack(fill="both", expand=True)
        elif pageKey == "librarian_books":
            booksScreen = LibrarianBooksView(
                self.pageContainer,
                onNotify=self.toast.show,
                onTrackDialog=self._track_dialog,
            )
            booksScreen.pack(fill="both", expand=True)
        elif pageKey == "librarian_settings":
            settingsScreen = LibrarianSettingsView(
                self.pageContainer,
                onSettingsSaved=self.handle_settings_saved,
                onNotify=self.toast.show,
                onTrackDialog=self._track_dialog,
            )
            settingsScreen.pack(fill="both", expand=True)

    def _render_account_overview(self):
        card = ctk.CTkFrame(
            self.pageContainer,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(
            card,
            text=self.currentUser["name"],
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(20, 4))

        infoText = (
            f"Account ID: {self.currentUser['memberId']}    |    "
            f"Role: {self.currentUser['role'].capitalize()}    |    "
            f"Member Since: {self.currentUser['joinDate']}"
        )
        ctk.CTkLabel(
            card,
            text=infoText,
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(0, 18))

        noteCard = ctk.CTkFrame(
            self.pageContainer,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        noteCard.pack(fill="both", expand=True)

        ctk.CTkLabel(
            noteCard,
            text="Loans, Fines & Reservations",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(18, 6))

        ctk.CTkLabel(
            noteCard,
            text=(
                f"Active borrow limit: {self.settings['maxBorrowLimit']} books  •  "
                f"Loan window: {self.settings['loanDays']} days  •  "
                f"Late fine: {self.settings['currencySymbol']}{self.settings['finePerDay']:.2f}/day\n\n"
                "Your active borrowed books, overdue status, unpaid fines, and reservation queue "
                "will appear right here once Milestones 5 & 6 are wired in."
            ),
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=22, pady=(0, 20))

    def _render_milestone_placeholder(self, pageKey):
        conn = get_db_connection()
        try:
            bookCount = conn.execute("SELECT COUNT(*) AS count FROM books").fetchone()["count"]
            availableCount = conn.execute(
                "SELECT COUNT(*) AS count FROM books WHERE isBorrowed = 0"
            ).fetchone()["count"]
            memberCount = conn.execute(
                "SELECT COUNT(*) AS count FROM members WHERE role = 'member'"
            ).fetchone()["count"]
        finally:
            conn.close()

        copyMap = {
            "catalog": (
                "Kiosk Book Catalog",
                f"{bookCount} books indexed  •  {availableCount} currently available on the shelves.",
                "Milestone 3 plugs the live searchable catalog table, filters, copy-count badges, and Book Details modal right into this screen.",
            ),
            "librarian_desk": (
                "Librarian Circulation & Fines Desk",
                f"{bookCount - availableCount} books currently checked out across {memberCount} registered members.",
                "Milestone 5 plugs book returns, librarian-only renewals, unpaid fine tick-offs, and reservation hold alerts into this screen.",
            ),
            "librarian_books": (
                "Manage Library Books",
                f"{bookCount} catalog records active in library.db.",
                "Milestone 4 plugs Register Book (7-digit AABBCCC IDs + Open Library auto-fill), Edit Book, and Safe Remove Book into this screen.",
            ),
            "librarian_settings": (
                "Library Settings & Member Directory",
                (
                    f"Library: {self.settings['libraryName']}  •  "
                    f"Loan: {self.settings['loanDays']} days  •  "
                    f"Limit: {self.settings['maxBorrowLimit']} books  •  "
                    f"Fine: {self.settings['currencySymbol']}{self.settings['finePerDay']:.2f}/day  •  "
                    f"Idle Logout: {self.settings['idleTimeoutSec']}s"
                ),
                "Milestone 6 plugs live rule editing, self-signup toggles, and member directory controls into this screen.",
            ),
        }

        heading, subtitle, note = copyMap[pageKey]

        card = ctk.CTkFrame(
            self.pageContainer,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(fill="both", expand=True)

        ctk.CTkLabel(
            card,
            text=heading,
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=24, pady=(24, 6))

        ctk.CTkLabel(
            card,
            text=subtitle,
            font=theme.get_font("subheading"),
            text_color=theme.COLORS["accent"],
            anchor="w",
        ).pack(fill="x", padx=24, pady=(0, 14))

        ctk.CTkLabel(
            card,
            text=note,
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            justify="left",
            anchor="w",
            wraplength=700,
        ).pack(fill="x", padx=24)