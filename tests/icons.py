"""Optional source for rebuilding the bundled icons with Pillow."""
from PIL import Image, ImageDraw

for size in (16, 32, 128):
    image = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(image)
    for points in [[(28, 85), (217, 85)], [(177, 45), (217, 85), (177, 125)]]:
        draw.line(points, fill="#737980", width=26, joint="curve")
    image.alpha_composite(image.rotate(180))
    image.resize((size, size), Image.Resampling.LANCZOS).save(f"{size}.png")
