import customtkinter as ctk
from PIL import Image
import theme
from core.auth import authenticate_user, register_member


def load_ctk_image(path, size):
    if not path:
        return None
    try:
        pilImage = Image.open(path)
        return ctk.CTkImage(light_image=pilImage, dark_image=pilImage, size=size)
    except Exception:
        return None


def make_button(parent, text, command, variant="primary", width=0, height=36):
    if variant == "primary":
        fg = theme.COLORS["primary"]
        hover = theme.COLORS["primary_hover"]
        textColor = theme.COLORS["primary_text"]
        borderW = 0
        borderC = fg
    elif variant == "secondary":
        fg = theme.COLORS["secondary"]
        hover = theme.COLORS["secondary_hover"]
        textColor = theme.COLORS["secondary_text"]
        borderW = 0
        borderC = fg
    elif variant == "danger":
        fg = theme.COLORS["danger"]
        hover = theme.COLORS["primary_hover"]
        textColor = theme.COLORS["primary_text"]
        borderW = 0
        borderC = fg
    else:  # outline
        fg = theme.COLORS["bg_surface"]
        hover = theme.COLORS["bg_subtle"]
        textColor = theme.COLORS["text_main"]
        borderW = theme.LAYOUT["border_width"]
        borderC = theme.COLORS["border"]

    kwargs = {
        "text": text,
        "command": command,
        "fg_color": fg,
        "hover_color": hover,
        "text_color": textColor,
        "border_width": borderW,
        "border_color": borderC,
        "corner_radius": theme.LAYOUT["corner_radius"],
        "font": theme.get_font("body", "bold"),
        "height": height,
    }
    if width > 0:
        kwargs["width"] = width
    return ctk.CTkButton(parent, **kwargs)


