"""Rebuild artwork offline using Pillow 13 and Inter Regular/Bold."""
from pathlib import Path
from hashlib import sha256
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / 'store-assets'
SYMBOL = ROOT / 'art/Devin_Symbol.png'
assert sha256(SYMBOL.read_bytes()).hexdigest() == '1e604411b3a09935e3c778f5f34e5e646fde2c200b877387ad99b00ca5f81da5'
GRAY = '#808080'
SIZES = (16, 24, 32, 48)
BRANCH = Image.open(ROOT / 'art/branch-masks.png')


def mark(kind, size):
    if kind == 'github':
        # Preserve the approved optical masks at native sizes. Derive 48 from 64.
        offsets = {16: 0, 24: 16, 32: 40, 64: 72}
        n = size if size in offsets else 64
        x = offsets[n]
        glyph = BRANCH.crop((x, 0, x+n, n))
        return glyph.resize((size, size), Image.Resampling.LANCZOS)
    if kind == 'devin':
        mask = Image.open(SYMBOL).getchannel('A')
        limit = 194
    else:
        mask = Image.new('L', (256, 256))
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle((32, 32, 224, 224), 40, 255)
        draw.rounded_rectangle((43, 43, 119, 213), 27, 0)
        for points, color in [([(66, 102), (95, 128), (66, 154)], 255),
                              ([(185, 102), (156, 128), (185, 154)], 0)]:
            draw.line(points, color, 18)
            for x, y in points:
                draw.ellipse((x-9, y-9, x+9, y+9), color)
        limit = 192
    mask = mask.crop(mask.getbbox())
    mask.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    alpha = Image.new('L', (256, 256))
    alpha.paste(mask, ((256-mask.width)//2, (256-mask.height)//2))
    im = Image.new('RGBA', alpha.size, GRAY)
    im.putalpha(alpha)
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
    im = Image.new('RGB', (w, h), '#F7F7F7')
    glyph = mark('', icon)
    im.paste(glyph, ((w-icon)//2, int(h*.13)), glyph)
    label(im, w//2, h*.63, 'PR Toggle', title, '#202020', True)
    label(im, w//2, h*.81, 'GitHub  ↔  Devin Review', subtitle, '#565656')
    im.save(STORE / f'{stem}-promo-{w}x{h}.png')

preview = Image.new('RGB', (960, 416), '#F8F8F8')
draw = ImageDraw.Draw(preview)
label(preview, 480, 42, 'PR Toggle', 30, '#222222', True)
for i, (kind, title, caption) in enumerate([
        ('', 'Default', 'Other pages'), ('devin', 'To Devin', 'GitHub PRs and lists'),
        ('github', 'To GitHub', 'Devin reviews')]):
    x = 172 + 308*i
    draw.rounded_rectangle((x-144, 82, x+144, 386), 18, fill='white', outline='#E3E3E3')
    glyph = mark(kind, 64)
    preview.paste(glyph, (x-32, 92), glyph)
    label(preview, x, 180, title, 20, '#222222', True)
    label(preview, x, 206, caption, 15, '#626262')
    for y, bg in [(259, '#F1F1F1'), (322, '#212121')]:
        draw.rounded_rectangle((x-120, y-29, x+120, y+29), 10, fill=bg)
        for dx, size in zip((-90, -34, 23, 83), SIZES):
            glyph = mark(kind, size)
            preview.paste(glyph, (x+dx-size//2, y-size//2), glyph)
            label(preview, x+dx, 367, str(size), 12, '#565656')
preview.save(ROOT / 'art/toolbar-preview.png')
