import hashlib
import io
import os
import threading
import urllib.request
import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageTk
import theme


# Rich muted vintage hardcover palette used for books without a cover image
COVER_PALETTES = [
    ("#264434", "#F2E2BD", "#D6B26B"),  # Library forest green
    ("#5B2323", "#F6EAD2", "#D9B36C"),  # Oxblood burgundy
    ("#1F3247", "#F2E9D5", "#CFB072"),  # Deep slate navy
    ("#6A4B2A", "#F7ECD4", "#DFBE78"),  # Saddle brown
    ("#43354A", "#F3E8D8", "#D4B475"),  # Vintage plum
    ("#334B4E", "#F4EAD3", "#CEB176"),  # Aged teal
    ("#7A4E24", "#FAF0D9", "#E6C782"),  # Warm ochre leather
]

_COVER_PIL_CACHE = {}
_FONT_CACHE = {}


def _get_cache_dir():
    return os.path.join(theme.get_app_dir(), "assets", "covers_cache")


def _load_pil_safe(path):
    if not path:
        return None
    if not os.path.isabs(path):
        candidates = [
            os.path.join(theme.get_resource_dir(), path),
            os.path.join(theme.get_app_dir(), path),
        ]
        path = next((p for p in candidates if os.path.exists(p)), candidates[0])
    if not os.path.exists(path):
        return None
    try:
        return Image.open(path).convert("RGBA")
    except Exception:
        return None


def _trim_transparent(img):
    """Crop empty transparent margins around a PNG asset."""
    if img is None:
        return None
    alpha = img.getchannel("A")
    mask = alpha.point(lambda a: 255 if a >= 16 else 0)
    bbox = mask.getbbox()
    return img.crop(bbox) if bbox else img


def _is_valid_cover_image(img):
    """Reject 1x1 Open Library placeholders, transparent blanks, or flat solid squares."""
    if img is None:
        return False
    w, h = img.size
    if w < 30 or h < 30:
        return False

    small = img.resize((24, 36), Image.Resampling.BILINEAR)
    alphaData = list(small.getchannel("A").getdata())
    if sum(alphaData) / max(1, len(alphaData)) < 200:
        return False

    extrema = small.convert("RGB").getextrema()
    if max(hi - lo for lo, hi in extrema) < 15:
        return False

    return True


def _load_cover_font(pixelSize, bold=True):
    key = (pixelSize, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    candidates = []
    fontsDir = os.path.join(theme.get_resource_dir(), "assets", "fonts")
    if os.path.isdir(fontsDir):
        for rootDir, _dirs, files in os.walk(fontsDir):
            for name in sorted(files):
                low = name.lower()
                if low.endswith((".ttf", ".otf")) and "variablefont" not in low:
                    if bold and "bold" in low:
                        candidates.insert(0, os.path.join(rootDir, name))
                    elif not bold and "regular" in low:
                        candidates.insert(0, os.path.join(rootDir, name))

    if bold:
        candidates.extend([
            r"C:\Windows\Fonts\constanb.ttf",
            r"C:\Windows\Fonts\georgiab.ttf",
            r"C:\Windows\Fonts\timesbd.ttf",
            r"C:\Windows\Fonts\courbd.ttf",
        ])
    else:
        candidates.extend([
            r"C:\Windows\Fonts\constan.ttf",
            r"C:\Windows\Fonts\georgia.ttf",
            r"C:\Windows\Fonts\times.ttf",
            r"C:\Windows\Fonts\cour.ttf",
        ])

    fontObj = None
    for path in candidates:
        if os.path.exists(path):
            try:
                fontObj = ImageFont.truetype(path, pixelSize)
                break
            except Exception:
                continue

    if fontObj is None:
        try:
            fontObj = ImageFont.load_default(size=pixelSize)
        except TypeError:
            fontObj = ImageFont.load_default()

    _FONT_CACHE[key] = fontObj
    return fontObj


def _wrap_text_to_width(draw, text, font, maxWidth, maxLines=4):
    words = (text or "").split()
    if not words:
        return []
    lines = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if (bbox[2] - bbox[0]) <= maxWidth:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) >= maxLines - 1:
                break
    lines.append(current)

    # Ellipsize last line if text was truncated or still too wide
    consumed = sum(len(line.split()) for line in lines)
    if consumed < len(words) or (draw.textbbox((0, 0), lines[-1], font=font)[2] > maxWidth):
        last = lines[-1]
        while last and draw.textbbox((0, 0), last + "...", font=font)[2] > maxWidth:
            last = last[:-1].rstrip()
        lines[-1] = (last + "...") if last else "..."
    return lines


