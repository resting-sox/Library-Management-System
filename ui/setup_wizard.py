import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageOps, ImageTk
import theme
from core.auth import setup_new_library
from core.seed import seed_demo_library
from ui.components import make_button


class SetupWizard(ctk.CTkFrame):
    def __init__(self, parent, onComplete):
        super().__init__(parent, fg_color=theme.COLORS["border_frame"])
        self.onComplete = onComplete
        self.currentStep = "landing"  # "landing" | "fresh" | "demo"
        self.resizeJob = None
        self.lastCanvasSize = (0, 0)
        self.imageRefs = []
        self.activeOverlayWidget = None

        # Preload source PIL images once so resizing stays fast
        self.rawWallpaper = self._load_pil(theme.get_active_wallpaper_path())
        self.rawTitlePaper = self._prepare_title_paper_pil()
        self.rawShelves = self._prepare_shelf_sources()
        self.rawLetters = self._prepare_letter_sources()
        self.subLetterBank = self._prepare_phrase_letters("LIBRARY MANAGEMENT SYSTEM")

        self.canvas = tk.Canvas(
            self,
            bg=theme.COLORS["border_frame"],
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_canvas_resize)

    # ------------------------------------------------------------------
    # Image Loading & Smart Auto-Prep Helpers
    # ------------------------------------------------------------------
    def _load_pil(self, path):
        if not path:
            return None
        try:
            return Image.open(path).convert("RGBA")
        except Exception:
            return None

    def _strip_white_corners(self, img, threshold=28, minBrightness=235):
        w, h = img.size
        corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
        if any(img.getpixel(pt)[3] < 240 for pt in corners):
            return img

        cleaned = img.copy()
        for pt in corners:
            r, g, b, a = cleaned.getpixel(pt)
            if r > minBrightness and g > minBrightness and b > minBrightness and a > 240:
                ImageDraw.floodfill(cleaned, pt, (0, 0, 0, 0), thresh=threshold)
        return cleaned

    def _prepare_title_paper_pil(self):
        raw = self._load_pil(theme.get_asset_path("title_paper"))
        if raw is None:
            return None
        return self._strip_white_corners(raw, threshold=10, minBrightness=248)

    def _prepare_shelf_sources(self):
        fullImg = self._load_pil(theme.get_asset_path("bookshelf_full"))
        leftImg = self._load_pil(theme.get_asset_path("shelf_left"))
        rightImg = self._load_pil(theme.get_asset_path("shelf_right"))
        topImg = self._load_pil(theme.get_asset_path("shelf_top"))
        bottomImg = self._load_pil(theme.get_asset_path("shelf_bottom"))

        if fullImg is not None:
            fw, fh = fullImg.size
            colW = fw // 3
            rowH = fh // 6
            if leftImg is None:
                leftImg = fullImg.crop((0, 0, colW, fh))
            if rightImg is None:
                rightImg = fullImg.crop((fw - colW, 0, fw, fh))
            if topImg is None:
                topImg = fullImg.crop((colW, 0, fw - colW, rowH))
            if bottomImg is None:
                bottomImg = fullImg.crop((colW, fh - rowH, fw - colW, fh))

        return {
            "left": leftImg,
            "right": rightImg,
            "top": topImg,
            "bottom": bottomImg if bottomImg is not None else topImg,
        }

    def _prepare_letter_sources(self):
        slots = [("D", "D"), ("E1", "E"), ("W", "W"), ("E2", "E"), ("Y", "Y")]
        loaded = []
        for slotKey, fallbackChar in slots:
            path = theme.get_letter_image_path(slotKey)
            pilImg = self._load_pil(path)
            if pilImg is not None:
                pilImg = self._strip_white_corners(pilImg)
            loaded.append((slotKey, fallbackChar, pilImg))
        return loaded

    def _prepare_phrase_letters(self, phrase):
        bank = {}
        for ch in phrase.upper():
            if not ch.isalpha() or ch in bank:
                continue
            path = theme.get_letter_image_path(ch)
            pilImg = self._load_pil(path)
            if pilImg is not None:
                pilImg = self._strip_white_corners(pilImg)
            bank[ch] = pilImg
        return bank

    def _measure_phrase_row(self, phrase, targetH, maxWidth, letterGap=4, wordGap=18):
        fallbackColors = [
            ("#7A2828", "#F6EBD4"),
            ("#D8A642", "#261A12"),
            ("#2B2623", "#F4EAD4"),
            ("#325840", "#FAF3E2"),
            ("#4E6E81", "#FAF3E2"),
            ("#8A5A44", "#F6EBD4"),
        ]

        rawItems = []
        totalW = 0
        colorIdx = 0
        chars = list(phrase.upper())

        for i, ch in enumerate(chars):
            if ch == " ":
                rawItems.append(("space", None, wordGap))
                totalW += wordGap
                continue

            pilImg = self.subLetterBank.get(ch)
            if pilImg is not None:
                scale = targetH / max(1, pilImg.height)
                tileW = max(12, int(pilImg.width * scale))
                rawItems.append(("img", pilImg, tileW))
            else:
                tileW = max(14, int(targetH * 0.80))
                rawItems.append(("tile", (ch, fallbackColors[colorIdx % len(fallbackColors)]), tileW))
                colorIdx += 1

            totalW += tileW
            if i + 1 < len(chars) and chars[i + 1] != " ":
                rawItems.append(("gap", None, letterGap))
                totalW += letterGap

        shrink = (maxWidth / totalW) if (totalW > maxWidth and totalW > 0) else 1.0
        actualH = max(18, int(targetH * shrink))
        finalItems = []
        finalTotalW = 0

        for kind, payload, tw in rawItems:
            if kind in ("space", "gap"):
                nw = max(2, int(tw * shrink))
                finalItems.append((kind, None, nw, actualH))
            elif kind == "img":
                nw = max(10, int(tw * shrink))
                resized = payload.resize((nw, actualH), Image.Resampling.LANCZOS)
                finalItems.append(("img", resized, nw, actualH))
            else:
                nw = max(10, int(tw * shrink))
                finalItems.append(("tile", payload, nw, actualH))
            finalTotalW += nw

        return finalItems, finalTotalW, actualH

    def _draw_phrase_row(self, cx, cy, layoutItems, totalW):
        curX = cx - totalW / 2
        for kind, payload, tw, th in layoutItems:
            if kind in ("space", "gap"):
                curX += tw
                continue

            letterCx = curX + tw / 2
            if kind == "img":
                photo = ImageTk.PhotoImage(payload, master=self.canvas)
                self.imageRefs.append(photo)
                self.canvas.create_image(letterCx, cy, anchor="center", image=photo)
            else:
                char, (bgHex, fgHex) = payload
                x1, y1 = curX, cy - th / 2
                x2, y2 = curX + tw, cy + th / 2
                self.canvas.create_rectangle(
                    x1 + 1, y1 + 2, x2 + 1, y2 + 2,
                    fill=theme.COLORS["border_trim"], outline="",
                )
                self.canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill=bgHex, outline="#FAF3E2", width=1,
                )
                self.canvas.create_text(
                    letterCx,
                    cy,
                    text=char,
                    font=(theme.FONTS["body_family"], max(9, int(th * 0.54)), "bold"),
                    fill=fgHex,
                )
            curX += tw

    def _build_tiled_image(self, sourceImg, targetW, targetH, tileHorizOnly=False):
        if sourceImg is None or targetW <= 0 or targetH <= 0:
            return None

        if tileHorizOnly:
            scale = targetH / max(1, sourceImg.height)
            tileW = max(1, int(sourceImg.width * scale))
            tile = sourceImg.resize((tileW, targetH), Image.Resampling.LANCZOS)
            canvasImg = Image.new("RGBA", (targetW, targetH), (0, 0, 0, 0))
            for x in range(0, targetW, tileW):
                canvasImg.paste(tile, (x, 0))
            return canvasImg

        tileW, tileH = sourceImg.size
        maxTile = 460
        if tileW > maxTile or tileH > maxTile:
            ratio = min(maxTile / tileW, maxTile / tileH)
            tileW = max(1, int(tileW * ratio))
            tileH = max(1, int(tileH * ratio))
            tile = sourceImg.resize((tileW, tileH), Image.Resampling.LANCZOS)
        else:
            tile = sourceImg

        canvasImg = Image.new("RGBA", (targetW, targetH), (0, 0, 0, 0))
        for y in range(0, targetH, tileH):
            for x in range(0, targetW, tileW):
                canvasImg.paste(tile, (x, y))
        return canvasImg

    def _create_rounded_rect(self, x1, y1, x2, y2, radius=14, **kwargs):
        r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
        points = [
            x1 + r, y1,
            x1 + r, y1,
            x2 - r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1 + r,
            x1, y1,
        ]
        return self.canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)

    # ------------------------------------------------------------------
    # Resize & Master Redraw
    # ------------------------------------------------------------------
    def _on_canvas_resize(self, event):
        newSize = (event.width, event.height)
        if newSize == self.lastCanvasSize or event.width < 50 or event.height < 50:
            return
        self.lastCanvasSize = newSize
        if self.resizeJob is not None:
            self.after_cancel(self.resizeJob)
        self.resizeJob = self.after(35, self._render_scene)

    def _switch_step(self, stepName):
        self.currentStep = stepName
        self._render_scene()

    def _destroy_overlay(self):
        if self.activeOverlayWidget is not None:
            if self.activeOverlayWidget.winfo_exists():
                self.activeOverlayWidget.destroy()
            self.activeOverlayWidget = None

    def _render_scene(self):
        if not self.winfo_exists():
            return
        self.resizeJob = None

        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width < 50 or height < 50:
            return

        self._destroy_overlay()
        self.canvas.delete("all")
        self.imageRefs.clear()
        self.canvas.configure(cursor="")

        sideW = theme.SETUP_FRAME["side_border"]
        topH = theme.SETUP_FRAME["top_border"]
        botH = theme.SETUP_FRAME["bottom_border"]
        trim = theme.SETUP_FRAME["trim_width"]

        innerX1 = sideW
        innerY1 = topH
        innerX2 = max(innerX1 + 200, width - sideW)
        innerY2 = max(innerY1 + 200, height - botH)
        innerW = innerX2 - innerX1
        innerH = innerY2 - innerY1

        # 1. Dark green outer frame base
        self.canvas.create_rectangle(
            0, 0, width, height,
            fill=theme.COLORS["border_frame"],
            outline="",
        )

        # 2. Thick bookshelf strips on all 4 sides
        self._draw_border_strip(
            self.rawShelves["left"],
            trim,
            innerY1,
            max(1, innerX1 - trim * 2),
            innerH,
            mode="fit_side",
        )
        self._draw_border_strip(
            self.rawShelves["right"],
            innerX2 + trim,
            innerY1,
            max(1, width - innerX2 - trim * 2),
            innerH,
            mode="fit_side",
        )
        self._draw_border_strip(
            self.rawShelves["top"],
            trim,
            trim,
            max(1, width - trim * 2),
            max(1, innerY1 - trim * 2),
            mode="tile_row",
        )
        self._draw_border_strip(
            self.rawShelves["bottom"],
            trim,
            innerY2 + trim,
            max(1, width - trim * 2),
            max(1, height - innerY2 - trim * 2),
            mode="tile_row",
        )

        # 3. Dark green boundary frame around inner page
        self.canvas.create_rectangle(
            innerX1 - trim,
            innerY1 - trim,
            innerX2 + trim,
            innerY2 + trim,
            fill=theme.COLORS["border_frame"],
            outline=theme.COLORS["border_trim"],
            width=2,
        )

        # 4. Inner page background (solid fallback + tiled wallpaper)
        self.canvas.create_rectangle(
            innerX1,
            innerY1,
            innerX2,
            innerY2,
            fill=theme.COLORS["bg_window"],
            outline=theme.COLORS["border_trim"],
            width=2,
        )

        if self.rawWallpaper is not None:
            tiledBg = self._build_tiled_image(self.rawWallpaper, innerW, innerH)
            if tiledBg is not None:
                bgPhoto = ImageTk.PhotoImage(tiledBg, master=self.canvas)
                self.imageRefs.append(bgPhoto)
                self.canvas.create_image(innerX1, innerY1, anchor="nw", image=bgPhoto)

        # 5. Active view inside the center opening
        if self.currentStep == "landing":
            self._draw_landing_view(innerX1, innerY1, innerW, innerH)
        elif self.currentStep == "fresh":
            self._draw_fresh_library_view(innerX1, innerY1, innerW, innerH)
        else:
            self._draw_demo_view(innerX1, innerY1, innerW, innerH)

    def _draw_border_strip(self, pilImg, x, y, w, h, mode="tile_row"):
        if w <= 2 or h <= 2:
            return

        if pilImg is None:
            self.canvas.create_rectangle(
                x, y, x + w, y + h,
                fill="#203D2C",
                outline=theme.COLORS["border_trim"],
                width=2,
            )
            return

        if mode == "fit_side":
            fitted = ImageOps.fit(pilImg, (w, h), method=Image.Resampling.LANCZOS)
        else:
            fitted = self._build_tiled_image(pilImg, w, h, tileHorizOnly=True)

        if fitted is not None:
            photo = ImageTk.PhotoImage(fitted, master=self.canvas)
            self.imageRefs.append(photo)
            self.canvas.create_image(x, y, anchor="nw", image=photo)

    # ------------------------------------------------------------------
    # View 1: Clean Scrapbook Landing Page
    # ------------------------------------------------------------------
    def _draw_landing_view(self, innerX, innerY, innerW, innerH):
        cx = innerX + innerW / 2
        headerFamily = theme.FONTS["heading_family"]

        # 1. Measure DEWEY cutout letters
        desiredLetterH = theme.SETUP_FRAME["letter_height"]
        letterH = min(desiredLetterH, max(72, int(innerH * 0.24)))
        maxLettersW = max(300, innerW - 140)
        lettersLayout, totalLettersW, actualLetterH, letterGap = self._measure_dewey_letters(
            letterH, maxLettersW
        )

        # 2. Measure "LIBRARY MANAGEMENT SYSTEM" cutout letters
        subPhrase = "LIBRARY MANAGEMENT SYSTEM"
        desiredSubH = theme.SETUP_FRAME.get("sub_letter_height", 34)
        subGap = theme.SETUP_FRAME.get("sub_letter_gap", 4)
        wordGap = theme.SETUP_FRAME.get("sub_word_gap", 18)
        subLayout, totalSubW, actualSubH = self._measure_phrase_row(
            subPhrase,
            targetH=desiredSubH,
            maxWidth=max(320, innerW - 120),
            letterGap=subGap,
            wordGap=wordGap,
        )

        # 3. Roomier white torn-paper plaque wrapping DEWEY + subheading + By Resting Sox
        creditFontSize = 20 if innerW >= 700 else 16
        plaqueTopPad = 24
        gapTitleToSub = 18
        gapSubToCredit = 18
        creditHeight = creditFontSize + 8
        plaqueBottomPad = 28

        widestContent = max(totalLettersW, totalSubW)
        plaqueW = min(innerW - 36, max(500, int(widestContent + 112)))
        plaqueH = int(
            plaqueTopPad
            + actualLetterH
            + gapTitleToSub
            + actualSubH
            + gapSubToCredit
            + creditHeight
            + plaqueBottomPad
        )
        plaqueTop = max(innerY + 12, innerY + int(innerH * 0.04))
        plaqueCy = plaqueTop + plaqueH / 2
        plaqueBottom = plaqueTop + plaqueH

        self._draw_title_paper_backdrop(cx, plaqueCy, plaqueW, plaqueH)

        # Draw DEWEY cutout letters
        lettersCy = plaqueTop + plaqueTopPad + actualLetterH / 2
        self._draw_dewey_letters(cx, lettersCy, lettersLayout, totalLettersW, letterGap)

        # Draw LIBRARY MANAGEMENT SYSTEM cutout letters
        subCy = lettersCy + actualLetterH / 2 + gapTitleToSub + actualSubH / 2
        self._draw_phrase_row(cx, subCy, subLayout, totalSubW)

        # Credit line right below on the white paper (Courier)
        creditTop = subCy + actualSubH / 2 + gapSubToCredit
        self.canvas.create_text(
            cx,
            creditTop,
            text="By Resting Sox",
            font=(headerFamily, creditFontSize, "bold"),
            fill=theme.COLORS["title_paper_subtext"],
            anchor="n",
            justify="center",
        )

        # 4. Bottom-middle: larger white torn-paper prompts + greenish buttons
        remainingH = max(160, (innerY + innerH) - plaqueBottom)
        # Taller buttons (was ~44–56px)
        btnH = min(74, max(58, int(innerH * 0.11)))

        # Wider buttons (was ~220–260px)
        btnW = min(320, max(240, int(innerW * 0.88)))

        promptFontSize = 15 if innerW >= 700 else 12
        promptLineGap = int(promptFontSize * 0.65)
        estPromptH = int(promptFontSize * 5.8)
        promptPadX = 34 if innerW >= 700 else 22
        promptPadY = 20 if innerW >= 700 else 14
        gapAboveButton = 28

        btnCy = min(
            plaqueBottom + remainingH * 0.69,
            innerY + innerH - btnH / 2 - 16,
        )
        btnTop = btnCy - btnH / 2
        minPromptCy = plaqueBottom + estPromptH / 2 + 8
        promptCy = max(minPromptCy, btnTop - gapAboveButton - estPromptH / 2)

        colOffset = min(max(btnW * 0.68, innerW * 0.25), (innerW - btnW) / 2 - 20)
        leftX = cx - colOffset
        rightX = cx + colOffset

        def draw_snug_prompt(px, py, line1, line2):
            id1 = self.canvas.create_text(
                px,
                py,
                text=line1,
                font=(headerFamily, promptFontSize, "bold"),
                fill=theme.COLORS["title_paper_text"],
                anchor="s",
                justify="center",
            )
            id2 = self.canvas.create_text(
                px,
                py,
                text=line2,
                font=(headerFamily, promptFontSize, "bold"),
                fill=theme.COLORS["title_paper_text"],
                anchor="n",
                justify="center",
            )
            halfGap = promptLineGap / 2
            self.canvas.move(id1, 0, -halfGap)
            self.canvas.move(id2, 0, halfGap)

            b1 = self.canvas.bbox(id1)
            b2 = self.canvas.bbox(id2)
            if b1 and b2:
                bx1 = min(b1[0], b2[0])
                by1 = min(b1[1], b2[1])
                bx2 = max(b1[2], b2[2])
                by2 = max(b1[3], b2[3])
                pw = (bx2 - bx1) + promptPadX * 2
                ph = (by2 - by1) + promptPadY * 2
                self._draw_title_paper_backdrop((bx1 + bx2) / 2, (by1 + by2) / 2, pw, ph)
                self.canvas.tag_raise(id1)
                self.canvas.tag_raise(id2)

        # Left column
        draw_snug_prompt(leftX, promptCy, "New to Dewey??", "Make a fresh library")
        self._draw_green_button(
            cx=leftX,
            cy=btnCy,
            bw=btnW,
            bh=btnH,
            label="Fresh Library",
            tag="btn_fresh",
            command=lambda: self._switch_step("fresh"),
        )

        # Right column
        draw_snug_prompt(rightX, promptCy, "Just testing Dewey out??", "Try Demo Library")
        self._draw_green_button(
            cx=rightX,
            cy=btnCy,
            bw=btnW,
            bh=btnH,
            label="Demo Library",
            tag="btn_demo",
            command=lambda: self._switch_step("demo"),
        )

    def _draw_title_paper_backdrop(self, cx, cy, pw, ph):
        if self.rawTitlePaper is not None:
            resized = self.rawTitlePaper.resize((int(pw), int(ph)), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(resized, master=self.canvas)
            self.imageRefs.append(photo)
            self.canvas.create_image(cx, cy, anchor="center", image=photo)
            return

        # Built-in ragged white torn-paper polygon fallback until assets/title_paper.png is added
        x1, y1 = cx - pw / 2, cy - ph / 2
        x2, y2 = cx + pw / 2, cy + ph / 2
        pts = [
            x1 + 10, y1 + 4,
            x1 + pw * 0.14, y1,
            x1 + pw * 0.28, y1 + 5,
            x1 + pw * 0.44, y1 + 1,
            x1 + pw * 0.62, y1 + 4,
            x1 + pw * 0.80, y1,
            x2 - 8, y1 + 5,
            x2, y1 + ph * 0.24,
            x2 - 5, y1 + ph * 0.50,
            x2 + 2, y1 + ph * 0.76,
            x2 - 7, y2 - 4,
            x1 + pw * 0.84, y2 + 2,
            x1 + pw * 0.66, y2 - 4,
            x1 + pw * 0.48, y2 + 1,
            x1 + pw * 0.30, y2 - 4,
            x1 + pw * 0.14, y2 + 2,
            x1 + 6, y2 - 4,
            x1 - 2, y1 + ph * 0.72,
            x1 + 5, y1 + ph * 0.46,
            x1, y1 + ph * 0.20,
        ]
        shadowPts = [coord + (3 if idx % 2 == 0 else 4) for idx, coord in enumerate(pts)]
        self.canvas.create_polygon(shadowPts, fill=theme.COLORS["border_trim"], outline="")
        self.canvas.create_polygon(
            pts,
            fill=theme.COLORS["title_paper_fill"],
            outline=theme.COLORS["title_paper_border"],
            width=2,
        )

    def _measure_dewey_letters(self, targetH, maxWidth):
        gap = 14
        prepared = []
        totalW = 0
        fallbackColors = [
            ("#7A2828", "#F6EBD4"),
            ("#D8A642", "#261A12"),
            ("#2B2623", "#F4EAD4"),
            ("#325840", "#FAF3E2"),
            ("#231E1B", "#F2E6CC"),
        ]

        for idx, (_slot, char, pilImg) in enumerate(self.rawLetters):
            if pilImg is not None:
                scale = targetH / max(1, pilImg.height)
                tileW = max(32, int(pilImg.width * scale))
                prepared.append(("img", pilImg.resize((tileW, targetH), Image.Resampling.LANCZOS), tileW))
            else:
                tileW = int(targetH * 0.84)
                prepared.append(("tile", (char, fallbackColors[idx % len(fallbackColors)]), tileW))
            totalW += tileW

        totalW += gap * (len(prepared) - 1)
        actualH = targetH

        if totalW > maxWidth:
            shrink = maxWidth / totalW
            rescaled = []
            totalW = 0
            actualH = max(44, int(targetH * shrink))
            for kind, payload, tw in prepared:
                nw = max(26, int(tw * shrink))
                if kind == "img":
                    rescaled.append(("img", payload.resize((nw, actualH), Image.Resampling.LANCZOS), nw, actualH))
                else:
                    rescaled.append(("tile", payload, nw, actualH))
                totalW += nw
            gap = max(6, int(gap * shrink))
            totalW += gap * (len(rescaled) - 1)
            return rescaled, totalW, actualH, gap

        rescaled = [(kind, payload, tw, targetH) for kind, payload, tw in prepared]
        return rescaled, totalW, actualH, gap

    def _draw_dewey_letters(self, cx, cy, layoutItems, totalW, gap):
        curX = cx - totalW / 2
        for kind, payload, tw, th in layoutItems:
            letterCx = curX + tw / 2
            if kind == "img":
                photo = ImageTk.PhotoImage(payload, master=self.canvas)
                self.imageRefs.append(photo)
                self.canvas.create_image(letterCx, cy, anchor="center", image=photo)
            else:
                char, (bgHex, fgHex) = payload
                x1, y1 = curX, cy - th / 2
                x2, y2 = curX + tw, cy + th / 2
                self.canvas.create_rectangle(
                    x1 + 3, y1 + 4, x2 + 3, y2 + 4,
                    fill=theme.COLORS["border_trim"], outline=""
                )
                self.canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill=bgHex, outline="#FAF3E2", width=2
                )
                self.canvas.create_text(
                    letterCx,
                    cy,
                    text=char,
                    font=(theme.FONTS["title_family"], int(th * 0.56), "bold"),
                    fill=fgHex,
                )
            curX += tw + gap

    def _draw_green_button(self, cx, cy, bw, bh, label, tag, command):
        fontFamily = theme.FONTS["body_family"]
        fontSize = max(14, int(bh * 0.28))
        isDarkBg = getattr(theme, "ACTIVE_WALLPAPER", "light_brown") == "dark_green"
        normalFill = "#275A3D" if isDarkBg else "#245238"
        hoverFill = "#33734F"
        outlineColor = "#E6D8BC" if isDarkBg else "#132E1F"
        textColor = "#FAF4E8"

        x1, y1 = cx - bw / 2, cy - bh / 2
        x2, y2 = cx + bw / 2, cy + bh / 2

        # Soft drop shadow
        self._create_rounded_rect(
            x1 + 2, y1 + 4, x2 + 2, y2 + 4,
            radius=14,
            fill="#0D1C14",
            outline="",
        )

        # Rounded greenish button body
        btnShape = self._create_rounded_rect(
            x1, y1, x2, y2,
            radius=14,
            fill=normalFill,
            outline=outlineColor,
            width=2,
            tags=(tag,),
        )
        self.canvas.create_text(
            cx,
            cy,
            text=label,
            font=(fontFamily, fontSize, "bold"),
            fill=textColor,
            tags=(tag,),
        )

        self.canvas.tag_bind(
            tag,
            "<Enter>",
            lambda _e, sid=btnShape: (
                self.canvas.itemconfigure(sid, fill=hoverFill),
                self.canvas.configure(cursor="hand2"),
            ),
        )
        self.canvas.tag_bind(
            tag,
            "<Leave>",
            lambda _e, sid=btnShape: (
                self.canvas.itemconfigure(sid, fill=normalFill),
                self.canvas.configure(cursor=""),
            ),
        )
        self.canvas.tag_bind(tag, "<Button-1>", lambda _e: command())

    # ------------------------------------------------------------------
    # View 2: Fresh Library Setup Form (Same Border & Wallpaper, Bigger)
    # ------------------------------------------------------------------
    def _draw_fresh_library_view(self, innerX, innerY, innerW, innerH):
        cx = innerX + innerW / 2
        cy = innerY + innerH / 2
        cardW = min(innerW - 24, max(540, min(920, int(innerW * 0.90))))
        cardH = min(innerH - 22, max(400, min(650, int(innerH * 0.90))))

        card = ctk.CTkFrame(
            self.canvas,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border_frame"],
            border_width=2,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.activeOverlayWidget = card
        self.canvas.create_window(cx, cy, window=card, width=cardW, height=cardH)

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=26, pady=(20, 8))

        make_button(
            header,
            "← Back",
            lambda: self._switch_step("landing"),
            variant="outline",
            width=96,
            height=36,
        ).pack(side="left")

        ctk.CTkLabel(
            header,
            text="Set Up a Fresh Library",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack(side="left", padx=(16, 0))

        scrollForm = ctk.CTkScrollableFrame(card, fg_color=theme.COLORS["bg_surface"])
        scrollForm.pack(fill="both", expand=True, padx=18, pady=(4, 18))

        ctk.CTkLabel(
            scrollForm,
            text="Configure your rules and create your Head Librarian (LIB001) account. Everything can be changed later in Settings.",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=cardW - 90,
        ).pack(fill="x", padx=10, pady=(0, 14))

        form = ctk.CTkFrame(scrollForm, fg_color="transparent")
        form.pack(fill="x", padx=10)
        form.grid_columnconfigure((0, 1), weight=1)

        self.libNameEntry = self._add_labeled_entry(
            form, "Library Name", "e.g. Oakwood Community Library", row=0, col=0
        )

        currFrame = ctk.CTkFrame(form, fg_color="transparent")
        currFrame.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=(0, 12))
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
            height=38,
            corner_radius=theme.LAYOUT["corner_radius"],
            fg_color=theme.COLORS["bg_subtle"],
            button_color=theme.COLORS["secondary"],
            button_hover_color=theme.COLORS["secondary_hover"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("body"),
        )
        self.currencyMenu.set("$")
        self.currencyMenu.pack(fill="x", pady=(4, 0))

        self.loanDaysEntry = self._add_labeled_entry(
            form, "Loan Window (Days)", "14", row=1, col=0, defaultValue="14"
        )
        self.borrowLimitEntry = self._add_labeled_entry(
            form, "Max Books Per Member", "3", row=1, col=1, defaultValue="3"
        )
        self.fineEntry = self._add_labeled_entry(
            form, "Daily Late Fine", "0.50", row=2, col=0, defaultValue="0.50"
        )
        self.idleEntry = self._add_labeled_entry(
            form, "Kiosk Auto-Logout (Seconds)", "60", row=2, col=1, defaultValue="60"
        )

        ctk.CTkFrame(form, height=1, fg_color=theme.COLORS["border"]).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=(8, 14)
        )

        self.ownerNameEntry = self._add_labeled_entry(
            form, "Head Librarian Name", "e.g. Alex Rivera", row=4, col=0, colSpan=2
        )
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
            wraplength=cardW - 90,
            anchor="w",
        )
        self.errorLabel.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(4, 10))

        make_button(
            form,
            "Create Library & Open Desk",
            self.handle_create_library,
            variant="primary",
            height=44,
        ).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(2, 10))

    # ------------------------------------------------------------------
    # View 3: Demo Library Confirmation Box (Same Border & Wallpaper, Bigger)
    # ------------------------------------------------------------------
    def _draw_demo_view(self, innerX, innerY, innerW, innerH):
        cx = innerX + innerW / 2
        cy = innerY + innerH / 2
        cardW = min(innerW - 28, max(500, min(760, int(innerW * 0.80))))
        cardH = min(innerH - 28, max(370, min(520, int(innerH * 0.80))))

        card = ctk.CTkFrame(
            self.canvas,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border_frame"],
            border_width=2,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.activeOverlayWidget = card
        self.canvas.create_window(cx, cy, window=card, width=cardW, height=cardH)

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=32, pady=24)

        ctk.CTkLabel(
            body,
            text="  DEMO LIBRARY PREVIEW  ",
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["secondary"],
            text_color=theme.COLORS["secondary_text"],
            corner_radius=999,
            height=28,
        ).pack(pady=(6, 10))

        ctk.CTkLabel(
            body,
            text="Ready to Explore Dewey?",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack(pady=(0, 8))

        ctk.CTkLabel(
            body,
            text="This loads a ready-to-test sample library on this machine with zero manual setup.",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            wraplength=cardW - 88,
            justify="center",
        ).pack(pady=(0, 18))

        detailsBox = ctk.CTkFrame(
            body,
            fg_color=theme.COLORS["bg_subtle"],
            border_color=theme.COLORS["border"],
            border_width=1,
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        detailsBox.pack(fill="both", expand=True, pady=(0, 20))

        demoNotes = (
            "What's inside the Demo Library:\n\n"
            "•  12 pre-cataloged books (including duplicate copy badges)\n"
            "•  1 active loan, 1 overdue loan, and 1 active reservation hold\n"
            "•  Librarian Account:   LIB001   |   Password:  admin123\n"
            "•  Member Account:      MEM001   |   Password:  member123\n"
            "•  Overdue Member:      MEM002   |   Password:  member123"
        )
        ctk.CTkLabel(
            detailsBox,
            text=demoNotes,
            font=theme.get_font("body", "bold"),
            text_color=theme.COLORS["text_main"],
            justify="left",
            anchor="w",
            wraplength=cardW - 110,
        ).pack(fill="both", expand=True, padx=22, pady=18)

        btnRow = ctk.CTkFrame(body, fg_color="transparent")
        btnRow.pack(fill="x", side="bottom")

        make_button(
            btnRow,
            "← Back",
            lambda: self._switch_step("landing"),
            variant="outline",
            width=120,
            height=44,
        ).pack(side="left")

        make_button(
            btnRow,
            "Continue to Demo Library →",
            self.handle_launch_demo,
            variant="primary",
            height=44,
        ).pack(side="right", fill="x", expand=True, padx=(12, 0))

    # ------------------------------------------------------------------
    # Form Field & Submission Helpers
    # ------------------------------------------------------------------
    def _add_labeled_entry(
        self, parent, labelText, placeholder, row, col, colSpan=1, defaultValue="", show=""
    ):
        padX = (0, 10) if col == 0 and colSpan == 1 else ((10, 0) if col == 1 else (0, 0))
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=col, columnspan=colSpan, sticky="ew", padx=padX, pady=(0, 12))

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
            height=38,
            corner_radius=theme.LAYOUT["corner_radius"],
            border_color=theme.COLORS["border"],
            fg_color=theme.COLORS["bg_subtle"],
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