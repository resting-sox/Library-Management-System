import os
import sys
import customtkinter as ctk


def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


COLORS = {
    "bg_window": "#F4F4F2",       # Main window background
    "bg_surface": "#FFFFFF",      # Cards, panels, modals
    "bg_sidebar": "#EAEAE6",      # Left navigation panel
    "bg_subtle": "#EFEFEB",       # Alternate table rows / subtle boxes
    "primary": "#2F3E46",         # Primary action buttons
    "primary_hover": "#222E34",
    "primary_text": "#FFFFFF",
    "secondary": "#DCE3E0",       # Secondary buttons
    "secondary_hover": "#CBD5D1",
    "secondary_text": "#1F2421",
    "accent": "#52796F",          # Badges / highlights
    "text_main": "#1F2421",
    "text_muted": "#666C68",
    "border": "#D6D6D0",
    "success": "#2D6A4F",
    "success_bg": "#E6F3EC",
    "warning": "#B5651D",
    "warning_bg": "#FBF0E4",
    "danger": "#9B2226",
    "danger_bg": "#FBEAEA",
}

FONTS = {
    "heading_family": "Georgia",
    "body_family": "Segoe UI",
    "title_size": 24,
    "heading_size": 18,
    "subheading_size": 15,
    "body_size": 13,
    "small_size": 11,
}

LAYOUT = {
    "window_width": 1160,
    "window_height": 720,
    "min_width": 920,
    "min_height": 600,
    "sidebar_width": 220,
    "corner_radius": 10,
    "border_width": 1,
    "padding": 16,
}

ASSETS = {
    "logo": "assets/logo.png",
    "background": "assets/background.png",
    "default_cover": "assets/default_cover.png",
}


def get_font(role="body", weight="normal"):
    familyKey = "heading_family" if role in ("title", "heading") else "body_family"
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
    fullPath = os.path.join(get_app_dir(), relativePath)
    return fullPath if os.path.exists(fullPath) else None