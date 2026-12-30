"""Rebuild artwork offline using Pillow 13 and Inter Regular/Bold."""
from pathlib import Path
from hashlib import sha256
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / 'store-assets'
SYMBOL = ROOT / 'art/Devin_Symbol.png'
assert sha256(SYMBOL.read_bytes()).hexdigest() == '1e604411b3a09935e3c778f5f34e5e646fde2c200b877387ad99b00ca5f81da5'
NAVY, MINT, WHITE, LILAC = '#132036', '#65F4CF', '#F6FAFF', '#B5A8FF'
SIZES = (16, 24, 32, 48)


def mark(kind, size):
    # Draw in a 160-unit square. Supersampling keeps diagonals smooth at 16px.
    im = Image.new('RGBA', (160, 160))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 159, 159), radius=41,
                        fill=MINT if kind == 'devin' else NAVY,
                        outline='#33847D' if kind == 'devin' else '#617494', width=5)

    def dot(x, y, r, color):
        d.ellipse((x-r, y-r, x+r-1, y+r-1), color)

    if kind == 'devin':
        symbol = Image.open(SYMBOL).convert('RGBA')
        symbol.thumbnail((116, 116), Image.Resampling.LANCZOS)
        im.alpha_composite(symbol, ((160-symbol.width)//2, (160-symbol.height)//2))
    elif kind == 'github':
        d.line([(48, 40), (48, 119)], WHITE, 17)
        d.line([(48, 110), (61, 92), (102, 78), (111, 67), (111, 44)], WHITE, 16, 'curve')
        for x, y, color in [(48, 40, WHITE), (48, 119, WHITE), (111, 44, LILAC)]:
            dot(x, y, 23, color)
            dot(x, y, 8, NAVY)
    else:
        for flip, color in [(False, MINT), (True, WHITE)]:
            def pt(x, y):
                return (159-x, 159-y) if flip else (x, y)
            d.line([pt(37, 55), pt(126, 55)], color, 17)
            d.line([pt(100, 29), pt(126, 55), pt(100, 81)], color, 17, 'curve')
            dot(*pt(37, 55), 16, color)
            for x, y in [(100, 29), (126, 55), (100, 81)]:
                dot(*pt(x, y), 9, color)
    return im.resize((size, size), Image.Resampling.LANCZOS)


for prefix in ('', 'devin-', 'github-'):
    for n in SIZES:
        mark(prefix.rstrip('-'), n).save(ROOT / f'{prefix}{n}.png')
app = Image.new('RGBA', (128, 128))
app.alpha_composite(mark('', 96), (16, 16))
for target in (ROOT / '128.png', STORE / 'store-icon-128x128.png'):
    app.save(target)


def label(image, x, y, text, size, color, bold=False):
    name = 'Inter_700Bold.ttf' if bold else 'Inter_400Regular.ttf'
    font = ImageFont.truetype(name, size)
    ImageDraw.Draw(image).text((x, y), text, font=font, fill=color, anchor='mm')


for w, h, stem, icon, title, subtitle in [
        (440, 280, 'small', 102, 36, 18), (1400, 560, 'marquee', 200, 84, 39)]:
    im = Image.new('RGB', (w, h), '#0C1425')
    glyph = mark('', icon)
    im.paste(glyph, ((w-icon)//2, int(h*.13)), glyph)
    label(im, w//2, h*.63, 'PR Toggle', title, WHITE, True)
    label(im, w//2, h*.81, 'GitHub  ↔  Devin Review', subtitle, MINT)
    im.save(STORE / f'{stem}-promo-{w}x{h}.png')

preview = Image.new('RGB', (900, 384), '#F2F5FA')
draw = ImageDraw.Draw(preview)
label(preview, 450, 42, 'PR Toggle', 30, NAVY, True)
for i, (kind, title, caption) in enumerate([
        ('', 'Default', 'Other pages'), ('devin', 'To Devin', 'GitHub PRs and lists'),
        ('github', 'To GitHub', 'Devin review pages')]):
    x = 166 + 284*i
    draw.rounded_rectangle((x-134, 85, x+134, 352), 24, fill='white')
    glyph = mark(kind, 88)
    preview.paste(glyph, (x-44, 109), glyph)
    label(preview, x, 223, title, 21, NAVY, True)
    label(preview, x, 251, caption, 16, '#4F5F77')
    for dx, bg in [(-56, '#EBEFF6'), (56, '#252A34')]:
        draw.rounded_rectangle((x+dx-51, 278, x+dx+51, 332), 14, fill=bg)
        for off, size in [(-23, 16), (15, 32)]:
            glyph = mark(kind, size)
            preview.paste(glyph, (x+dx+off-size//2, 305-size//2), glyph)
preview.save(ROOT / 'art/toolbar-preview.png')
