import argparse
import ctypes
import io
import json
from pathlib import Path
import struct
from zipfile import ZipFile

import numpy as np
import trimesh
from lib3mf import Lib3MF as abi, get_wrapper


def texture_input(visual, source):
    if visual.kind != 'texture' or visual.uv is None:
        return None
    material = visual.material
    image = getattr(material, 'baseColorTexture', None) or getattr(material, 'image', None)
    if image is None:
        return None
    if source.suffix.lower() == '.glb':
        with source.open('rb') as file:
            header = file.read(20)
            json_length, = struct.unpack_from('<I', header, 12)
            doc = json.loads(file.read(json_length))
            bin_header = file.read(8)
            if len(doc['images']) == 1 and bin_header[4:8] == b'BIN\0':
                image_record = doc['images'][0]
                view = doc['bufferViews'][image_record['bufferView']]
                file.seek(view.get('byteOffset', 0), 1)
                data = file.read(view['byteLength'])
                return data, {'image/jpeg': '.jpg', 'image/png': '.png'}[image_record['mimeType']]
    if source.suffix.lower() == '.obj':
        jpegs = list(source.parent.glob('*.jpg'))
        if len(jpegs) == 1:
            return jpegs[0].read_bytes(), '.jpg'
    if image.format in ('JPEG', 'PNG') and getattr(image, 'fp', None) is not None:
        image.fp.seek(0)
        return image.fp.read(), '.jpg' if image.format == 'JPEG' else '.png'
    encoded = io.BytesIO()
    image.save(encoded, format='PNG')
    return encoded.getvalue(), '.png'


def upload_array(target, export, arrays, pointer_types):
    args = [part for array, kind in zip(arrays, pointer_types, strict=True)
            for part in (len(array), array.ctypes.data_as(ctypes.POINTER(kind)))]
    wrapper = target._wrapper
    wrapper.checkError(target, getattr(wrapper.lib, export)(target._handle, *args))


def apply_texture(model, target, visual, source_faces, texture, slot):
    payload, suffix = texture
    relation = 'http://schemas.microsoft.com/3dmanufacturing/2013/01/3dtexture'
    attachment = model.AddAttachment(f'/3D/Textures/texture-{slot}{suffix}', relation)
    data = np.frombuffer(payload, dtype=np.uint8)
    upload_array(attachment, 'lib3mf_attachment_readfrombuffer', [data], [ctypes.c_uint8])
    texture_object = model.AddTexture2DFromAttachment(attachment)
    texture_object.SetContentType(abi.TextureType.JPEG if suffix == '.jpg' else abi.TextureType.PNG)
    texture_object.SetTileStyleUV(abi.TextureTileStyle.Wrap, abi.TextureTileStyle.Wrap)
    group = model.AddTexture2DGroup(texture_object)
    uv, corner_ids = np.unique(np.asarray(visual.uv, dtype=np.float64), axis=0, return_inverse=True)
    if not np.isfinite(uv).all():
        raise ValueError('Non-finite UV coordinates')
    ids = np.fromiter((group.AddTex2Coord(abi.Tex2Coord(u, v)) for u, v in uv),
                      dtype=np.uint32, count=len(uv))
    attributes = np.empty((len(source_faces), 4), dtype=np.uint32)
    attributes[:, 0] = group.GetResourceID()
    attributes[:, 1:] = ids[corner_ids[source_faces]]
    upload_array(target, 'lib3mf_meshobject_setalltriangleproperties',
                 [attributes], [abi.TriangleProperties])


def convert(source, destination):
    scene = trimesh.load_scene(source, process=False)
    if not scene.geometry:
        raise ValueError('No mesh in source')
    wrapper = get_wrapper()
    model = wrapper.CreateModel()
    model.SetUnit(abi.ModelUnit.MilliMeter)
    extents = np.asarray(scene.extents)
    if source.suffix.lower() == '.glb' and 0.08 <= extents.max() <= 0.25:
        scale = 1000.0
    else:
        scale = 1.0
    counts = []
    for slot, node in enumerate(scene.graph.nodes_geometry, 1):
        transform, geometry = scene.graph[node]
        mesh = scene.geometry[geometry]
        if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces):
            raise ValueError(f'Expected triangle mesh, got {geometry}')
        if np.linalg.det(transform[:3, :3]) < 0:
            source_faces = mesh.faces[:, [0, 2, 1]]
        else:
            source_faces = mesh.faces
        points = np.asarray(trimesh.transform_points(mesh.vertices, transform) * scale, dtype=np.float32)
        if not np.isfinite(points).all() or source_faces.min() < 0 or source_faces.max() >= len(points):
            raise ValueError(f'Invalid source geometry {geometry}')
        vertices, indices = np.unique(points, axis=0, return_inverse=True)
        vertices = np.ascontiguousarray(vertices)
        faces = np.ascontiguousarray(indices[source_faces], dtype=np.uint32)
        target = model.AddMeshObject()
        target.SetName(destination.stem if len(scene.graph.nodes_geometry) == 1 else str(geometry))
        upload_array(target, 'lib3mf_meshobject_setgeometry', [vertices, faces], [abi.Position, abi.Triangle])
        texture = texture_input(mesh.visual, source)
        if texture is not None:
            apply_texture(model, target, mesh.visual, source_faces, texture, slot)
        model.AddBuildItem(target, wrapper.GetIdentityTransform())
        counts.append((len(vertices), len(faces), texture is not None))

    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix('.part.3mf')
    try:
        model.QueryWriter('3mf').WriteToFile(str(partial.resolve()))
        readback = wrapper.CreateModel()
        reader = readback.QueryReader('3mf')
        reader.ReadFromFile(str(partial.resolve()))
        observed = []
        items = readback.GetBuildItems()
        while items.MoveNext():
            mesh = items.GetCurrent().GetObjectResource()
            observed.append((mesh.GetVertexCount(), mesh.GetTriangleCount()))
        textures = readback.GetTexture2Ds()
        observed_textures = 0
        while textures.MoveNext():
            observed_textures += 1
        if observed != [c[:2] for c in counts] or observed_textures != sum(c[2] for c in counts):
            raise ValueError(f'3MF readback mismatch: {observed}, {observed_textures}')
        with ZipFile(partial) as package:
            if package.testzip() is not None or '3D/3dmodel.model' not in package.namelist():
                raise ValueError('3MF package integrity check failed')
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)
    return {'source': source.name, 'output': destination.name, 'mesh_counts': counts,
            'size_mm': (extents * scale).round(3).tolist(), 'source_scale': scale}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    print(json.dumps(convert(args.source, args.destination), ensure_ascii=False))


if __name__ == '__main__':
    main()
