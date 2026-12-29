import customtkinter as ctk
import theme
from core.database import get_db_connection, get_settings, is_library_initialized


def launch_smoke_test():
    ctk.set_appearance_mode("light")

    root = ctk.CTk()
    root.title("Dewey — Milestone 1 Check")
    root.geometry("560x340")
    root.configure(fg_color=theme.COLORS["bg_window"])

    card = ctk.CTkFrame(
        root,
        fg_color=theme.COLORS["bg_surface"],
        border_color=theme.COLORS["border"],
        border_width=theme.LAYOUT["border_width"],
        corner_radius=theme.LAYOUT["corner_radius"],
    )
    card.pack(fill="both", expand=True, padx=28, pady=28)

    ctk.CTkLabel(
        card,
        text="Dewey Desktop Core",
        font=theme.get_font("title", "bold"),
        text_color=theme.COLORS["text_main"],
    ).pack(pady=(24, 6))

    if is_library_initialized():
        settings = get_settings()
        conn = get_db_connection()
        try:
            bookCount = conn.execute("SELECT COUNT(*) AS count FROM books").fetchone()["count"]
            memberCount = conn.execute("SELECT COUNT(*) AS count FROM members").fetchone()["count"]
        finally:
            conn.close()

        statusText = (
            f"Connected to: {settings['libraryName']}\n"
            f"Books Loaded: {bookCount}   |   Accounts Loaded: {memberCount}\n"
            f"Loan Window: {settings['loanDays']} days   |   "
            f"Fine Rate: {settings['currencySymbol']}{settings['finePerDay']:.2f}/day"
        )
        badgeColor = theme.COLORS["success"]
    else:
        statusText = "No library initialized yet.\nRun 'python -m core.seed' to test demo data."
        badgeColor = theme.COLORS["warning"]

    ctk.CTkLabel(
        card,
        text=statusText,
        font=theme.get_font("body"),
        text_color=badgeColor,
        justify="center",
    ).pack(pady=18)

    ctk.CTkButton(
        card,
        text="Close Check",
        command=root.destroy,
        fg_color=theme.COLORS["primary"],
        hover_color=theme.COLORS["primary_hover"],
        text_color=theme.COLORS["primary_text"],
        font=theme.get_font("body", "bold"),
        corner_radius=theme.LAYOUT["corner_radius"],
        width=160,
        height=38,
    ).pack(pady=(8, 20))

    root.mainloop()


if __name__ == "__main__":
    launch_smoke_test()