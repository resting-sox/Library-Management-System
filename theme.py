import os
import sys
import customtkinter as ctk


def get_app_dir():
    """Writable folder next to Dewey.exe (for library.db and covers_cache)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_resource_dir():
    """Read-only bundled assets folder (_internal when frozen, project root in dev)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


COLORS = {
    "bg_window": "#E6D2B5",       # Warm vintage light brown page tone
    "bg_surface": "#F7EFE0",      # Aged cream parchment cards & forms
    "bg_sidebar": "#D8C2A2",      # Muted kraft sidebar
    "bg_subtle": "#EFE2CC",       # Alternate rows / subtle insets
    "primary": "#1E3A2A",         # Deep library dark green buttons
    "primary_hover": "#14291D",
    "primary_text": "#FAF4E8",
    "secondary": "#D8C7AE",       # Warm tan secondary buttons
    "secondary_hover": "#C8B394",
    "secondary_text": "#2A1F16",
    "accent": "#2D5A3F",          # Forest green highlights / IDs
    "text_main": "#2A1F16",       # Dark espresso ink
    "text_muted": "#645342",      # Soft sepia ink
    "border": "#B8A283",          # Warm parchment border
    "success": "#245C3E",
    "success_bg": "#E1EFE5",
    "warning": "#9B5518",
    "warning_bg": "#F9E9D4",
    "danger": "#8E2424",
    "danger_bg": "#F7E0DE",
    # Vintage bookshelf border & Setup Wizard landing accents
    "border_frame": "#183022",    # Dark green outer boundary & trim
    "border_trim": "#0F2117",     # Inner dark green edge line
    "landing_text": "#261B12",    # Text drawn directly over light brown wallpaper
    "landing_subtext": "#4B3A2A",
    "landing_shadow": "#F8EFE0",  # Soft light halo for crisp readability over florals
    "paper_btn_fill": "#E8D5B5",
    "paper_btn_hover": "#F2E3C6",
    "paper_btn_border": "#8B6E4B",
    "paper_btn_text": "#2A1C11",
    "title_paper_fill": "#FAF7F0",
    "title_paper_border": "#D8CFC0",
    "title_paper_text": "#261B12",
    "title_paper_subtext": "#544332",
}


def _has_font_file(keyword):
    fontsDir = os.path.join(get_resource_dir(), "assets", "fonts")
    if not os.path.isdir(fontsDir):
        return False
    for _root, _dirs, files in os.walk(fontsDir):
        for name in files:
            low = name.lower()
            if keyword in low and low.endswith((".ttf", ".otf")):
                return True
    return False


FONTS = {
    "title_family": "Constantia",                                                  # Main page titles
    "heading_family": "Courier Prime" if _has_font_file("courier") else "Courier New",  # Bold semi-headers
    "body_family": "Comfortaa",                                                    # All content & body text
    "title_size": 24,
    "heading_size": 18,
    "subheading_size": 15,
    "body_size": 13,
    "small_size": 11,
}

LAYOUT = {
    "window_width": 1160,
    "window_height": 720,
    "min_width": 940,
    "min_height": 620,
    "sidebar_width": 220,
    "corner_radius": 10,
    "border_width": 1,
    "padding": 16,
}

# Thick bookshelf border dimensions for the Setup Wizard (in pixels)
SETUP_FRAME = {
    "side_border": 160,
    "top_border": 96,
    "bottom_border": 96,
    "trim_width": 8,
    "letter_height": 134,             # D-E-W-E-Y letter cutouts
    "sub_letter_height": 34,          # LIBRARY MANAGEMENT SYSTEM cutouts
    "sub_letter_gap": 4,              # Space between letters in a word
    "sub_word_gap": 18,               # Space between words
    "paper_btn_width": 295,
    "paper_btn_height": 96,
}

