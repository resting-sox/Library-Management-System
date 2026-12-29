import customtkinter as ctk
import theme
from core.auth import setup_new_library
from core.seed import seed_demo_library
from ui.components import load_ctk_image, make_button


class SetupWizard(ctk.CTkFrame):
    def __init__(self, parent, onComplete):
        super().__init__(parent, fg_color=theme.COLORS["bg_window"])
        self.onComplete = onComplete

        wrapper = ctk.CTkScrollableFrame(
            self,
            fg_color=theme.COLORS["bg_window"],
        )
        wrapper.pack(fill="both", expand=True, padx=24, pady=18)

        # Header
        headerFrame = ctk.CTkFrame(wrapper, fg_color="transparent")
        headerFrame.pack(fill="x", pady=(6, 18))

        logoImg = load_ctk_image(theme.get_asset_path("logo"), (48, 48))
        if logoImg:
            self.logoRef = logoImg
            ctk.CTkLabel(headerFrame, text="", image=logoImg).pack(pady=(0, 6))

        ctk.CTkLabel(
            headerFrame,
            text="Welcome to Dewey",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack()

        ctk.CTkLabel(
            headerFrame,
            text="Set up a brand-new library on this machine, or explore with a ready-made Demo Library.",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
        ).pack(pady=(4, 0))

        # Two-column layout
        columns = ctk.CTkFrame(wrapper, fg_color="transparent")
        columns.pack(fill="both", expand=True, padx=12)
        columns.grid_columnconfigure(0, weight=3)
        columns.grid_columnconfigure(1, weight=2)

        self._build_new_library_card(columns)
        self._build_demo_card(columns)

    def _build_new_library_card(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 12), pady=6)

        ctk.CTkLabel(
            card,
            text="Set Up a New Library",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(18, 4))

        ctk.CTkLabel(
            card,
            text="Configure your rules and create your Head Librarian (LIB001) account. All rules can be changed later.",
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
            wraplength=500,
        ).pack(fill="x", padx=22, pady=(0, 14))

        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(fill="x", padx=22, pady=(0, 18))
        form.grid_columnconfigure((0, 1), weight=1)

        # Row 0: Library Name + Currency
        self.libNameEntry = self._add_labeled_entry(
            form, "Library Name", "e.g. Oakwood Community Library", row=0, col=0
        )

        currFrame = ctk.CTkFrame(form, fg_color="transparent")
        currFrame.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=(0, 10))
        ctk.CTkLabel(
            currFrame,
            text="Currency Symbol",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.currencyMenu = ctk.CTkOptionMenu(
            currFrame,
            values=["$", "₹", "€", "£"],
            height=34,
            corner_radius=theme.LAYOUT["corner_radius"],
            fg_color=theme.COLORS["bg_subtle"],
            button_color=theme.COLORS["secondary"],
            button_hover_color=theme.COLORS["secondary_hover"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.currencyMenu.set("$")
        self.currencyMenu.pack(fill="x", pady=(4, 0))

        # Row 1: Loan Days + Borrow Limit
        self.loanDaysEntry = self._add_labeled_entry(
            form, "Loan Window (Days)", "14", row=1, col=0, defaultValue="14"
        )
        self.borrowLimitEntry = self._add_labeled_entry(
            form, "Max Books Per Member", "3", row=1, col=1, defaultValue="3"
        )

        # Row 2: Daily Fine + Idle Timeout
        self.fineEntry = self._add_labeled_entry(
            form, "Daily Late Fine", "0.50", row=2, col=0, defaultValue="0.50"
        )
        self.idleEntry = self._add_labeled_entry(
            form, "Kiosk Auto-Logout (Seconds)", "60", row=2, col=1, defaultValue="60"
        )

        # Divider
        divider = ctk.CTkFrame(form, height=1, fg_color=theme.COLORS["border"])
        divider.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 12))

        # Row 4: Librarian Name
        self.ownerNameEntry = self._add_labeled_entry(
            form, "Head Librarian Name", "e.g. Alex Rivera", row=4, col=0, colSpan=2
        )

        # Row 5: Passwords
        self.passwordEntry = self._add_labeled_entry(
            form, "Librarian Password (6+ chars)", "Choose password", row=5, col=0, show="*"
        )
        self.confirmEntry = self._add_labeled_entry(
            form, "Confirm Password", "Re-enter password", row=5, col=1, show="*"
        )

        self.errorLabel = ctk.CTkLabel(
            form,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["danger"],
            wraplength=500,
            anchor="w",
        )
        self.errorLabel.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(4, 10))

        make_button(
            form,
            "Create Library & Open Desk",
            self.handle_create_library,
            variant="primary",
            height=40,
        ).grid(row=7, column=0, columnspan=2, sticky="ew")

    def _build_demo_card(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.grid(row=0, column=1, sticky="nsew", padx=(12, 0), pady=6)

        ctk.CTkLabel(
            card,
            text="Launch Demo Library",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(18, 4))

        ctk.CTkLabel(
            card,
            text="Testing Dewey? Load a ready-to-use sample library right away with zero manual setup.",
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=320,
        ).pack(fill="x", padx=22, pady=(0, 14))

        detailsBox = ctk.CTkFrame(
            card,
            fg_color=theme.COLORS["bg_subtle"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        detailsBox.pack(fill="x", padx=22, pady=(0, 18))

        demoNotes = (
            "Includes:\n"
            "• 12 pre-cataloged books (with duplicate copies)\n"
            "• 1 active loan, 1 overdue loan, & 1 reservation\n"
            "• Demo Librarian: LIB001 / admin123\n"
            "• Demo Member: MEM001 / member123"
        )
        ctk.CTkLabel(
            detailsBox,
            text=demoNotes,
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_main"],
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=14, pady=12)

        make_button(
            card,
            "Launch Demo Library",
            self.handle_launch_demo,
            variant="secondary",
            height=40,
        ).pack(fill="x", padx=22, pady=(0, 18))

    def _add_labeled_entry(
        self, parent, labelText, placeholder, row, col, colSpan=1, defaultValue="", show=""
    ):
        padX = (0, 8) if col == 0 and colSpan == 1 else ((8, 0) if col == 1 else (0, 0))
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=col, columnspan=colSpan, sticky="ew", padx=padX, pady=(0, 10))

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
            show=show,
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

    def handle_create_library(self):
        ok, librarianUser, errMsg = setup_new_library(
            libraryName=self.libNameEntry.get(),
            currencySymbol=self.currencyMenu.get(),
            loanDaysText=self.loanDaysEntry.get(),
            maxBorrowLimitText=self.borrowLimitEntry.get(),
            finePerDayText=self.fineEntry.get(),
            idleTimeoutText=self.idleEntry.get(),
            librarianName=self.ownerNameEntry.get(),
            rawPassword=self.passwordEntry.get(),
            confirmPassword=self.confirmEntry.get(),
        )
        if not ok:
            self.errorLabel.configure(text=errMsg)
            return

        welcomeMsg = (
            f"Library created! Your Head Librarian ID is {librarianUser['memberId']}. "
            "Save it for future sign-ins."
        )
        self.onComplete(initialUser=librarianUser, welcomeMessage=welcomeMsg)

    def handle_launch_demo(self):
        seed_demo_library()
        welcomeMsg = (
            "Demo Library ready! Sign in with LIB001 (admin123) for Librarian Desk "
            "or MEM001 (member123) for Member Kiosk."
        )
        self.onComplete(initialUser=None, welcomeMessage=welcomeMsg)