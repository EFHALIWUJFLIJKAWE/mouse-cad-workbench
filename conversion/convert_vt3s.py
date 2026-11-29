from pathlib import Path
import struct
import sys

import numpy as np


def read_obj(path):
    vertices = []
    faces = []
    with path.open('rb') as file:
        for line in file:
            if line.startswith(b'v '):
                vertices.append(tuple(map(float, line.split()[1:4])))
            elif line.startswith(b'f '):
                indices = [int(token.split(b'/', 1)[0]) for token in line.split()[1:]]
                if len(indices) != 3 or 0 in indices:
                    raise ValueError(f'Expected a triangle with valid indices: {line!r}')
                faces.append([i - 1 if i > 0 else len(vertices) + i for i in indices])
    vertices = np.asarray(vertices, dtype='<f4')
    faces = np.asarray(faces, dtype=np.int32)
    if not np.isfinite(vertices).all() or faces.min() < 0 or faces.max() >= len(vertices):
        raise ValueError('Invalid OBJ coordinates or face indices')
    return vertices, faces


def write_stl(source, output):
    vertices, faces = read_obj(source)
    record = np.dtype([('normal', '<f4', (3,)), ('points', '<f4', (3, 3)), ('attribute', '<u2')])
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix('.stl.part')
    with temporary.open('wb') as file:
        file.write(b'Rapoo VT3s | Artec scan'.ljust(80, b'\0'))
        file.write(struct.pack('<I', len(faces)))
        for start in range(0, len(faces), 100_000):
            points = vertices[faces[start:start + 100_000]]
            normals = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
            lengths = np.linalg.norm(normals, axis=1, keepdims=True)
            records = np.zeros(len(points), dtype=record)
            records['points'] = points
            np.divide(normals, lengths, out=records['normal'], where=lengths > 0)
            records.tofile(file)

    with temporary.open('rb') as file:
        file.read(80)
        count, = struct.unpack('<I', file.read(4))
        assert count == len(faces)
        for start in range(0, count, 100_000):
            expected = vertices[faces[start:start + 100_000]]
            records = np.fromfile(file, dtype=record, count=len(expected))
            np.testing.assert_array_equal(records['points'], expected)
            assert np.isfinite(records['normal']).all()
        assert not file.read(1)

    temporary.replace(output)
    print(f'{len(vertices)} OBJ vertices, {count} STL triangles, {output.stat().st_size} bytes')
    print('Bounds span in source units:', np.ptp(vertices[np.unique(faces)], axis=0))


if __name__ == '__main__':
    write_stl(Path(sys.argv[1]), Path(sys.argv[2]))
