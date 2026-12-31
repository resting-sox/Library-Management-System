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
from ui.alert_dialogs import AlertPopupDialog, IdleLogoutCountdownDialog


class AppWindow(ctk.CTkFrame):
    def __init__(self, rootWindow, initialUser=None, welcomeMessage=None):
        super().__init__(rootWindow, fg_color=theme.COLORS["bg_window"])
        self.rootWindow = rootWindow
        self.settings = get_settings()
        self.currentUser = initialUser
        self.activePageKey = "librarian_desk" if (initialUser and initialUser["role"] == "librarian") else "catalog"
        self.openDialogs = []
        self.navButtons = {}
        self.activeAutoAlert = None
        self.idleWarningDialog = None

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
            self.after(
                250,
                lambda msg=welcomeMessage: self.show_alert(
                    msg,
                    level="success",
                    title="Welcome to Dewey",
                    persistent=False,
                    durationMs=5000,
                ),
            )

        self._schedule_idle_check()

    # ------------------------------------------------------------------
    # Activity & Idle Auto-Logout (with Live Countdown Popup)
    # ------------------------------------------------------------------
    def _bind_activity_listeners(self):
        for eventName in ("<Motion>", "<KeyPress>", "<ButtonPress>", "<MouseWheel>"):
            self.rootWindow.bind_all(eventName, self.reset_idle_timer, add="+")

    def reset_idle_timer(self, _event=None):
        # Ignore background mouse jitter while the countdown popup is actively visible
        if self.idleWarningDialog is not None and self.idleWarningDialog.winfo_exists():
            return
        self.lastActivityTime = time.monotonic()
        if hasattr(self, "idleStatusLabel") and self.idleStatusLabel.winfo_exists():
            self.idleStatusLabel.configure(text="")

    def _stay_signed_in_from_popup(self):
        self.idleWarningDialog = None
        self.lastActivityTime = time.monotonic()
        if hasattr(self, "idleStatusLabel") and self.idleStatusLabel.winfo_exists():
            self.idleStatusLabel.configure(text="")

    def _close_idle_warning_dialog(self):
        if self.idleWarningDialog is not None:
            try:
                self.idleWarningDialog.close_safely()
            except Exception:
                pass
            self.idleWarningDialog = None

    def _schedule_idle_check(self):
        if self.winfo_exists():
            self.idleJob = self.after(1000, self._idle_tick)

    def _idle_tick(self):
        if not self.winfo_exists():
            return

        if self.currentUser is not None:
            idleLimit = max(15, int(self.settings.get("idleTimeoutSec", 60)))
            warnWindow = 15 if idleLimit >= 20 else max(5, idleLimit // 2)
            elapsed = time.monotonic() - self.lastActivityTime
            remaining = int(idleLimit - elapsed)

            if remaining <= 0:
                self._close_idle_warning_dialog()
                self.logout_user(
                    reason="Session timed out due to inactivity. Returned to Kiosk Mode.",
                )
            elif remaining <= warnWindow:
                if hasattr(self, "idleStatusLabel") and self.idleStatusLabel.winfo_exists():
                    self.idleStatusLabel.configure(text=f"Auto-logout in {remaining}s")

                if self.idleWarningDialog is None or not self.idleWarningDialog.winfo_exists():
                    self.idleWarningDialog = IdleLogoutCountdownDialog(
                        self.rootWindow,
                        userName=self.currentUser["name"],
                        memberId=self.currentUser["memberId"],
                        remainingSec=remaining,
                        totalWarnSec=warnWindow,
                        onStaySignedIn=self._stay_signed_in_from_popup,
                        onLogoutNow=lambda: self.logout_user("You have been logged out."),
                    )
                else:
                    self.idleWarningDialog.update_countdown(remaining, warnWindow)
        else:
            self._close_idle_warning_dialog()

        self._schedule_idle_check()

    # ------------------------------------------------------------------
    # Centralized Popup Alerts (Auto-Dismiss vs. Must-Close)
    # ------------------------------------------------------------------
    def show_alert(
        self,
        message,
        level="info",
        title=None,
        details=None,
        persistent=None,
        durationMs=3800,
        buttonText=None,
    ):
        if not self.winfo_exists():
            return

        lowMsg = (message or "").lower()

        # Auto-classify hold/fine/error alerts as persistent unless explicitly overridden
        if persistent is None:
            isCriticalText = any(
                key in lowMsg
                for key in ("hold alert", "unpaid fine", "overdue fine", "late fine", "fine of")
            )
            persistent = isCriticalText or level in ("danger", "hold", "fine")

        if not title:
            if "hold alert" in lowMsg or level == "hold":
                title = "Reservation Hold Alert"
                level = "hold"
            elif any(k in lowMsg for k in ("unpaid fine", "overdue fine", "late fine", "fine of")) or level == "fine":
                title = "Overdue Fine Alert"
                level = "fine"
            elif "renew" in lowMsg:
                title = "Book Renewed" if level == "success" else "Renewal Notice"
            elif "borrow" in lowMsg and level == "success":
                title = "Book Checked Out"
            elif "return" in lowMsg and level == "success":
                title = "Book Returned"
            elif level == "success":
                title = "Success"
            elif level == "warning":
                title = "Notice"
            elif level == "danger":
                title = "Action Blocked"
            else:
                title = "Library Notice"

        # Replace any previous auto-dismiss popup so rapid clicks never stack
        if not persistent and self.activeAutoAlert is not None:
            try:
                if self.activeAutoAlert.winfo_exists():
                    self.activeAutoAlert._close()
            except Exception:
                pass
            self.activeAutoAlert = None

        dialog = AlertPopupDialog(
            self.rootWindow,
            title=title,
            message=message,
            level=level,
            details=details,
            persistent=persistent,
            autoCloseMs=durationMs,
            buttonText=buttonText,
        )
        if not persistent:
            self.activeAutoAlert = dialog
        self._track_dialog(dialog)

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
            self.navigate("account")
            self.show_alert(
                f"Member card {userDict['memberId']} created and signed in! Save your ID for future visits.",
                level="success",
                title="Member Card Created",
                persistent=True,
                buttonText="Got It — Continue",
            )

        dialog = SignupDialog(self.rootWindow, onSignupSuccess=handle_success)
        self._track_dialog(dialog)

    def logout_user(self, reason="You have been logged out."):
        self._close_idle_warning_dialog()
        for dialog in list(self.openDialogs):
            if dialog.winfo_exists():
                dialog.destroy()
        self.openDialogs.clear()
        self.activeAutoAlert = None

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
        self.show_alert(message, level="success", title="Settings Saved", persistent=False)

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
    # Navigation
    # ------------------------------------------------------------------
    def navigate(self, pageKey):
        if pageKey == "account" and self.currentUser is None:
            self.open_login_dialog(
                promptTitle="Sign In for My Account",
                promptSubtitle="Log in with your Member ID to view your loans, fines, and reservations.",
                afterLoginPage="account",
            )
            return

        if pageKey.startswith("librarian_"):
            if self.currentUser is None or self.currentUser["role"] != "librarian":
                self.show_alert(
                    "Librarian permissions are required to access that section.",
                    level="danger",
                    title="Librarian Access Only",
                    persistent=True,
                )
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
                onNotify=self.show_alert,
                onRequireLogin=self.open_login_dialog,
                onTrackDialog=self._track_dialog,
            )
            catalogScreen.pack(fill="both", expand=True)
        elif pageKey == "account":
            accountScreen = AccountView(
                self.pageContainer,
                currentUser=self.currentUser,
                onNotify=self.show_alert,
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
                onNotify=self.show_alert,
                onTrackDialog=self._track_dialog,
            )
            deskScreen.pack(fill="both", expand=True)
        elif pageKey == "librarian_books":
            booksScreen = LibrarianBooksView(
                self.pageContainer,
                onNotify=self.show_alert,
                onTrackDialog=self._track_dialog,
            )
            booksScreen.pack(fill="both", expand=True)
        elif pageKey == "librarian_settings":
            settingsScreen = LibrarianSettingsView(
                self.pageContainer,
                onSettingsSaved=self.handle_settings_saved,
                onNotify=self.show_alert,
                onTrackDialog=self._track_dialog,
            )
            settingsScreen.pack(fill="both", expand=True)