CATALOG_SHELF = {
    "min_books_per_row": 5,     # Never drops below 5 even at min_width (940px)
    "book_width": 118,          # Fits 6 books per row comfortably on default 1160px window
    "max_book_width": 144,      # Caps cover size on wide/maximized monitors
    "book_gap": 16,             # Horizontal breathing room between covers
    "shelf_pad_x": 22,          # Padding inside left/right wood side pillars
    "stile_width": 20,          # Width of left/right wooden bookcase pillars
    "ledge_top_h": 14,          # Visible shelf surface depth where books rest
    "ledge_front_h": 30,        # Front wooden lip height (holds status nameplate)
    "shelf_top_pad": 30,        # Clearance above resting book tops for hover lift
    "hover_scale": 1.18,        # Pop-forward zoom multiplier on hover
    "hover_lift_px": 12,        # Upward lift when hovered
    "tooltip_delay_ms": 2000,   # 2-second hover delay before description card appears
}

ASSETS = {
    "logo": "assets/logo.png",
    "background_light_brown": "assets/bg_light_brown.jpg",
    "default_cover": "assets/default_cover.png",
    "btn_paper": "assets/btn_paper.png",
    "bookshelf_full": "assets/bookshelf.png",
    "shelf_left": "assets/shelf_left.png",
    "shelf_right": "assets/shelf_right.png",
    "shelf_top": "assets/shelf_top.png",
    "shelf_bottom": "assets/shelf_bottom.png",
    "catalog_shelf_back": "assets/catalog_shelf_back.png",
    "catalog_shelf_plank": "assets/catalog_shelf_plank.png",
    "catalog_shelf_side": "assets/catalog_shelf_side.png",
    "catalog_cover_blank": "assets/catalog_cover_blank.png",
}


def load_custom_fonts():
    fontsDir = os.path.join(get_resource_dir(), "assets", "fonts")
    if not os.path.isdir(fontsDir):
        return

    staticFonts = []
    variableFonts = []
    for rootDir, _dirs, files in os.walk(fontsDir):
        for fileName in sorted(files):
            low = fileName.lower()
            if not low.endswith((".ttf", ".otf")):
                continue
            fullPath = os.path.join(rootDir, fileName)
            if "variablefont" in low:
                variableFonts.append(fullPath)
            else:
                staticFonts.append(fullPath)

    # Prefer static font files so Tkinter handles bold/regular cleanly; fall back to variable fonts
    toLoad = staticFonts if staticFonts else variableFonts
    for fontPath in toLoad:
        try:
            ctk.FontManager.load_font(fontPath)
        except Exception:
            pass


def get_font(role="body", weight="normal"):
    if role == "title":
        familyKey = "title_family"
    elif role in ("heading", "subheading"):
        familyKey = "heading_family"
    else:
        familyKey = "body_family"

    sizeKey = f"{role}_size"
    return ctk.CTkFont(
        family=FONTS[familyKey],
        size=FONTS.get(sizeKey, FONTS["body_size"]),
        weight=weight,
    )


def get_asset_path(assetKey):
    relativePath = ASSETS.get(assetKey)
    if not relativePath:
        return None

    stem, _ext = os.path.splitext(relativePath)
    for baseDir in (get_resource_dir(), get_app_dir()):
        exact = os.path.join(baseDir, relativePath)
        if os.path.exists(exact):
            return exact
        for altExt in (".png", ".jpg", ".jpeg", ".webp"):
            candidate = os.path.join(baseDir, stem + altExt)
            if os.path.exists(candidate):
                return candidate
    return None


def get_active_wallpaper_path():
    return get_asset_path("background_light_brown")


def get_letter_image_path(letterSlot):
    lettersDir = os.path.join(get_resource_dir(), "assets", "letters")
    baseNames = [letterSlot, letterSlot.lower()]
    if letterSlot in ("E1", "E2"):
        baseNames.extend(["E", "e"])
    elif len(letterSlot) == 1:
        baseNames.extend([f"{letterSlot}1", f"{letterSlot.lower()}1"])
    for base in baseNames:
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            fullPath = os.path.join(lettersDir, base + ext)
            if os.path.exists(fullPath):
                return fullPath
    return None