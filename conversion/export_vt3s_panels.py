from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import draw_vt3s_views as projection


def main():
    points, normals, faces = projection.aligned_mesh()
    width, height = 1440, 1080
    views = [
        ('cover_front', width, height, 0, 0, '主视图', np.array([-1, 3, 2])),
        ('panel_top', width, height, 0, 0, '俯视图', np.array([-1, -2, 3])),
        ('panel_left', width, height, 0, 0, '左视图', np.array([2, 3, 1])),
    ]
    for name, _, _, _, _, _, axes in views:
        extents = np.ptp(points[:, np.abs(axes[:2]) - 1], axis=0)
        projection.SCALE = min(0.83 * width / extents[0], 0.78 * height / extents[1])
        projection.write_projection(name, points, normals, faces, (width, height), axes)

    output_dir = projection.ROOT / 'outputs'
    output_dir.mkdir(exist_ok=True)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 24)
    for panel, _, _, label in projection.render_images(views):
        draw = ImageDraw.Draw(panel)
        draw.text((width // 2, height - 42), f'{label} · 扫描模型渲染',
                  font=font, fill='#526179', anchor='ms')
        path = output_dir / f'Rapoo VT3s {label}.png'
        panel.save(path)
        with Image.open(path) as saved:
            assert saved.format == 'PNG' and saved.size == (width, height)
            saved.verify()
        print(f'{path.name}: {path.stat().st_size} bytes')


if __name__ == '__main__':
    main()
