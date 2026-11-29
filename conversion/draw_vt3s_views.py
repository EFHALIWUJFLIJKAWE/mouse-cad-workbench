from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from convert_vt3s import read_obj


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
WORK = ROOT / 'work'
SCALE = 4.8
SUPERSAMPLE = 2
BACKGROUND = (249, 250, 252)


def aligned_mesh():
    vertices, faces = read_obj(ROOT / 'inputs' / 'vt3s' / '0814-3.obj')
    triangles = vertices[faces]
    areas = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(areas, axis=1)
    bottom_normal = np.array([-.059, -.846, -.530])
    bottom_normal /= np.linalg.norm(bottom_normal)
    base_faces = areas @ bottom_normal > .9992 * lengths
    up = -areas[base_faces].sum(axis=0)
    up /= np.linalg.norm(up)
    planar = vertices - (vertices @ up)[:, None] * up
    _, axes = np.linalg.eigh(np.cov(planar.T))
    length = axes[:, -1]
    if length[0] > 0:
        length = -length
    if '--reverse' in sys.argv:
        length = -length
    width = np.cross(length, up)
    frame = np.column_stack([width, length, up])
    np.testing.assert_allclose(frame.T @ frame, np.eye(3), atol=1e-6)
    points = vertices @ frame
    points -= (points.min(axis=0) + points.max(axis=0)) / 2

    normals = np.zeros_like(vertices, dtype=np.float64)
    for corner in range(3):
        np.add.at(normals, faces[:, corner], areas)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    np.divide(normals, lengths, out=normals, where=lengths > 0)
    print('Triangle count:', len(faces), 'aligned extents:', np.round(np.ptp(points, axis=0), 3))
    return points, normals @ frame, faces


def write_projection(name, points, normals, faces, dimensions, axes):
    frame = np.eye(3)[:, np.abs(axes) - 1] * np.sign(axes)
    camera = points @ frame
    camera_normals = normals @ frame
    width, height = dimensions
    key = np.array([-.37, .50, .783])
    fill = np.array([.67, .20, .715])
    intensity = 67 + 132 * np.maximum(camera_normals @ key, 0)
    intensity += 24 * np.maximum(camera_normals @ fill, 0)
    coordinates = np.column_stack([
        (width / 2 + camera[:, 0] * SCALE) * SUPERSAMPLE,
        (height / 2 - camera[:, 1] * SCALE) * SUPERSAMPLE,
        camera[:, 2], intensity,
    ])
    with (WORK / f'{name}.mesh').open('wb') as file:
        file.write(struct.pack('<ii', len(points), len(faces)))
        coordinates.astype('<f4').tofile(file)
        faces.astype('<i4', copy=False).tofile(file)


def render_images(views):
    source = SCRIPT_DIR / 'OrthographicRaster.cs'

    def quote(path):
        return "'" + str(path).replace("'", "''") + "'"

    command = f"Add-Type -LiteralPath {quote(source)}\n"
    for name, width, height, *_ in views:
        command += (f"[OrthographicRaster]::Draw({quote(WORK / (name + '.mesh'))}, "
                    f"{quote(WORK / (name + '.raster'))}, {width * SUPERSAMPLE}, {height * SUPERSAMPLE})\n")
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command], check=True)
    for name, width, height, x, y, label, _ in views:
        raster = np.fromfile(WORK / f'{name}.raster', dtype=np.uint8)
        light, mask = raster.reshape(2, height * SUPERSAMPLE, width * SUPERSAMPLE)
        assert mask.max() == 255 and mask.min() == 0
        light = light.astype(np.float32)
        color = np.clip(np.stack([light * .87, light * .96, light * 1.08], axis=-1), 0, 255)
        image = Image.fromarray(color.astype(np.uint8))
        panel = Image.new('RGB', image.size, BACKGROUND)
        panel.paste(image, mask=Image.fromarray(mask))
        yield panel.resize((width, height), Image.Resampling.LANCZOS), x, y, label


def main():
    points, normals, faces = aligned_mesh()
    views = [
        ('front', 396, 240, 72, 162, '主视图（前端）', np.array([-1, 3, 2])),
        ('left', 664, 240, 492, 162, '左视图', np.array([2, 3, 1])),
        ('top', 396, 640, 72, 443, '俯视图', np.array([-1, -2, 3])),
    ]
    for name, width, height, _, _, _, axes in views:
        write_projection(name, points, normals, faces, (width, height), axes)
    sheet = Image.new('RGB', (1228, 1155), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 43)
    label_font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 27)
    note_font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 22)
    draw.text((72, 44), '雷柏 VT3s  三视图', font=title, fill='#192638')
    draw.text((73, 104), '扫描模型 · 第一角正投影 · 各视图同一比例', font=note_font, fill='#526179')
    draw.line((72, 145, 1156, 145), fill='#dbe2ec', width=2)
    for image, x, y, label in render_images(views):
        sheet.paste(image, (x, y))
        draw.text((x + image.width / 2, y + image.height + 13), label,
                  font=label_font, fill='#24354a', anchor='ma')
    output = WORK / 'vt3s-views-review.png' if '--review' in sys.argv else ROOT / 'outputs' / 'Rapoo VT3s 三视图.png'
    sheet.save(output)
    with Image.open(output) as check:
        check.verify()
    print(output)


if __name__ == '__main__':
    main()
