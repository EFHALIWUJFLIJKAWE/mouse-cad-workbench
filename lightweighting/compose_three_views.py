from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont


WORK = Path("work")
OUT = Path("outputs/VY1PRO-3395-SKELETON-THREE-VIEWS.png")
FONT = Path("C:/Windows/Fonts/msyh.ttc")
BOLD = FONT.with_name("msyhbd.ttc")


def silhouette(name, width_mm, height_mm, pixel_scale):
    with Image.open(WORK / f"orthographic-{name}.png") as capture:
        capture = capture.convert("RGB")
    background = capture.getpixel((0, 0))
    difference = ImageChops.difference(capture, Image.new("RGB", capture.size, background)).convert("L")
    bounds = difference.point(lambda value: 255 if value > 15 else 0).getbbox()
    assert bounds
    crop = capture.crop(bounds)
    assert abs(crop.width / crop.height - width_mm / height_mm) < .2
    width = round(width_mm * pixel_scale)
    height = round(crop.height * width / crop.width)
    return crop.resize((width, height), Image.Resampling.LANCZOS), background


scale = 8
length, width, height = 112.71399689, 60.60877991, 9.66872978
top, bg = silhouette("top", length, width, scale)
front, front_bg = silhouette("front", length, height, scale)
right, right_bg = silhouette("right", width, height, scale)
assert bg == front_bg == right_bg
assert abs(top.height - right.width) < 6 and abs(front.height - right.height) < 4

left_x, top_y, lower_y = 68, 164, 752
right_x = left_x + front.width + 90
canvas = Image.new("RGB", (right_x + right.width + 68, 883), bg)
draw = ImageDraw.Draw(canvas)
draw.text((left_x, 36), "VY1 Pro 3395 骨架底壳三视图", fill="#19293d", font=ImageFont.truetype(BOLD, 37))
draw.line((left_x, 101, canvas.width-left_x, 101), fill="#c8d4e1", width=2)
label = ImageFont.truetype(FONT, 25)
for image, x0, y0, name in [
    (top, left_x, top_y, "俯视图"),
    (front, left_x, lower_y, "主视图"),
    (right, right_x, lower_y, "右视图"),
]:
    draw.text((x0+image.width/2, y0-17), name, anchor="mb", font=label, fill="#304965")
    canvas.paste(image, (x0, y0))

canvas.save(OUT, optimize=True)
with Image.open(OUT) as verified:
    verified.verify()
print(OUT, canvas.size, [(p.width, p.height) for p in (top,front,right)])
