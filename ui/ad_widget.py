import random
import customtkinter as ctk
import theme
from ui.components import make_button


FAKE_ADS = [
    {
        "badge": "SPONSORED",
        "name": "Shush-O-Matic 3000",
        "shortLine": "Tactical librarian glare glasses. Silence at 30m.",
        "tagline": "Industrial-grade quiet, delivered at Mach 2.",
        "price": "$499.99  (or 1,000 overdue fines)",
        "pitch": (
            "Tired of loud whisperers in the Quiet Zone? These brass-rimmed spectacles "
            "automatically narrow your eyes by 42% and project a laser-focused 'SHHH!' "
            "across three aisles without lifting a finger."
        ),
        "specs": [
            "Solar-powered automatic eyebrow furrower",
            "Detects crinkling snack wrappers through concrete walls",
            "Includes complimentary vintage gold monocle chain",
        ],
        "review": "\"Silenced an entire study group from two floors away. 5/5\" — Margaret, Head Librarian",
        "ctaText": "Buy Now (Out of Stock Since 1997)",
        "ctaResponse": "Order blocked: Our carrier pigeon delivery fleet is currently on strike.",
    },
    {
        "badge": "SPONSORED",
        "name": "Eau de 1894 Dust Spray",
        "shortLine": "Make any tablet smell like a 19th-century archive.",
        "tagline": "Scent notes of vanilla paper, glue, and radiator.",
        "price": "$89.50 / 50ml mist",
        "pitch": (
            "Reading on a glowing screen and missing that authentic sneeze-inducing old-book "
            "aroma? One spritz wraps your device in the unmistakable atmosphere of a cellar "
            "full of 1894 encyclopedias."
        ),
        "specs": [
            "100% ethically harvested top-shelf attic dust",
            "Pairs effortlessly with elbow-patch tweed jackets",
            "Waterproofs absolutely nothing",
        ],
        "review": "\"Sprayed my laptop and now it only opens PDFs from 1902. 4/5\" — Leo",
        "ctaText": "Order Bottle (Smell-O-Vision Offline)",
        "ctaResponse": "Checkout failed: Your monitor hardware cannot dispense vintage cologne yet.",
    },
    {
        "badge": "SPONSORED",
        "name": "PageTurn™ Pro Turbo",
        "shortLine": "Desk-mounted mini wind tunnel for hands-free reading.",
        "tagline": "Why turn pages manually like a medieval peasant?",
        "price": "$1,249.00",
        "pitch": (
            "Simply blink twice and PageTurn™ blasts a calibrated breeze to flip exactly one page. "
            "Warning: blinking three times skips directly to the epilogue and ruins the mystery."
        ),
        "specs": [
            "0 to Chapter 12 in 1.4 seconds flat",
            "Auto-bookmarks using mild static electricity",
            "Includes Leaf-Blower Mode for 900-page textbooks",
        ],
        "review": "\"Blew my paperback straight into the next room. Thrilling. 5/5\" — Priya",
        "ctaText": "Pre-Order Now (Patent Denied)",
        "ctaResponse": "Cart Error: Our legal team strongly advised against selling indoor wind tunnels.",
    },
    {
        "badge": "SPONSORED",
        "name": "ExcuseBot Pocket Ed.",
        "shortLine": "AI-free overdue excuse generator. Weighs 4.2 kg.",
        "tagline": "Never admit you forgot your due date again.",
        "price": "$19.99 / month forever",
        "pitch": (
            "Generates 100% mathematically improbable overdue-book excuses on demand, complete "
            "with official-looking notes for 'acute plot-twist exhaustion' and 'time-dilation traffic.'"
        ),
        "specs": [
            "400+ excuses involving pets, portals, and sudden rainstorms",
            "Does NOT actually waive Dewey overdue fines",
            "Pocket-sized (requires industrial-grade pockets)",
        ],
        "review": "\"The librarian laughed and still charged me $3.00. 2/5\" — Rohan (MEM002)",
        "ctaText": "Subscribe Forever (Please Don't)",
        "ctaResponse": "Payment declined: Dewey only accepts actual returned books.",
    },
]

def pick_random_ad(excludeIndex=None):
    if len(FAKE_ADS) <= 1 or excludeIndex is None:
        idx = random.randrange(len(FAKE_ADS))
    else:
        choices = [i for i in range(len(FAKE_ADS)) if i != excludeIndex]
        idx = random.choice(choices)
    return FAKE_ADS[idx], idx

