import customtkinter as ctk
import theme 
from core.database import is_library_initialized
from ui.app_window import AppWindow
from ui.setup_wizard import SetupWizard

def launch_dewey():
    ctk.set_appearance_mode("light")
    root = ctk.CTk()
    root.title("Dewey")
    root.geometry(f"{theme.LAYOUT['window_width']}x{theme.LAYOUT['window_height']}")
    root.minsize(theme.LAYOUT["min_width"], theme.LAYOUT["min_height"])
    root.configure(fg_color=theme.COLORS["bg_window"])

    activeScreen = {"widget": None}

    def mount_screen(widget):
        if activeScreen["widget"] is not None:
            activeScreen["widget"].destroy()
        activeScreen["widget"] = widget
        widget.pack(fill="both", expand=True)

    def open_main_app(initialUser=None,welcomeMessage = None):
        appShell = AppWindow(
            root,
            initialUser=initialUser,
            welcomeMessage=welcomeMessage,
        )
        mount_screen(appShell)

    if is_library_initialized():
        open_main_app()
    else:
        wizard = SetupWizard(root, onComplete=open_main_app)
        mount_screen(wizard)

    root.mainloop()

if __name__ == "__main__":
    launch_dewey()