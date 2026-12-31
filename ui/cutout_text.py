import os
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageTk
import theme


FALLBACK_PALETTE = [
    ("#7A2828", "#F6EBD4"),
    ("#D8A642", "#261A12"),
    ("#2B2623", "#F4EAD4"),
    ("#325840", "#FAF3E2"),
    ("#4E6E81", "#FAF3E2"),
    ("#8A5A44", "#F6EBD4"),
]

_LETTER_CACHE = {}
_FONT_CACHE = {}


def _strip_white_corners(img, threshold=28, minBrightness=235):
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


def _load_letter_png(ch, occurrence):
    if not ch.isalnum():
        return None

    path = None
    if occurrence <= 2:
        path = theme.get_letter_image_path(f"{ch}{occurrence}")
    if not path:
        path = theme.get_letter_image_path(ch)
    if not path:
        return None

    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return None

    cacheKey = (path, mtime)
    if cacheKey not in _LETTER_CACHE:
        try:
            raw = Image.open(path).convert("RGBA")
            _LETTER_CACHE[cacheKey] = _strip_white_corners(raw)
        except Exception:
            return None
    return _LETTER_CACHE[cacheKey]


def _load_fallback_font(pixelSize):
    if pixelSize in _FONT_CACHE:
        return _FONT_CACHE[pixelSize]

    candidates = []
    fontsDir = os.path.join(theme.get_app_dir(), "assets", "fonts")
    if os.path.isdir(fontsDir):
        for rootDir, _dirs, files in os.walk(fontsDir):
            for name in sorted(files):
                low = name.lower()
                if low.endswith((".ttf", ".otf")) and "variablefont" not in low:
                    fullPath = os.path.join(rootDir, name)
                    if "bold" in low:
                        candidates.insert(0, fullPath)
                    else:
                        candidates.append(fullPath)

    candidates.extend([
        r"C:\Windows\Fonts\georgiab.ttf",
        r"C:\Windows\Fonts\courbd.ttf",
        r"C:\Windows\Fonts\timesbd.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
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

    _FONT_CACHE[pixelSize] = fontObj
    return fontObj


def _make_fallback_tile(ch, targetH, bgHex, fgHex, tiltDeg=0.0):
    tileW = max(16, int(targetH * 0.78))
    pad = max(4, targetH // 6)
    canvas = Image.new("RGBA", (tileW + pad * 2, targetH + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    x1, y1 = pad, pad
    x2, y2 = pad + tileW, pad + targetH
    sh = max(2, targetH // 18)

    draw.rectangle([x1 + sh, y1 + sh, x2 + sh, y2 + sh], fill=(15, 33, 23, 120))
    draw.rectangle([x1, y1, x2, y2], fill=bgHex, outline="#FAF3E2", width=max(1, targetH // 28))

    font = _load_fallback_font(max(12, int(targetH * 0.62)))
    bbox = draw.textbbox((0, 0), ch, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = x1 + (tileW - tw) / 2 - bbox[0]
    ty = y1 + (targetH - th) / 2 - bbox[1]
    draw.text((tx, ty), ch, font=font, fill=fgHex)

    if abs(tiltDeg) > 0.1:
        canvas = canvas.rotate(tiltDeg, resample=Image.Resampling.BICUBIC, expand=True)

    croppedBox = canvas.getbbox()
    return canvas.crop(croppedBox) if croppedBox else canvas


def build_cutout_pil_image(
    text,
    letterHeight=30,
    letterGap=3,
    wordGap=14,
    maxWidth=None,
    tiltFallbacks=True,
    renderScale=2,
):
    cleanText = " ".join((text or "").upper().split())
    if not cleanText:
        blank = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
        return blank, 1, 1

    targetH = letterHeight * renderScale
    gapPx = letterGap * renderScale
    wordGapPx = wordGap * renderScale
    tiltAngles = (-2.4, 1.8, -1.2, 2.2, 0.9, -1.9)

    items = []
    seenCounts = {}
    colorIdx = 0
    totalW = 0
    maxItemH = targetH

    for idx, ch in enumerate(cleanText):
        if ch == " ":
            items.append(("space", None, wordGapPx, 0))
            totalW += wordGapPx
            continue

        seenCounts[ch] = seenCounts.get(ch, 0) + 1
        pilImg = _load_letter_png(ch, seenCounts[ch])

        if pilImg is not None:
            ratio = targetH / max(1, pilImg.height)
            tileW = max(12, int(pilImg.width * ratio))
            tile = pilImg.resize((tileW, targetH), Image.Resampling.LANCZOS)
        else:
            bgHex, fgHex = FALLBACK_PALETTE[colorIdx % len(FALLBACK_PALETTE)]
            tilt = tiltAngles[colorIdx % len(tiltAngles)] if tiltFallbacks else 0.0
            tile = _make_fallback_tile(ch, targetH, bgHex, fgHex, tiltDeg=tilt)
            colorIdx += 1

        # Subtle vertical scrapbook jitter (+/- 1px logical)
        jitterY = ((idx % 3) - 1) * renderScale
        items.append(("tile", tile, tile.width, jitterY))
        totalW += tile.width
        maxItemH = max(maxItemH, tile.height + abs(jitterY) * 2)

        if idx + 1 < len(cleanText) and cleanText[idx + 1] != " ":
            items.append(("gap", None, gapPx, 0))
            totalW += gapPx

    padX = 4 * renderScale
    padY = 3 * renderScale
    canvasW = totalW + padX * 2
    canvasH = maxItemH + padY * 2

    composite = Image.new("RGBA", (canvasW, canvasH), (0, 0, 0, 0))
    curX = padX
    centerY = canvasH / 2

    for kind, tile, widthPx, jitterY in items:
        if kind in ("space", "gap"):
            curX += widthPx
            continue
        pasteY = max(0, int(centerY - tile.height / 2 + jitterY))
        composite.alpha_composite(tile, (curX, pasteY))
        curX += widthPx

    logicalW = max(1, int(round(canvasW / renderScale)))
    logicalH = max(1, int(round(canvasH / renderScale)))

    if maxWidth and logicalW > maxWidth:
        shrink = maxWidth / logicalW
        logicalW = max(1, int(round(logicalW * shrink)))
        logicalH = max(1, int(round(logicalH * shrink)))

    return composite, logicalW, logicalH


def build_cutout_ctk_image(
    text,
    letterHeight=30,
    letterGap=3,
    wordGap=14,
    maxWidth=None,
    tiltFallbacks=True,
    renderScale=2,
):
    composite, logicalW, logicalH = build_cutout_pil_image(
        text=text,
        letterHeight=letterHeight,
        letterGap=letterGap,
        wordGap=wordGap,
        maxWidth=maxWidth,
        tiltFallbacks=tiltFallbacks,
        renderScale=renderScale,
    )
    return ctk.CTkImage(
        light_image=composite,
        dark_image=composite,
        size=(logicalW, logicalH),
    )


class CutoutTitleLabel(ctk.CTkLabel):
    def __init__(
        self,
        parent,
        text,
        letterHeight=30,
        letterGap=3,
        wordGap=14,
        maxWidth=470,
        tiltFallbacks=True,
        **kwargs,
    ):
        self._basePil, self._logicalW, self._logicalH = build_cutout_pil_image(
            text=text,
            letterHeight=letterHeight,
            letterGap=letterGap,
            wordGap=wordGap,
            maxWidth=maxWidth,
            tiltFallbacks=tiltFallbacks,
        )
        self._boundPhoto = None
        self._scaledSize = None
        super().__init__(
            parent,
            text="",
            image=None,
            fg_color="transparent",
            **kwargs,
        )
        self._update_image()

    def _update_image(self):
        if not hasattr(self, "_label"):
            return
        if not hasattr(self, "_basePil") or self._basePil is None:
            super()._update_image()
            return

        scaling = self._get_widget_scaling()
        targetW = max(1, int(round(self._logicalW * scaling)))
        targetH = max(1, int(round(self._logicalH * scaling)))
        newSize = (targetW, targetH)

        if self._boundPhoto is None or self._scaledSize != newSize:
            resized = self._basePil.resize(newSize, Image.Resampling.LANCZOS)
            self._boundPhoto = ImageTk.PhotoImage(resized, master=self._label)
            self._scaledSize = newSize

        self._label.configure(image=self._boundPhoto)


class CutoutTitleLabel(ctk.CTkLabel):
    def __init__(
        self,
        parent,
        text,
        letterHeight=30,
        letterGap=3,
        wordGap=14,
        maxWidth=470,
        tiltFallbacks=True,
        **kwargs,
    ):
        self._cutoutImage = build_cutout_ctk_image(
            text=text,
            letterHeight=letterHeight,
            letterGap=letterGap,
            wordGap=wordGap,
            maxWidth=maxWidth,
            tiltFallbacks=tiltFallbacks,
        )
        super().__init__(
            parent,
            text="",
            image=self._cutoutImage,
            fg_color="transparent",
            **kwargs,
        )