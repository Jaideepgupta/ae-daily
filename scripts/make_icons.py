"""Draw the AE Daily app icons (PWA + iOS) into web/icons/. Same design as drawIcon() in app.js."""
import pathlib
from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).resolve().parent.parent / "web" / "icons"
FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"


def draw(size, pad=0.0, rounded=True):
    s = 1024
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0) if rounded else (20, 21, 23, 255))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, s - 1, s - 1], radius=220, fill=(20, 21, 23, 255))
    inner = s * (1 - 2 * pad)
    o = s * pad
    k = inner / 1024
    font = ImageFont.truetype(FONT, int(300 * k))
    d.text((o + 512 * k, o + 330 * k), "AE", font=font, fill=(236, 237, 239, 255), anchor="mm")
    for i in range(5):
        h = 300 if i == 2 else 130
        x = o + (192 + i * 160) * k
        color = (255, 79, 0, 255) if i == 2 else (154, 158, 166, 255) if i < 2 else (58, 61, 66, 255)
        d.rounded_rectangle([x - 52 * k, o + (840 - h) * k, x + 52 * k, o + 840 * k], radius=int(14 * k), fill=color)
    return img.resize((size, size), Image.LANCZOS)


OUT.mkdir(parents=True, exist_ok=True)
draw(192).save(OUT / "icon-192.png")
draw(512).save(OUT / "icon-512.png")
draw(512, pad=0.1, rounded=False).save(OUT / "maskable-512.png")
draw(180, rounded=False).save(OUT / "apple-touch-icon.png")
print("icons written to", OUT)