def _generate_procedural_wood_plank(width, topH, frontH):
    """Fallback dark walnut shelf deck + front lip with bevel lighting."""
    totalH = topH + frontH
    img = Image.new("RGBA", (max(1, width), max(1, totalH)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Top deck (sloping slightly lighter toward the front lip)
    for y in range(topH):
        t = y / max(1, topH - 1)
        r = int(68 + 30 * t)
        g = int(46 + 22 * t)
        b = int(31 + 14 * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

    # Crisp warm bevel edge where deck meets front lip
    draw.line([(0, topH - 1), (width, topH - 1)], fill=(138, 102, 70, 255))
    draw.line([(0, topH), (width, topH)], fill=(116, 82, 54, 255))

    # Front wooden fascia with subtle horizontal wood grain bands
    for y in range(frontH):
        t = y / max(1, frontH - 1)
        grain = ((y * 7) % 11) - 5
        r = max(25, min(140, int(74 - 22 * t + grain * 0.9)))
        g = max(16, min(105, int(49 - 15 * t + grain * 0.6)))
        b = max(10, min(80, int(33 - 10 * t + grain * 0.4)))
        draw.line([(0, topH + y), (width, topH + y)], fill=(r, g, b, 255))

    # Dark underside lip shadow line
    draw.line([(0, totalH - 1), (width, totalH - 1)], fill=(22, 14, 10, 255))
    return img


def _generate_procedural_wood_back(width, height):
    """Fallback recessed dark espresso/walnut vertical tongue-and-groove paneling."""
    tileW, tileH = 192, 192
    tile = Image.new("RGBA", (tileW, tileH), (42, 29, 20, 255))
    draw = ImageDraw.Draw(tile)

    plankW = 48
    for x in range(tileW):
        local = x % plankW
        plankIdx = x // plankW
        baseShift = ((plankIdx * 13) % 7) - 3
        wave = ((x * 3) % 9) - 4
        r = max(20, 44 + baseShift + wave // 2)
        g = max(14, 31 + baseShift + wave // 3)
        b = max(10, 22 + baseShift + wave // 4)
        if local == 0:
            r, g, b = 26, 18, 13
        elif local == 1:
            r += 7
            g += 5
            b += 3
        draw.line([(x, 0), (x, tileH)], fill=(r, g, b, 255))

    out = Image.new("RGBA", (max(1, width), max(1, height)), (42, 29, 20, 255))
    for y in range(0, height, tileH):
        for x in range(0, width, tileW):
            out.paste(tile, (x, y))
    return out


class BookshelfCatalog(ctk.CTkFrame):
    """Front-facing bookshelf widget exclusively for the Book Catalog view."""

    def __init__(self, parent, onOpenBook=None, books=None):
        super().__init__(
            parent,
            fg_color="#1D140E",
            border_color=theme.COLORS["border_frame"],
            border_width=2,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.onOpenBook = onOpenBook
        self.books = list(books or [])
        self.cfg = getattr(theme, "CATALOG_SHELF", {
            "min_books_per_row": 5,
            "book_width": 118,
            "max_book_width": 144,
            "book_gap": 16,
            "shelf_pad_x": 22,
            "stile_width": 20,
            "ledge_top_h": 14,
            "ledge_front_h": 30,
            "shelf_top_pad": 30,
            "hover_scale": 1.18,
            "hover_lift_px": 12,
            "tooltip_delay_ms": 2000,
        })

        # State & cleanup trackers
        self._destroyed = False
        self._pointerOverCanvas = False
        self.lastCanvasWidth = 0
        self.lastCanvasHeight = 0
        self.resizeJob = None
        self.bookSlots = []
        self.imageRefs = []
        self.hoverPhotoRef = None
        self.hoveredSlotIndex = None
        self.hoverProgress = 0.0
        self.hoverTarget = 0.0
        self.zoomJob = None
        self.tooltipJob = None
        self.tooltipWin = None
        self.tooltipBookId = None
        self.lastCursorRoot = (0, 0)
        self.downloadingUrls = set()
        self.failedUrls = set()
        self.coverImgCache = {}  # bookId -> raw PIL cover image (or None)

        # Preload optional wood & blank cover textures once
        self.rawShelfBack = _load_pil_safe(theme.get_asset_path("catalog_shelf_back"))
        self.rawShelfPlank = _trim_transparent(_load_pil_safe(theme.get_asset_path("catalog_shelf_plank")))
        self.rawShelfSide = _trim_transparent(_load_pil_safe(theme.get_asset_path("catalog_shelf_side")))
        self.rawBlankCover = _trim_transparent(_load_pil_safe(theme.get_asset_path("catalog_cover_blank")))

        # Canvas + sleek matching scrollbar
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            self,
            bg="#261A12",
            highlightthickness=0,
            bd=0,
            yscrollincrement=22,
        )
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)

        self.scrollbar = ctk.CTkScrollbar(
            self,
            orientation="vertical",
            command=self.canvas.yview,
            fg_color="#1D140E",
            button_color="#5B4430",
            button_hover_color="#785B41",
        )
        self.scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 2), pady=2)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        # Bindings (wheel gated by pointer flag so dialogs & other pages stay unaffected)
        self.canvas.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Enter>", self._on_enter)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind_all("<MouseWheel>", self._on_mouse_wheel, add="+")
        self.bind("<Destroy>", self._on_destroy)

        if self.books:
            self.set_books(self.books)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def set_books(self, books):
        self.books = list(books or [])
        self._reset_interaction_state()
        self.canvas.yview_moveto(0.0)
        self._schedule_render(delayMs=10)

    def _on_destroy(self, event):
        if event.widget is not self:
            return
        self._destroyed = True
        self._cancel_jobs()
        self._hide_tooltip()

    def _cancel_jobs(self):
        for attr in ("resizeJob", "zoomJob", "tooltipJob"):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)

    def _reset_interaction_state(self):
        self._cancel_jobs()
        self._hide_tooltip()
        self.hoveredSlotIndex = None
        self.hoverProgress = 0.0
        self.hoverTarget = 0.0
        self.hoverPhotoRef = None
        if not self._destroyed and self.canvas.winfo_exists():
            self.canvas.configure(cursor="")

    # ------------------------------------------------------------------
    # Cover Resolution & Background Open Library Caching
    # ------------------------------------------------------------------
    def _resolve_cover_pil(self, book):
        bookId = str(book.get("bookId", ""))
        coverSrc = (book.get("coverPath") or book.get("coverUrl") or "").strip()

        cacheKey = f"{bookId}|{coverSrc}"
        if cacheKey in _COVER_PIL_CACHE:
            return _COVER_PIL_CACHE[cacheKey]

        if not coverSrc:
            _COVER_PIL_CACHE[cacheKey] = None
            return None

        if coverSrc.lower().startswith(("http://", "https://")):
            cacheFile = os.path.join(
                _get_cache_dir(),
                hashlib.sha1(coverSrc.encode("utf-8")).hexdigest() + ".png",
            )
            if os.path.exists(cacheFile):
                img = _load_pil_safe(cacheFile)
                if _is_valid_cover_image(img):
                    _COVER_PIL_CACHE[cacheKey] = img
                    return img
                # Remove stale 1x1 or blank placeholder cached earlier
                try:
                    os.remove(cacheFile)
                except OSError:
                    pass
                _COVER_PIL_CACHE[cacheKey] = None
                return None

            if coverSrc not in self.downloadingUrls and coverSrc not in self.failedUrls:
                self.downloadingUrls.add(coverSrc)
                threading.Thread(
                    target=self._download_cover_worker,
                    args=(coverSrc, cacheKey, cacheFile),
                    daemon=True,
                ).start()
            return None

        # Local image path
        img = _load_pil_safe(coverSrc)
        if not _is_valid_cover_image(img):
            img = None
        _COVER_PIL_CACHE[cacheKey] = img
        return img

    def _download_cover_worker(self, url, cacheKey, cacheFile):
        pilImg = None
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "DeweyLibraryManager/1.0"},
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                rawBytes = resp.read()
            candidate = Image.open(io.BytesIO(rawBytes)).convert("RGBA")
            if _is_valid_cover_image(candidate):
                candidate.thumbnail((420, 630), Image.Resampling.LANCZOS)
                pilImg = candidate
                try:
                    os.makedirs(_get_cache_dir(), exist_ok=True)
                    pilImg.save(cacheFile, format="PNG")
                except OSError:
                    pass
            else:
                self.failedUrls.add(url)
                _COVER_PIL_CACHE[cacheKey] = None
        except Exception:
            self.failedUrls.add(url)
        finally:
            self.downloadingUrls.discard(url)

        if pilImg is not None:
            _COVER_PIL_CACHE[cacheKey] = pilImg
            if not self._destroyed:
                self.after(0, self._on_cover_downloaded, url)

    def _on_cover_downloaded(self, url):
        if self._destroyed or not self.winfo_exists():
            return
        # Re-render cleanly so the freshly fetched cover replaces its placeholder
        if any((b.get("coverPath") or b.get("coverUrl") or "").strip() == url for b in self.books):
            self._render_shelves()

    # ------------------------------------------------------------------
    # Physical Hardcover Image Builder (Shadow + Spine Crease + Pages)
    # ------------------------------------------------------------------
    def _build_cover_face(self, book, coverW, coverH):
        rawCover = self._resolve_cover_pil(book)
        if rawCover is not None:
            face = ImageOps.fit(
                rawCover,
                (coverW, coverH),
                method=Image.Resampling.LANCZOS,
            )
        elif self.rawBlankCover is not None:
            face = ImageOps.fit(
                self.rawBlankCover,
                (coverW, coverH),
                method=Image.Resampling.LANCZOS,
            )
            self._paint_title_on_cover(face, book, coverW, coverH, "#FAF0D9", "#E6C782")
        else:
            bookSeed = str(book.get("bookId") or book.get("title") or "0")
            paletteIdx = int(hashlib.md5(bookSeed.encode("utf-8")).hexdigest()[:6], 16) % len(COVER_PALETTES)
            bgHex, textHex, goldHex = COVER_PALETTES[paletteIdx]
            face = Image.new("RGBA", (coverW, coverH), bgHex)
            self._paint_title_on_cover(face, book, coverW, coverH, textHex, goldHex)

        # Subtle vertical left-spine hinge shading so every book reads as 3D
        overlay = Image.new("RGBA", (coverW, coverH), (0, 0, 0, 0))
        oDraw = ImageDraw.Draw(overlay)
        spineW = max(5, int(coverW * 0.06))
        for x in range(spineW):
            alpha = int(82 * (1.0 - x / spineW))
            oDraw.line([(x, 0), (x, coverH)], fill=(12, 8, 5, alpha))
        # Subtle spine groove line
        grooveX = max(6, int(coverW * 0.08))
        oDraw.line([(grooveX, 0), (grooveX, coverH)], fill=(255, 245, 225, 38))
        # Crisp subtle top highlight
        oDraw.line([(0, 0), (coverW, 0)], fill=(255, 248, 232, 46))
        face.alpha_composite(overlay)
        return face

    def _paint_title_on_cover(self, face, book, coverW, coverH, textHex, goldHex):
        draw = ImageDraw.Draw(face)
        # Double gold-foil decorative frame
        inset1 = max(6, int(coverW * 0.07))
        inset2 = inset1 + 3
        draw.rectangle(
            [inset1, inset1, coverW - inset1, coverH - inset1],
            outline=goldHex,
            width=1,
        )
        draw.rectangle(
            [inset2, inset2, coverW - inset2, coverH - inset2],
            outline=goldHex,
            width=1,
        )

        # Tiny genre ribbon at top
        genre = (book.get("genre") or "BOOK").upper()[:14]
        gFont = _load_cover_font(max(8, int(coverH * 0.052)), bold=True)
        gBox = draw.textbbox((0, 0), genre, font=gFont)
        gx = (coverW - (gBox[2] - gBox[0])) / 2
        draw.text((gx, inset2 + 7), genre, font=gFont, fill=goldHex)

        # Wrapped title centered
        titleText = (book.get("title") or "Untitled").strip()
        titleSize = max(10, int(coverW * 0.115))
        tFont = _load_cover_font(titleSize, bold=True)
        maxTextW = coverW - inset2 * 2 - 10
        lines = _wrap_text_to_width(draw, titleText, tFont, maxTextW, maxLines=4)

        lineStep = int(titleSize * 1.24)
        totalTitleH = len(lines) * lineStep
        startY = int(coverH * 0.44 - totalTitleH / 2)
        for i, line in enumerate(lines):
            bb = draw.textbbox((0, 0), line, font=tFont)
            lx = (coverW - (bb[2] - bb[0])) / 2
            draw.text((lx, startY + i * lineStep), line, font=tFont, fill=textHex)

        # Author near bottom
        authorText = (book.get("author") or "").strip()
        if authorText:
            aFont = _load_cover_font(max(8, int(coverW * 0.08)), bold=False)
            aLines = _wrap_text_to_width(draw, authorText, aFont, maxTextW, maxLines=2)
            aStep = max(10, int(coverW * 0.095))
            aStartY = coverH - inset2 - 8 - len(aLines) * aStep
            for i, line in enumerate(aLines):
                bb = draw.textbbox((0, 0), line, font=aFont)
                lx = (coverW - (bb[2] - bb[0])) / 2
                draw.text((lx, aStartY + i * aStep), line, font=aFont, fill=textHex)

    def _compose_book_sprite(self, book, coverW, coverH, isHovered=False, progress=0.0):
        """Returns (RGBA Image, coverOffsetX, coverOffsetY) with shadow & page edges baked in."""
        face = self._build_cover_face(book, coverW, coverH)

        pageEdge = max(3, int(coverW * 0.032))
        blurRadius = int(4 + 8 * progress) if isHovered else 4
        shOffsetX = int(3 + 6 * progress) if isHovered else 3
        shOffsetY = int(4 + 10 * progress) if isHovered else 4

        padLeft = blurRadius + 3
        padTop = blurRadius + 3
        padRight = pageEdge + blurRadius + shOffsetX + 2
        padBottom = pageEdge + blurRadius + shOffsetY + 2

        totalW = coverW + padLeft + padRight
        totalH = coverH + padTop + padBottom
        sprite = Image.new("RGBA", (totalW, totalH), (0, 0, 0, 0))

        # 1. Soft Gaussian drop shadow
        shadowAlpha = int(130 + 60 * progress) if isHovered else 135
        shadowLayer = Image.new("RGBA", (totalW, totalH), (0, 0, 0, 0))
        sDraw = ImageDraw.Draw(shadowLayer)
        sDraw.rectangle(
            [
                padLeft + shOffsetX,
                padTop + shOffsetY,
                padLeft + coverW + pageEdge + shOffsetX,
                padTop + coverH + pageEdge + shOffsetY,
            ],
            fill=(8, 5, 3, shadowAlpha),
        )
        shadowLayer = shadowLayer.filter(ImageFilter.GaussianBlur(blurRadius))
        sprite.alpha_composite(shadowLayer)

        draw = ImageDraw.Draw(sprite)

        # 2. Cream paper block edges (right + bottom edge give real thickness)
        bx1, by1 = padLeft, padTop
        bx2, by2 = padLeft + coverW, padTop + coverH
        draw.rectangle(
            [bx2, by1 + 2, bx2 + pageEdge, by2 + pageEdge - 1],
            fill=(228, 217, 194, 255),
        )
        draw.rectangle(
            [bx1 + 2, by2, bx2 + pageEdge, by2 + pageEdge],
            fill=(212, 199, 174, 255),
        )
        # Subtle ruled page lines
        if pageEdge >= 4:
            draw.line(
                [(bx2 + 2, by1 + 3), (bx2 + 2, by2 + 1)],
                fill=(178, 164, 140, 255),
            )
            draw.line(
                [(bx1 + 3, by2 + 2), (bx2 + 1, by2 + 2)],
                fill=(164, 149, 125, 255),
            )

        # 3. Paste crisp cover face on top
        sprite.alpha_composite(face, (bx1, by1))

        # 4. Warm gold highlight rim on hover so the popped-out book catches light
        if isHovered and progress > 0.05:
            rimColor = (244, 218, 164, int(235 * progress))
            draw.rectangle([bx1, by1, bx2 - 1, by2 - 1], outline=rimColor, width=2)

        return sprite, padLeft, padTop

    # ------------------------------------------------------------------
    # Responsive Layout & Full Shelf Rendering
    # ------------------------------------------------------------------
    def _on_configure(self, event):
        if self._destroyed:
            return
        if event.width < 120 or event.height < 120:
            return
        if abs(event.width - self.lastCanvasWidth) < 6 and abs(event.height - self.lastCanvasHeight) < 6:
            return
        self.lastCanvasWidth = event.width
        self.lastCanvasHeight = event.height
        self._schedule_render(delayMs=45)

    def _schedule_render(self, delayMs=45):
        if self.resizeJob is not None:
            try:
                self.after_cancel(self.resizeJob)
            except Exception:
                pass
        self.resizeJob = self.after(delayMs, self._render_shelves)

    def _build_tiled_texture(self, srcPil, width, height, tileHorizOnly=False):
        if srcPil is None or width <= 0 or height <= 0:
            return None
        if tileHorizOnly:
            scale = height / max(1, srcPil.height)
            tileW = max(1, int(srcPil.width * scale))
            tile = srcPil.resize((tileW, height), Image.Resampling.LANCZOS)
            out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            for x in range(0, width, tileW):
                out.paste(tile, (x, 0))
            return out

        tileW, tileH = srcPil.size
        maxDim = 360
        if tileW > maxDim or tileH > maxDim:
            ratio = min(maxDim / tileW, maxDim / tileH)
            tileW = max(1, int(tileW * ratio))
            tileH = max(1, int(tileH * ratio))
            tile = srcPil.resize((tileW, tileH), Image.Resampling.LANCZOS)
        else:
            tile = srcPil

        out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        for y in range(0, height, tileH):
            for x in range(0, width, tileW):
                out.paste(tile, (x, y))
        return out

    def _build_vertical_stile(self, stileW, totalHeight):
        if self.rawShelfSide is None:
            return None
        src = self.rawShelfSide
        # Rotate landscape plank images so grain runs vertically
        if src.width > src.height:
            src = src.transpose(Image.Transpose.ROTATE_90)
        # Trim tapered ends so vertical tiling has zero gaps
        if src.height > 40:
            cut = max(4, int(src.height * 0.14))
            src = src.crop((0, cut, src.width, src.height - cut))
        scale = stileW / max(1, src.width)
        tileH = max(24, int(src.height * scale))
        tile = src.resize((stileW, tileH), Image.Resampling.LANCZOS)

        out = Image.new("RGBA", (stileW, totalHeight), (62, 42, 28, 255))
        for y in range(0, totalHeight, tileH):
            out.paste(tile, (0, y), tile)
        draw = ImageDraw.Draw(out)
        draw.line([(0, 0), (0, totalHeight)], fill=(31, 20, 13, 255), width=2)
        draw.line([(stileW - 1, 0), (stileW - 1, totalHeight)], fill=(31, 20, 13, 255), width=2)
        return out

    def _render_shelves(self):
        if self._destroyed or not self.winfo_exists():
            return
        self.resizeJob = None

        width = self.canvas.winfo_width()
        viewH = self.canvas.winfo_height()
        if width < 120 or viewH < 120:
            return

        self._reset_interaction_state()
        self.canvas.delete("all")
        self.imageRefs.clear()
        self.bookSlots = []

        stileW = self.cfg["stile_width"]
        innerX1 = stileW
        innerX2 = max(innerX1 + 200, width - stileW)
        innerW = innerX2 - innerX1

        minCols = self.cfg["min_books_per_row"]
        targetW = self.cfg["book_width"]
        maxW = self.cfg["max_book_width"]
        gap = self.cfg["book_gap"]
        padX = self.cfg["shelf_pad_x"]
        ledgeTopH = self.cfg["ledge_top_h"]
        ledgeFrontH = self.cfg["ledge_front_h"]
        shelfTopPad = self.cfg["shelf_top_pad"]

        usableW = max(200, innerW - padX * 2)
        cols = max(minCols, int((usableW + gap) // (targetW + gap)))
        bookW = int((usableW - gap * (cols - 1)) / cols)
        bookW = max(84, min(maxW, bookW))
        bookH = int(round(bookW * 1.48))

        fullGridW = cols * bookW + (cols - 1) * gap
        rowStartX = innerX1 + (innerW - fullGridW) / 2

        topMargin = 18
        bottomMargin = 24
        rowPitch = shelfTopPad + bookH + ledgeTopH + ledgeFrontH

        numBookRows = max(1, (len(self.books) + cols - 1) // cols) if self.books else 0
        minFillRows = max(2, int((viewH - topMargin - bottomMargin) // max(1, rowPitch)))
        totalRows = max(numBookRows, minFillRows)
        totalHeight = max(viewH, topMargin + totalRows * rowPitch + bottomMargin)

        # 1. Wood back wall
        if self.rawShelfBack is not None:
            backPil = self._build_tiled_texture(self.rawShelfBack, innerW, totalHeight)
        else:
            backPil = _generate_procedural_wood_back(innerW, totalHeight)
        backPhoto = ImageTk.PhotoImage(backPil, master=self.canvas)
        self.imageRefs.append(backPhoto)
        self.canvas.create_image(innerX1, 0, anchor="nw", image=backPhoto)

        # 2. Left & right vertical wooden bookcase pillars
        sidePil = self._build_vertical_stile(stileW, totalHeight)
        if sidePil is not None:
            sidePhoto = ImageTk.PhotoImage(sidePil, master=self.canvas)
            self.imageRefs.append(sidePhoto)
            self.canvas.create_image(0, 0, anchor="nw", image=sidePhoto)
            self.canvas.create_image(innerX2, 0, anchor="nw", image=sidePhoto)
        else:
            for sx in (0, innerX2):
                self.canvas.create_rectangle(
                    sx, 0, sx + stileW, totalHeight,
                    fill="#3E2A1C", outline="#1F140D", width=2,
                )
                edgeX = sx + stileW - 3 if sx == 0 else sx + 2
                self.canvas.create_line(
                    edgeX, 0, edgeX, totalHeight,
                    fill="#664731", width=2,
                )

        # 3. Continuous horizontal wooden shelf ledges across the full bookcase width
        plankH = ledgeTopH + ledgeFrontH
        if self.rawShelfPlank is not None:
            plankPil = self.rawShelfPlank.resize((innerW, plankH), Image.Resampling.LANCZOS)
        else:
            plankPil = _generate_procedural_wood_plank(innerW, ledgeTopH, ledgeFrontH)
        plankPhoto = ImageTk.PhotoImage(plankPil, master=self.canvas)
        self.imageRefs.append(plankPhoto)

        # Precompute top strip shadow cast under each shelf onto the back wall
        for r in range(totalRows):
            rowTopY = topMargin + r * rowPitch
            plankY = rowTopY + shelfTopPad + bookH - int(ledgeTopH * 0.45)

            # Faint dark ambient band right under the shelf above
            if r > 0:
                self.canvas.create_rectangle(
                    innerX1, rowTopY - 2, innerX2, rowTopY + 12,
                    fill="#140D09", outline="", stipple="gray50",
                )

            # Horizontal shelf plank
            self.canvas.create_image(innerX1, plankY, anchor="nw", image=plankPhoto)

            # Dark cast shadow below the plank's front edge
            self.canvas.create_rectangle(
                innerX1, plankY + plankH, innerX2, plankY + plankH + 6,
                fill="#140D09", outline="", stipple="gray25",
            )

        # 4. Empty catalog plaque if no books match
        if not self.books:
            cx = innerX1 + innerW / 2
            cy = min(viewH / 2, totalHeight / 2)
            self.canvas.create_rectangle(
                cx - 210, cy - 38, cx + 210, cy + 38,
                fill=theme.COLORS["bg_surface"],
                outline=theme.COLORS["border"],
                width=2,
            )
            self.canvas.create_text(
                cx, cy,
                text="No books match your filters on this shelf.",
                font=(theme.FONTS["body_family"], 13, "bold"),
                fill=theme.COLORS["text_main"],
                justify="center",
            )
            self.canvas.configure(scrollregion=(0, 0, width, totalHeight))
            return

        # 5. Populate front-facing book covers + tiny shelf-edge status nameplates
        fontFamily = theme.FONTS["body_family"]
        for idx, book in enumerate(self.books):
            row = idx // cols
            col = idx % cols
            bx = int(rowStartX + col * (bookW + gap))
            rowTopY = topMargin + row * rowPitch
            by = int(rowTopY + shelfTopPad)

            sprite, offX, offY = self._compose_book_sprite(book, bookW, bookH, isHovered=False)
            photo = ImageTk.PhotoImage(sprite, master=self.canvas)
            self.imageRefs.append(photo)

            imgId = self.canvas.create_image(
                bx - offX,
                by - offY,
                anchor="nw",
                image=photo,
            )

            # Tiny vintage nameplate centered on the wooden front lip below the book
            plankY = rowTopY + shelfTopPad + bookH - int(ledgeTopH * 0.45)
            plateCy = plankY + ledgeTopH + ledgeFrontH // 2
            plateW = max(72, min(bookW - 4, 114))
            plateH = 19
            pcx = bx + bookW / 2

            if not book.get("isBorrowed"):
                dotColor = "#2E7D4F"
                statusShort = "Available"
            elif book.get("isOverdue"):
                dotColor = "#B23232"
                statusShort = "Overdue"
            else:
                dotColor = "#C27524"
                statusShort = "Checked Out"

            copies = int(book.get("totalCopies") or 1)
            if copies > 1 and bookW >= 106:
                statusShort = f"{statusShort} • {book.get('copyIndex', 1)}/{copies}"

            self.canvas.create_rectangle(
                pcx - plateW / 2, plateCy - plateH / 2,
                pcx + plateW / 2, plateCy + plateH / 2,
                fill="#F5ECD7", outline="#B09369", width=1,
            )
            self.canvas.create_oval(
                pcx - plateW / 2 + 6, plateCy - 3.5,
                pcx - plateW / 2 + 13, plateCy + 3.5,
                fill=dotColor, outline="",
            )
            self.canvas.create_text(
                pcx + 5,
                plateCy,
                text=statusShort,
                font=(fontFamily, 8, "bold"),
                fill="#2B1E14",
                anchor="center",
            )

            self.bookSlots.append({
                "index": idx,
                "book": book,
                "x1": bx,
                "y1": by,
                "x2": bx + bookW,
                "y2": by + bookH,
                "bookW": bookW,
                "bookH": bookH,
                "itemId": imgId,
                "innerX1": innerX1,
                "innerX2": innerX2,
            })

        self.canvas.configure(scrollregion=(0, 0, width, totalHeight))

    # ------------------------------------------------------------------
    # Smooth Zero-Flicker Hover Zoom + 2-Second Description Tooltip
    # ------------------------------------------------------------------
    def _hit_test_slot(self, cx, cy):
        # 1. Always check exact resting rects first so sliding onto a neighbor feels instant
        for slot in self.bookSlots:
            if slot["x1"] <= cx <= slot["x2"] and slot["y1"] <= cy <= slot["y2"]:
                return slot["index"]
        # 2. If cursor sits in the popped-out rim around the currently hovered cover, keep it hovered
        if self.hoveredSlotIndex is not None and 0 <= self.hoveredSlotIndex < len(self.bookSlots):
            s = self.bookSlots[self.hoveredSlotIndex]
            padX = int(s["bookW"] * 0.14)
            padTop = int(s["bookH"] * 0.16) + self.cfg["hover_lift_px"]
            padBot = int(s["bookH"] * 0.08)
            if (s["x1"] - padX) <= cx <= (s["x2"] + padX) and (s["y1"] - padTop) <= cy <= (s["y2"] + padBot):
                return self.hoveredSlotIndex
        return None

    def _on_enter(self, _event):
        self._pointerOverCanvas = True

    def _on_leave(self, _event):
        self._pointerOverCanvas = False
        self._set_hovered_slot(None)

    def _on_motion(self, event):
        if self._destroyed or not self.winfo_exists():
            return
        if self.winfo_toplevel().grab_current() is not None:
            self._set_hovered_slot(None)
            return

        self._pointerOverCanvas = True
        self.lastCursorRoot = (event.x_root, event.y_root)

        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        hitIdx = self._hit_test_slot(cx, cy)
        self._set_hovered_slot(hitIdx)

    def _on_click(self, event):
        if self._destroyed or not self.winfo_exists():
            return
        if self.winfo_toplevel().grab_current() is not None:
            return

        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        hitIdx = self._hit_test_slot(cx, cy)
        if hitIdx is None or hitIdx >= len(self.bookSlots):
            return

        book = self.bookSlots[hitIdx]["book"]
        self._hide_tooltip()
        if self.tooltipJob is not None:
            self.after_cancel(self.tooltipJob)
            self.tooltipJob = None

        if self.onOpenBook:
            self.onOpenBook(book)

    def _on_mouse_wheel(self, event):
        if self._destroyed or not self.winfo_exists():
            return
        if not self._pointerOverCanvas:
            return
        if self.winfo_toplevel().grab_current() is not None:
            return

        self._hide_tooltip()
        if self.tooltipJob is not None:
            self.after_cancel(self.tooltipJob)
            self.tooltipJob = None

        units = int(-1 * (event.delta / 120)) if event.delta else 0
        if units != 0:
            self.canvas.yview_scroll(units * 2, "units")

    def _set_hovered_slot(self, newIdx):
        if newIdx == self.hoveredSlotIndex:
            return

        # Restore previous slot if switching directly from one book to another
        if self.hoveredSlotIndex is not None and self.hoveredSlotIndex < len(self.bookSlots):
            prevSlot = self.bookSlots[self.hoveredSlotIndex]
            self.canvas.itemconfigure(prevSlot["itemId"], state="normal")
        self.canvas.delete("hover_book")
        self.hoverPhotoRef = None

        if self.tooltipJob is not None:
            self.after_cancel(self.tooltipJob)
            self.tooltipJob = None
        self._hide_tooltip()

        self.hoveredSlotIndex = newIdx
        self.hoverProgress = 0.0

        if newIdx is None:
            self.hoverTarget = 0.0
            self.canvas.configure(cursor="")
            return

        self.canvas.configure(cursor="hand2")
        self.hoverTarget = 1.0
        self._animate_hover()

        delayMs = self.cfg.get("tooltip_delay_ms", 2000)
        expectedBookId = self.bookSlots[newIdx]["book"].get("bookId")
        self.tooltipJob = self.after(
            delayMs,
            lambda bid=expectedBookId: self._show_tooltip(bid),
        )

    def _animate_hover(self):
        if self._destroyed or not self.winfo_exists():
            return
        if self.hoveredSlotIndex is None or self.hoveredSlotIndex >= len(self.bookSlots):
            return

        slot = self.bookSlots[self.hoveredSlotIndex]
        step = 0.24
        self.hoverProgress = min(self.hoverTarget, self.hoverProgress + step)
        # Smooth cubic ease-out
        eased = 1.0 - (1.0 - self.hoverProgress) ** 3

        maxZoom = self.cfg["hover_scale"]
        zoom = 1.0 + (maxZoom - 1.0) * eased
        newW = max(1, int(round(slot["bookW"] * zoom)))
        newH = max(1, int(round(slot["bookH"] * zoom)))

        sprite, offX, offY = self._compose_book_sprite(
            slot["book"], newW, newH, isHovered=True, progress=eased
        )
        photo = ImageTk.PhotoImage(sprite, master=self.canvas)
        self.hoverPhotoRef = photo

        centerX = (slot["x1"] + slot["x2"]) / 2
        centerY = (slot["y1"] + slot["y2"]) / 2 - self.cfg["hover_lift_px"] * eased

        # Keep popped-out edges tucked nicely inside the left/right wood pillars
        halfW = newW / 2
        minCx = slot["innerX1"] + halfW + 4
        maxCx = slot["innerX2"] - halfW - 4
        if minCx <= maxCx:
            centerX = max(minCx, min(maxCx, centerX))

        drawX = centerX - newW / 2 - offX
        drawY = centerY - newH / 2 - offY

        self.canvas.itemconfigure(slot["itemId"], state="hidden")
        self.canvas.delete("hover_book")
        self.canvas.create_image(drawX, drawY, anchor="nw", image=photo, tags=("hover_book",))
        self.canvas.tag_raise("hover_book")

        if self.hoverProgress < self.hoverTarget:
            self.zoomJob = self.after(16, self._animate_hover)
        else:
            self.zoomJob = None

    # ------------------------------------------------------------------
    # Vintage Index-Card Description Tooltip (appears 2s after hover)
    # ------------------------------------------------------------------
    def _show_tooltip(self, expectedBookId):
        self.tooltipJob = None
        if self._destroyed or not self.winfo_exists():
            return
        if not self._pointerOverCanvas or self.hoveredSlotIndex is None:
            return
        if self.winfo_toplevel().grab_current() is not None:
            return

        book = self.bookSlots[self.hoveredSlotIndex]["book"]
        if book.get("bookId") != expectedBookId:
            return

        self._hide_tooltip()
        self.tooltipBookId = expectedBookId

        tip = tk.Toplevel(self)
        tip.withdraw()
        tip.wm_overrideredirect(True)
        tip.wm_attributes("-topmost", True)
        tip.configure(bg="#183022")

        card = tk.Frame(tip, bg="#FAF3E2", bd=0, padx=12, pady=10)
        card.pack(padx=2, pady=2)

        headerFam = theme.FONTS["heading_family"]
        bodyFam = theme.FONTS["body_family"]

        titleStr = (book.get("title") or "Untitled").strip()
        tk.Label(
            card,
            text=titleStr,
            font=(headerFam, 10, "bold"),
            fg="#241911",
            bg="#FAF3E2",
            wraplength=260,
            justify="left",
            anchor="w",
        ).pack(fill="x")

        metaParts = []
        if book.get("author"):
            metaParts.append(f"by {book['author']}")
        if book.get("bookId"):
            metaParts.append(book["bookId"])
        if metaParts:
            tk.Label(
                card,
                text="  •  ".join(metaParts),
                font=(bodyFam, 8, "bold"),
                fg="#5E4C3A",
                bg="#FAF3E2",
                wraplength=260,
                justify="left",
                anchor="w",
            ).pack(fill="x", pady=(1, 5))

        tk.Frame(card, bg="#D4C2A5", height=1).pack(fill="x", pady=(0, 6))

        rawDesc = (book.get("description") or "").strip()
        if rawDesc:
            descSnippet = " ".join(rawDesc.split())
            if len(descSnippet) > 200:
                descSnippet = descSnippet[:197].rstrip() + "..."
        else:
            genre = book.get("genre") or "General"
            yr = f" ({book['publishYear']})" if book.get("publishYear") else ""
            descSnippet = f"{genre}{yr}. Click this cover to open full book details and borrow options."

        tk.Label(
            card,
            text=descSnippet,
            font=(bodyFam, 9),
            fg="#2E2218",
            bg="#FAF3E2",
            wraplength=260,
            justify="left",
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            card,
            text="Click cover to view details & borrow →",
            font=(bodyFam, 8, "bold"),
            fg="#264B36",
            bg="#FAF3E2",
            anchor="w",
        ).pack(fill="x", pady=(7, 0))

        tip.update_idletasks()
        tipW = tip.winfo_reqwidth()
        tipH = tip.winfo_reqheight()
        scrW = self.winfo_screenwidth()
        scrH = self.winfo_screenheight()

        curX, curY = self.lastCursorRoot
        posX = curX + 18
        posY = curY + 18
        # Flip left or up if near right/bottom monitor edge
        if posX + tipW + 12 > scrW:
            posX = max(8, curX - tipW - 14)
        if posY + tipH + 12 > scrH:
            posY = max(8, curY - tipH - 14)

        tip.geometry(f"+{posX}+{posY}")
        tip.deiconify()
        tip.lift()
        self.tooltipWin = tip

    def _hide_tooltip(self):
        if self.tooltipWin is not None:
            try:
                if self.tooltipWin.winfo_exists():
                    self.tooltipWin.destroy()
            except Exception:
                pass
            self.tooltipWin = None
            self.tooltipBookId = None