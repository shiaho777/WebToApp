import hashlib
import io
import re
import unicodedata
from functools import lru_cache

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps


_FONTS = (
    ("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", 0),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
    ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 0),
    ("arialbd.ttf", 0),
    ("/opt/webtoapp/fonts/NotoSansCJKsc-Bold.otf", 0),
    ("/usr/share/fonts/google-noto-cjk/NotoSansCJKsc-Bold.otf", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 2),
    ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
    ("msyhbd.ttc", 0),
)


@lru_cache(maxsize=1)
def _fonts():
    faces = []
    for path, index in _FONTS:
        try:
            faces.append(ImageFont.truetype(path, 384, index=index, layout_engine=ImageFont.Layout.BASIC))
        except OSError:
            continue
    faces.append(ImageFont.load_default(size=384))
    return [(face, bytes(face.getmask("\uffff"))) for face in faces]


def _monogram(name, seed):
    initial = next((c.upper()[0] for c in name if c.isalnum()), "")
    if initial:
        for font, missing in _fonts():
            glyph = font.getmask(initial, mode="L")
            if glyph.getbbox() and bytes(glyph) != missing:
                mask = Image.frombytes("L", glyph.size, bytes(glyph))
                return ImageOps.contain(mask.crop(mask.getbbox()), (282, 268), Image.Resampling.LANCZOS)
    mask = Image.new("L", (512, 512))
    draw = ImageDraw.Draw(mask)
    for i in range(4):
        x, y = (i % 2) * 276, (i // 2) * 276
        inset = 36 if i == seed[0] % 4 else 0
        draw.rounded_rectangle((x + inset, y + inset, x + 235 - inset, y + 235 - inset),
                               82 if inset else 56, fill=255)
    return mask.resize((248, 248), Image.Resampling.LANCZOS)


def generate_app_icon(name, color):
    name = unicodedata.normalize("NFC", str(name or "").strip())
    seed = hashlib.sha256(name.encode("utf-8")).digest()
    base = ImageColor.getrgb(color if re.fullmatch(r"#[0-9a-fA-F]{6}", str(color)) else "#7c3aed")
    dark_ink = sum(w * v for w, v in zip((0.299, 0.587, 0.114), base)) > 160
    highlight = tuple(round(v + (255 - v) * (0.16 + seed[1] / 1900)) for v in base)
    shadow = tuple(round(v * (0.72 + seed[2] / 2300)) for v in base)
    gradient = Image.linear_gradient("L").resize((768, 768)).rotate(24 + seed[3] % 35)
    canvas = ImageOps.colorize(gradient.crop((128, 128, 640, 640)), highlight, shadow, mid=base)
    draw = ImageDraw.Draw(canvas, "RGBA")
    offset = seed[4] - 128
    draw.ellipse((-330 + offset, 360, 720 + offset, 1100), fill=(255, 255, 255, 20))
    draw.ellipse((-540 - offset, -760, 680 - offset, 150), fill=(255, 255, 255, 22))
    mask = _monogram(name, seed)
    x, y = (512 - mask.width) // 2, (512 - mask.height) // 2
    ink = (22, 22, 27) if dark_ink else (255, 255, 255)
    canvas.paste(ink, (x, y, x + mask.width, y + mask.height), mask)
    output = io.BytesIO()
    canvas.save(output, format="PNG")
    return output.getvalue()