class SidebarAdCard(ctk.CTkFrame):
    def __init__(self, parent, onTrackDialog=None):
        super().__init__(
            parent,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.onTrackDialog = onTrackDialog
        self.adIndex = random.randrange(len(FAKE_ADS))

        topRow = ctk.CTkFrame(self, fg_color="transparent")
        topRow.pack(fill="x", padx=10, pady=(8, 2))

        ctk.CTkLabel(
            topRow,
            text=" AD BREAK ",
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["warning_bg"],
            text_color=theme.COLORS["warning"],
            corner_radius=6,
        ).pack(side="left")

        ctk.CTkButton(
            topRow,
            text="Next →",
            width=48,
            height=20,
            fg_color="transparent",
            hover_color=theme.COLORS["bg_subtle"],
            text_color=theme.COLORS["text_muted"],
            font=theme.get_font("small", "bold"),
            command=self.next_ad,
        ).pack(side="right")

        self.titleLabel = ctk.CTkLabel(
            self,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            wraplength=172,
            justify="left",
        )
        self.titleLabel.pack(fill="x", padx=10, pady=(2, 2))

        self.descLabel = ctk.CTkLabel(
            self,
            text="",
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
            wraplength=172,
            justify="left",
        )
        self.descLabel.pack(fill="x", padx=10, pady=(0, 8))

        make_button(
            self,
            "View Ridiculous Ad",
            self.open_ad_modal,
            variant="outline",
            height=28,
        ).pack(fill="x", padx=10, pady=(0, 10))

        self._render_current_ad()

    def _render_current_ad(self):
        ad = FAKE_ADS[self.adIndex]
        self.titleLabel.configure(text=ad["name"])
        self.descLabel.configure(text=ad["shortLine"])

    def next_ad(self):
        self.adIndex = (self.adIndex + 1) % len(FAKE_ADS)
        self._render_current_ad()

    def open_ad_modal(self):
        ad = FAKE_ADS[self.adIndex]
        dialog = FakeAdDialog(self.winfo_toplevel(), ad=ad)
        if self.onTrackDialog:
            self.onTrackDialog(dialog)


class FakeAdDialog(ctk.CTkToplevel):
    def __init__(self, parent, ad, headerNote=None):
        super().__init__(parent)
        self.ad = ad

        self.title(f"Dewey Ad Break — {ad['name']}")
        self.geometry("540x500")
        self.minsize(500, 460)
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

        badgeRow = ctk.CTkFrame(card, fg_color="transparent")
        badgeRow.pack(fill="x", padx=22, pady=(18, 6))

        badgeLabel = (
            f"  {headerNote}  "
            if headerNote
            else f"  {ad['badge']} • 100% FAKE PRODUCT  "
        )
        ctk.CTkLabel(
            badgeRow,
            text=badgeLabel,
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["warning_bg"],
            text_color=theme.COLORS["warning"],
            corner_radius=999,
            height=24,
        ).pack(side="left")

        ctk.CTkLabel(
            card,
            text=ad["name"],
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=22)

        ctk.CTkLabel(
            card,
            text=f"{ad['tagline']}   •   {ad['price']}",
            font=theme.get_font("body", "bold"),
            text_color=theme.COLORS["accent"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(2, 10))

        ctk.CTkLabel(
            card,
            text=ad["pitch"],
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            justify="left",
            wraplength=455,
        ).pack(fill="x", padx=22, pady=(0, 12))

        specsBox = ctk.CTkFrame(
            card,
            fg_color=theme.COLORS["bg_subtle"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        specsBox.pack(fill="x", padx=22, pady=(0, 12))

        specsText = "\n".join(f"•  {line}" for line in ad["specs"])
        ctk.CTkLabel(
            specsBox,
            text=specsText,
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            justify="left",
            wraplength=430,
        ).pack(fill="x", padx=14, pady=10)

        ctk.CTkLabel(
            card,
            text=ad["review"],
            font=theme.get_font("small"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=455,
        ).pack(fill="x", padx=22, pady=(0, 12))

        self.responseLabel = ctk.CTkLabel(
            card,
            text="",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["danger"],
            anchor="w",
            justify="left",
            wraplength=455,
        )
        self.responseLabel.pack(fill="x", padx=22, pady=(0, 10))

        btnRow = ctk.CTkFrame(card, fg_color="transparent")
        btnRow.pack(fill="x", padx=22, pady=(0, 18))

        make_button(
            btnRow,
            ad["ctaText"],
            self._handle_fake_order,
            variant="primary",
            height=38,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        make_button(
            btnRow,
            "Close",
            self.destroy,
            variant="outline",
            width=90,
            height=38,
        ).pack(side="right")

        self.after(80, self._focus_dialog)

    def _focus_dialog(self):
        if self.winfo_exists():
            self.lift()

    def _handle_fake_order(self):
        self.responseLabel.configure(text=self.ad["ctaResponse"])