class ToastBanner(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(
            parent,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_width=theme.LAYOUT["border_width"],
        )
        self.hideJob = None

        self.messageLabel = ctk.CTkLabel(
            self,
            text="",
            font=theme.get_font("body", "bold"),
            anchor="w",
            justify="left",
        )
        self.messageLabel.pack(side="left", fill="x", expand=True, padx=14, pady=9)

        self.closeBtn = ctk.CTkButton(
            self,
            text="✕",
            width=26,
            height=26,
            fg_color="transparent",
            hover_color=theme.COLORS["bg_subtle"],
            text_color=theme.COLORS["text_muted"],
            font=theme.get_font("small", "bold"),
            command=self.hide,
        )
        self.closeBtn.pack(side="right", padx=(0, 8), pady=6)

    def show(self, message, level="info", durationMs=4500):
        palette = {
            "success": (theme.COLORS["success_bg"], theme.COLORS["success"]),
            "warning": (theme.COLORS["warning_bg"], theme.COLORS["warning"]),
            "danger": (theme.COLORS["danger_bg"], theme.COLORS["danger"]),
            "info": (theme.COLORS["bg_subtle"], theme.COLORS["text_main"]),
        }
        bgColor, fgColor = palette.get(level, palette["info"])

        self.configure(fg_color=bgColor, border_color=fgColor)
        self.messageLabel.configure(text=message, text_color=fgColor)
        self.closeBtn.configure(text_color=fgColor)

        if self.hideJob is not None:
            self.after_cancel(self.hideJob)
            self.hideJob = None

        self.pack(fill="x", padx=theme.LAYOUT["padding"], pady=(theme.LAYOUT["padding"], 0))
        if durationMs > 0:
            self.hideJob = self.after(durationMs, self.hide)

    def hide(self):
        if self.hideJob is not None:
            self.after_cancel(self.hideJob)
            self.hideJob = None
        self.pack_forget()


class LoginDialog(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        onLoginSuccess,
        isDemoMode=False,
        allowSelfSignup=True,
        onOpenSignup=None,
        promptTitle="Sign In",
        promptSubtitle="Enter your Member ID or Librarian ID and password.",
    ):
        super().__init__(parent)
        self.onLoginSuccess = onLoginSuccess
        self.onOpenSignup = onOpenSignup

        self.title(f"Dewey — {promptTitle}")
        self.geometry("460x540" if isDemoMode else "460x440")
        self.minsize(440,440)
        self.resizable(False, False)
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
            text=promptTitle,
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack(pady=(18, 4))

        ctk.CTkLabel(
            card,
            text=promptSubtitle,
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            wraplength=330,
        ).pack(pady=(0, 14))

        formFrame = ctk.CTkFrame(card, fg_color="transparent")
        formFrame.pack(fill="x", padx=24)

        ctk.CTkLabel(
            formFrame,
            text="Member or Librarian ID",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.idEntry = ctk.CTkEntry(
            formFrame,
            placeholder_text="e.g. MEM001 or LIB001",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.idEntry.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(
            formFrame,
            text="Password",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.passwordEntry = ctk.CTkEntry(
            formFrame,
            placeholder_text="Enter password",
            show="*",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.passwordEntry.pack(fill="x", pady=(4, 6))

        self.errorLabel = ctk.CTkLabel(
            formFrame,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["danger"],
            wraplength=330,
        )
        self.errorLabel.pack(fill="x", pady=(2, 8))

        make_button(formFrame, "Sign In", self.handle_submit, variant="primary", height=38).pack(
            fill="x", pady=(0, 8)
        )

        if isDemoMode:
            demoBox = ctk.CTkFrame(
                formFrame,
                fg_color=theme.COLORS["bg_subtle"],
                corner_radius=theme.LAYOUT["corner_radius"],
            )
            demoBox.pack(fill="x", pady=(4, 8))

            ctk.CTkLabel(
                demoBox,
                text="Demo Quick-Fill (Reviewers)",
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_muted"],
            ).pack(pady=(6, 4))

            btnRow = ctk.CTkFrame(demoBox, fg_color="transparent")
            btnRow.pack(fill="x", padx=8, pady=(0, 8))
            btnRow.grid_columnconfigure((0, 1), weight=1)

            make_button(
                btnRow,
                "Librarian (LIB001)",
                lambda: self.fill_demo("LIB001", "admin123"),
                variant="secondary",
                height=30,
            ).grid(row=0, column=0, padx=(0, 4), sticky="ew")

            make_button(
                btnRow,
                "Member (MEM001)",
                lambda: self.fill_demo("MEM001", "member123"),
                variant="outline",
                height=30,
            ).grid(row=0, column=1, padx=(4, 0), sticky="ew")

        if allowSelfSignup and onOpenSignup is not None:
            ctk.CTkButton(
                formFrame,
                text="New reader? Create a Member Card",
                fg_color="transparent",
                hover_color=theme.COLORS["bg_subtle"],
                text_color=theme.COLORS["accent"],
                font=theme.get_font("small", "bold"),
                command=self.switch_to_signup,
            ).pack(pady=(2, 6))

        self.bind("<Return>", lambda _event: self.handle_submit())
        self.after(80, self._focus_dialog)

    def _focus_dialog(self):
        if self.winfo_exists():
            self.lift()
            self.idEntry.focus_set()

    def fill_demo(self, memberId, password):
        self.idEntry.delete(0, "end")
        self.idEntry.insert(0, memberId)
        self.passwordEntry.delete(0, "end")
        self.passwordEntry.insert(0, password)
        self.errorLabel.configure(text="")

    def switch_to_signup(self):
        self.destroy()
        if self.onOpenSignup:
            self.onOpenSignup()

    def handle_submit(self):
        ok, userDict, errMsg = authenticate_user(
            self.idEntry.get(),
            self.passwordEntry.get(),
        )
        if not ok:
            self.errorLabel.configure(text=errMsg)
            return

        self.destroy()
        self.onLoginSuccess(userDict)


class SignupDialog(ctk.CTkToplevel):
    def __init__(self, parent, onSignupSuccess):
        super().__init__(parent)
        self.onSignupSuccess = onSignupSuccess
        self.createdUser = None

        self.title("Dewey — Create Member Card")
        self.geometry("480x540")
        self.minsize(460,500)
        self.resizable(False, False)
        self.configure(fg_color=theme.COLORS["bg_window"])
        self.transient(parent)
        self.grab_set()

        self.card = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.card.pack(fill="both", expand=True, padx=20, pady=20)

        self.build_form()
        self.after(80, self._focus_dialog)

    def _focus_dialog(self):
        if self.winfo_exists():
            self.lift()
            if hasattr(self, "nameEntry") and self.nameEntry.winfo_exists():
                self.nameEntry.focus_set()

    def build_form(self):
        ctk.CTkLabel(
            self.card,
            text="New Member Card",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack(pady=(18, 4))

        ctk.CTkLabel(
            self.card,
            text="Your Member ID (e.g. MEM003) is assigned automatically.",
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            wraplength=330,
        ).pack(pady=(0, 14))

        formFrame = ctk.CTkFrame(self.card, fg_color="transparent")
        formFrame.pack(fill="x", padx=24)

        ctk.CTkLabel(
            formFrame,
            text="Full Name",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.nameEntry = ctk.CTkEntry(
            formFrame,
            placeholder_text="e.g. Priya Sharma",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.nameEntry.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(
            formFrame,
            text="Password (min 6 characters)",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.passwordEntry = ctk.CTkEntry(
            formFrame,
            placeholder_text="Choose a password",
            show="*",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.passwordEntry.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(
            formFrame,
            text="Confirm Password",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x")
        self.confirmEntry = ctk.CTkEntry(
            formFrame,
            placeholder_text="Re-enter password",
            show="*",
            height=36,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_window"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.confirmEntry.pack(fill="x", pady=(4, 6))

        self.errorLabel = ctk.CTkLabel(
            formFrame,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["danger"],
            wraplength=330,
        )
        self.errorLabel.pack(fill="x", pady=(2, 8))

        make_button(
            formFrame,
            "Create Member Card",
            self.handle_submit,
            variant="primary",
            height=38,
        ).pack(fill="x")

        self.bind("<Return>", lambda _event: self.handle_submit())

    def handle_submit(self):
        rawPassword = self.passwordEntry.get()
        confirmPassword = self.confirmEntry.get()

        if rawPassword != confirmPassword:
            self.errorLabel.configure(text="Passwords do not match.")
            return

        ok, userDict, errMsg = register_member(
            self.nameEntry.get(),
            rawPassword,
            role="member",
        )
        if not ok:
            self.errorLabel.configure(text=errMsg)
            return

        self.createdUser = userDict
        self.show_id_confirmation(userDict)

    def show_id_confirmation(self, userDict):
        for child in self.card.winfo_children():
            child.destroy()

        ctk.CTkLabel(
            self.card,
            text="Card Ready!",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["success"],
        ).pack(pady=(34, 8))

        ctk.CTkLabel(
            self.card,
            text=f"Welcome, {userDict['name']}.\nSave your Member ID for future sign-ins:",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_main"],
            justify="center",
        ).pack(pady=(0, 16))

        idBadge = ctk.CTkFrame(
            self.card,
            fg_color=theme.COLORS["success_bg"],
            border_color=theme.COLORS["success"],
            border_width=1,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        idBadge.pack(padx=40, pady=(0, 24), fill="x")

        ctk.CTkLabel(
            idBadge,
            text=userDict["memberId"],
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["success"],
        ).pack(pady=14)

        make_button(
            self.card,
            "Continue to Library",
            self.finish_signup,
            variant="primary",
            width=200,
            height=40,
        ).pack()

    def finish_signup(self):
        userDict = self.createdUser
        self.destroy()
        self.onSignupSuccess(userDict)

class ConfirmDialog(ctk.CTkToplevel):
    def __init__(self,
            parent,
            titleText,
            messageText,
            confirmLabel="Confirm",
            confirmVariant="danger",
            onConfirm=None,):
          
        super().__init__(parent)
        self.onConfirm = onConfirm

        self.title(f"Dewey - {titleText}")
        self.geometry("460x240")
        self.minsize(430,220)
        self.configure(fg_color=theme.COLORS["bg_window"])
        self.transient(parent)
        self.grab_set()

        card = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"]
        )
        card.pack(fill="both",expand=True,padx=20,pady=20)

        ctk.CTkLabel(
            card,
            text=titleText,
            font=theme.get_font("heading","bold"),
            text_color=theme.COLORS["text_main"],
            anchor='w',
        ).pack(fill='x',padx=20,pady=(18,6))

        ctk.CTkLabel(
            card,
            text=messageText,
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=380,
        ).pack(fill="x", padx=20, pady=(0, 18))

        btnRow = ctk.CTkFrame(card, fg_color="transparent")
        btnRow.pack(fill="x", padx=20, pady=(0, 16))

        make_button(
            btnRow,
            confirmLabel,
            self._handle_confirm,
            variant=confirmVariant,
            width=130,
            height=36,
        ).pack(side="right", padx=(8, 0))

        make_button(
            btnRow,
            "Cancel",
            self.destroy,
            variant="outline",
            width=100,
            height=36,
        ).pack(side="right")

        self.after(80, self._focus_dialog)

    def _focus_dialog(self):
        if self.winfo_exists():
            self.lift()

    def _handle_confirm(self):
        self.destroy()
        if self.onConfirm:
            self.onConfirm()

def attach_active_tab_text_colors(tabWidget, activeText=None, inactiveText=None):
    """Give the active tab light/white text and inactive tabs dark text."""
    activeColor = activeText or theme.COLORS["primary_text"]
    inactiveColor = inactiveText or theme.COLORS["text_main"]

    isTabview = hasattr(tabWidget, "_segmented_button")
    segBtn = tabWidget._segmented_button if isTabview else tabWidget

    def sync():
        if not tabWidget.winfo_exists():
            return
        buttonsDict = getattr(segBtn, "_buttons_dict", {})
        current = tabWidget.get()
        for name, btn in buttonsDict.items():
            btn.configure(
                text_color=activeColor if name == current else inactiveColor
            )

    if isTabview:
        prevCmd = getattr(tabWidget, "_command", None)

        def wrapped_tab_cmd():
            sync()
            if callable(prevCmd):
                prevCmd()

        tabWidget.configure(command=wrapped_tab_cmd)

        origSet = tabWidget.set

        def wrapped_set(*args, **kwargs):
            result = origSet(*args, **kwargs)
            sync()
            return result

        tabWidget.set = wrapped_set
    else:
        prevCmd = getattr(segBtn, "_command", None)

        def wrapped_seg_cmd(value):
            sync()
            if callable(prevCmd):
                prevCmd(value)

        segBtn.configure(command=wrapped_seg_cmd)

        origSet = segBtn.set

        def wrapped_set(*args, **kwargs):
            result = origSet(*args, **kwargs)
            sync()
            return result

        segBtn.set = wrapped_set

    sync()