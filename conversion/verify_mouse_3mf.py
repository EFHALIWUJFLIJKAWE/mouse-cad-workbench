from collections import Counter
import json
from pathlib import Path
import struct
from zipfile import ZipFile

from lib3mf import Lib3MF as abi, get_wrapper

from batch_mouse_3mf import batch


def expected_geometry(source):
    mode = source.suffix.lower()
    if mode == '.stl':
        with source.open('rb') as file:
            file.seek(80)
            triangles, = struct.unpack('<I', file.read(4))
        if source.stat().st_size != triangles * 50 + 84:
            with source.open('rb') as file:
                assert file.readline().lstrip().startswith(b'solid'), source
                triangles = sum(line.lstrip().startswith(b'facet normal') for line in file)
            assert triangles, source
        return triangles, None
    if mode == '.obj':
        with source.open('rb') as file:
            triangles = sum(line.startswith(b'f ') for line in file)
        return triangles, next(source.parent.glob('*.jpg')).read_bytes()

    blob = source.read_bytes()
    json_size, = struct.unpack_from('<I', blob, 12)
    metadata = json.loads(blob[20:20 + json_size])
    triangles = sum(metadata['accessors'][p['indices']]['count'] // 3
                    for node in metadata['nodes'] if 'mesh' in node
                    for p in metadata['meshes'][node['mesh']]['primitives'])
    view = metadata['bufferViews'][metadata['images'][0]['bufferView']]
    offset = 28 + json_size + view.get('byteOffset', 0)
    return triangles, blob[offset:offset + view['byteLength']]


def run():
    jobs = batch()
    folders = {dest.parent for _, dest in jobs}
    paths = {output for folder in folders for output in folder.iterdir()}
    assert paths == {dest for _, dest in jobs}, paths ^ {dest for _, dest in jobs}
    wrapper = get_wrapper()
    counts = Counter()
    textured = Counter()
    for source, destination in jobs:
        expected_faces, expected_texture = expected_geometry(source)
        with ZipFile(destination) as archive:
            assert archive.testzip() is None, destination
            images = [name for name in archive.namelist() if name.startswith('3D/Textures/')]
            if expected_texture is not None:
                assert len(images) == 1 and archive.read(images[0]) == expected_texture, destination
                textured[destination.parent.name] += 1
            else:
                assert not images, destination
        model = wrapper.CreateModel()
        reader = model.QueryReader('3mf')
        reader.ReadFromFile(str(destination.resolve()))
        items = model.GetBuildItems()
        faces = 0
        names = []
        while items.MoveNext():
            mesh = items.GetCurrent().GetObjectResource()
            assert mesh.GetVertexCount() > 0, destination
            faces += mesh.GetTriangleCount()
            names.append(mesh.GetName())
        assert faces == expected_faces and model.GetUnit() == abi.ModelUnit.MilliMeter, destination
        if len(names) == 1:
            assert names[0] == destination.stem, destination
        counts[destination.parent.name] += 1
    print('Verified files:', dict(counts))
    print('Byte-identical embedded source textures:', dict(textured))


if __name__ == '__main__':
    run()
