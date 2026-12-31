import customtkinter as ctk
import theme
from ui.components import make_button


def _center_over_parent(dialog, parent, width, height):
    dialog.update_idletasks()
    try:
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = px + (pw - width) // 2
        y = py + (ph - height) // 2
    except Exception:
        sw = dialog.winfo_screenwidth()
        sh = dialog.winfo_screenheight()
        x = (sw - width) // 2
        y = (sh - height) // 2

    sw = dialog.winfo_screenwidth()
    sh = dialog.winfo_screenheight()
    x = max(20, min(sw - width - 20, x))
    y = max(20, min(sh - height - 20, y))
    dialog.geometry(f"{width}x{height}+{x}+{y}")


class AlertPopupDialog(ctk.CTkToplevel):
    """Prominent popup alert. Auto-dismisses when persistent=False; requires click when persistent=True."""

    LEVEL_STYLES = {
        "success": ("SUCCESS", "success", "success_bg"),
        "info": ("NOTICE", "primary", "bg_subtle"),
        "warning": ("ATTENTION", "warning", "warning_bg"),
        "danger": ("ACTION REQUIRED", "danger", "danger_bg"),
        "hold": ("RESERVATION HOLD ALERT", "warning", "warning_bg"),
        "fine": ("OVERDUE FINE ALERT", "danger", "danger_bg"),
    }

    def __init__(
        self,
        parent,
        title,
        message,
        level="info",
        details=None,
        persistent=False,
        autoCloseMs=3800,
        buttonText=None,
        onClose=None,
    ):
        super().__init__(parent)
        self.withdraw()
        self._closed = False
        self._timerJob = None
        self._onClose = onClose
        self._persistent = persistent
        self._totalMs = max(1200, int(autoCloseMs))
        self._remainingMs = self._totalMs

        badgeDefault, fgKey, bgKey = self.LEVEL_STYLES.get(level, self.LEVEL_STYLES["info"])
        accentFg = theme.COLORS[fgKey]
        accentBg = theme.COLORS[bgKey]

        self.title(f"Dewey — {title}")
        self.resizable(False, False)
        self.configure(fg_color=theme.COLORS["bg_window"])
        self.transient(parent)

        width = 480 if (persistent or details) else 440
        height = 330 if details else (255 if persistent else 240)

        card = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=accentFg,
            border_width=2,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(fill="both", expand=True, padx=14, pady=14)

        # Top colored banner strip
        banner = ctk.CTkFrame(
            card,
            fg_color=accentBg,
            corner_radius=theme.LAYOUT["corner_radius"] - 2,
            height=38,
        )
        banner.pack(fill="x", padx=12, pady=(12, 8))
        banner.pack_propagate(False)

        ctk.CTkLabel(
            banner,
            text=f"  {badgeDefault}  ",
            font=theme.get_font("small", "bold"),
            text_color=accentFg,
            anchor="w",
        ).pack(side="left", padx=10, pady=6)

        if persistent:
            ctk.CTkLabel(
                banner,
                text="Must Close Manually",
                font=theme.get_font("small", "bold"),
                text_color=accentFg,
                anchor="e",
            ).pack(side="right", padx=12, pady=6)

        # Title & main message
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(2, 8))

        ctk.CTkLabel(
            body,
            text=title,
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            justify="left",
            wraplength=width - 76,
        ).pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(
            body,
            text=message,
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            justify="left",
            wraplength=width - 76,
        ).pack(fill="x")

        if details:
            detailBox = ctk.CTkFrame(
                body,
                fg_color=theme.COLORS["bg_subtle"],
                border_color=theme.COLORS["border"],
                border_width=1,
                corner_radius=theme.LAYOUT["corner_radius"],
            )
            detailBox.pack(fill="x", pady=(12, 0))
            ctk.CTkLabel(
                detailBox,
                text=details,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
                justify="left",
                wraplength=width - 102,
            ).pack(fill="x", padx=12, pady=10)

        # Footer: countdown bar (auto-dismiss) or close button
        footer = ctk.CTkFrame(card, fg_color="transparent")
        footer.pack(fill="x", side="bottom", padx=20, pady=(4, 16))

        if not persistent:
            self.progressBar = ctk.CTkProgressBar(
                footer,
                height=6,
                corner_radius=3,
                fg_color=theme.COLORS["bg_subtle"],
                progress_color=accentFg,
            )
            self.progressBar.set(1.0)
            self.progressBar.pack(fill="x", pady=(0, 10))

            row = ctk.CTkFrame(footer, fg_color="transparent")
            row.pack(fill="x")

            self.countdownLabel = ctk.CTkLabel(
                row,
                text=f"Closing in {max(1, round(self._totalMs / 1000))}s...",
                font=theme.get_font("small"),
                text_color=theme.COLORS["text_muted"],
                anchor="w",
            )
            self.countdownLabel.pack(side="left")

            make_button(
                row,
                buttonText or "Close",
                self._close,
                variant="outline",
                width=96,
                height=34,
            ).pack(side="right")
        else:
            make_button(
                footer,
                buttonText or "Got It — Close",
                self._close,
                variant="primary" if level != "danger" else "danger",
                height=38,
            ).pack(fill="x")

        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _e: self._close())
        self.bind("<Return>", lambda _e: self._close())

        _center_over_parent(self, parent, width, height)
        self.deiconify()
        self.lift()
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass

        if persistent:
            try:
                self.grab_set()
                self.focus_force()
            except Exception:
                pass
        else:
            self._schedule_tick()

    def _schedule_tick(self):
        if self._closed or not self.winfo_exists():
            return
        self._timerJob = self.after(100, self._tick)

    def _tick(self):
        self._timerJob = None
        if self._closed or not self.winfo_exists():
            return

        self._remainingMs = max(0, self._remainingMs - 100)
        ratio = self._remainingMs / self._totalMs
        self.progressBar.set(ratio)
        secsLeft = max(1, (self._remainingMs + 999) // 1000)
        self.countdownLabel.configure(text=f"Closing in {secsLeft}s...")

        if self._remainingMs <= 0:
            self._close()
        else:
            self._schedule_tick()

    def _close(self):
        if self._closed:
            return
        self._closed = True
        if self._timerJob is not None:
            try:
                self.after_cancel(self._timerJob)
            except Exception:
                pass
            self._timerJob = None
        try:
            self.grab_release()
        except Exception:
            pass
        if self.winfo_exists():
            self.destroy()
        if callable(self._onClose):
            self._onClose()


class IdleLogoutCountdownDialog(ctk.CTkToplevel):
    """Live ticking countdown popup before kiosk auto-logout."""

    def __init__(self, parent, userName, memberId, remainingSec, totalWarnSec, onStaySignedIn, onLogoutNow):
        super().__init__(parent)
        self.withdraw()
        self._closed = False
        self.onStaySignedIn = onStaySignedIn
        self.onLogoutNow = onLogoutNow
        self.totalWarnSec = max(1, int(totalWarnSec))

        self.title("Dewey — Auto-Logout Countdown")
        self.resizable(False, False)
        self.configure(fg_color=theme.COLORS["bg_window"])
        self.transient(parent)

        width, height = 450, 300

        card = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["warning"],
            border_width=2,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(fill="both", expand=True, padx=14, pady=14)

        badgeBar = ctk.CTkFrame(
            card,
            fg_color=theme.COLORS["warning_bg"],
            corner_radius=theme.LAYOUT["corner_radius"] - 2,
            height=36,
        )
        badgeBar.pack(fill="x", padx=12, pady=(12, 10))
        badgeBar.pack_propagate(False)

        ctk.CTkLabel(
            badgeBar,
            text="  AUTO-LOGOUT WARNING  ",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["warning"],
        ).pack(side="left", padx=10, pady=6)

        ctk.CTkLabel(
            card,
            text="Are you still using Dewey?",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack(padx=20, pady=(2, 4))

        ctk.CTkLabel(
            card,
            text=f"Signing out {userName} ({memberId}) due to inactivity in:",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            wraplength=width - 70,
            justify="center",
        ).pack(padx=20, pady=(0, 6))

        self.timerLabel = ctk.CTkLabel(
            card,
            text=f"{remainingSec}s",
            font=ctk.CTkFont(family=theme.FONTS["heading_family"], size=36, weight="bold"),
            text_color=theme.COLORS["warning"],
        )
        self.timerLabel.pack(pady=(2, 8))

        self.progressBar = ctk.CTkProgressBar(
            card,
            height=8,
            corner_radius=4,
            fg_color=theme.COLORS["bg_subtle"],
            progress_color=theme.COLORS["warning"],
        )
        self.progressBar.pack(fill="x", padx=28, pady=(0, 16))

        btnRow = ctk.CTkFrame(card, fg_color="transparent")
        btnRow.pack(fill="x", side="bottom", padx=20, pady=(0, 16))

        make_button(
            btnRow,
            "Log Out Now",
            self._handle_logout,
            variant="outline",
            width=135,
            height=38,
        ).pack(side="left")

        make_button(
            btnRow,
            "Stay Signed In",
            self._handle_stay,
            variant="primary",
            height=38,
        ).pack(side="right", fill="x", expand=True, padx=(10, 0))

        self.protocol("WM_DELETE_WINDOW", self._handle_stay)
        self.bind("<Return>", lambda _e: self._handle_stay())
        self.bind("<space>", lambda _e: self._handle_stay())
        self.bind("<Escape>", lambda _e: self._handle_stay())

        self.update_countdown(remainingSec, self.totalWarnSec)
        _center_over_parent(self, parent, width, height)
        self.deiconify()
        self.lift()
        try:
            self.attributes("-topmost", True)
            self.grab_set()
            self.focus_force()
        except Exception:
            pass

    def update_countdown(self, remainingSec, totalWarnSec=None):
        if self._closed or not self.winfo_exists():
            return
        if totalWarnSec:
            self.totalWarnSec = max(1, int(totalWarnSec))
        secs = max(0, int(remainingSec))
        isUrgent = secs <= 5
        color = theme.COLORS["danger"] if isUrgent else theme.COLORS["warning"]

        self.timerLabel.configure(text=f"{secs}s", text_color=color)
        self.progressBar.configure(progress_color=color)
        self.progressBar.set(max(0.0, min(1.0, secs / self.totalWarnSec)))

    def _handle_stay(self):
        self.close_safely()
        if callable(self.onStaySignedIn):
            self.onStaySignedIn()

    def _handle_logout(self):
        self.close_safely()
        if callable(self.onLogoutNow):
            self.onLogoutNow()

    def close_safely(self):
        if self._closed:
            return
        self._closed = True
        try:
            self.grab_release()
        except Exception:
            pass
        if self.winfo_exists():
            self.destroy()