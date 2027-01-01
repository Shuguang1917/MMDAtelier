"""Build a standalone, editable Blender 4.2 companion for sample/Lumi.pmx.

Run from the repository root in two separate Blender processes:
  blender -b --factory-startup --python-exit-code 1 -P build/lumi_blend.py
  blender -b --factory-startup --python-exit-code 1 -P build/lumi_blend.py -- --verify

The PMX remains authoritative for IK, dynamics and MMD-specific shading. This
scene exposes FK, vertex morphs, per-material triangle ranges and packed images.
"""
import os
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build' / 'qa-lumi-blend'
BLEND = OUT / 'Lumi.blend'
INPUT = ROOT / 'sample' / 'Lumi.pmx'
if not bpy.app.background:
    raise RuntimeError("Use a fresh background Blender process (-b --factory-startup).")
OUT.mkdir(exist_ok=True)
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'core'))
os.environ['ATELIER_DATA'] = str(OUT)
os.environ['ATELIER_CACHE'] = str(OUT / 'preview')
from pmxio import Model


def geometry(model):
    # Model.mesh() has already reversed PMX winding and negated Z.
    data = model.mesh()
    vert = np.frombuffer(data, '<f4', model.nv * 16).reshape(-1, 16)
    faces = np.frombuffer(data, '<u4', offset=model.nv * 64).reshape(-1, 3)
    pos = vert[:, [0, 2, 1]] * np.array([.1, -.1, .1], 'f')
    normal = vert[:, [3, 5, 4]] * np.array([1, -1, 1], 'f')
    uv = vert[:, 6:8].copy()
    uv[:, 1] = 1 - uv[:, 1]
    weights = []
    for row in vert:
        influence = {}
        for i, w in zip(row[8:12], row[12:16]):
            if w > 0:
                influence[int(i)] = influence.get(int(i), 0.) + float(w)
        if abs(sum(influence.values()) - 1) > 1.e-5:
            raise ValueError('Unnormalized vertex weights')
        weights.append(influence)
    return pos, normal, uv, faces, weights


def shapes(model, pos):
    layout = np.dtype([('id', '<u%d' % model.ids[2]), ('delta', '<3f')])
    for name, kind, _, count, at, _ in model.morphs:
        if kind != 1:
            raise ValueError('Expected vertex morph: ' + name)
        change = np.frombuffer(model.data, layout, count, at)
        xyz = pos.copy()
        np.add.at(xyz, change['id'], change['delta'][:, [0, 2, 1]] * .1)
        yield name, xyz


def images(model):
    for filename in model.textures:
        path = (INPUT.parent / filename).resolve()
        if path.parent != INPUT.parent or not path.is_file():
            raise ValueError('Expected a bundled Lumi texture')
        # Avoid serializing the workstation's source path in the image buffer.
        image = bpy.data.images.new(filename, width=1, height=1, alpha=False)
        image.source = 'FILE'
        image.filepath_raw = '//' + filename
        data = path.read_bytes()
        image.pack(data=data, data_len=len(data))
        yield image


def material(item, textures):
    mat = bpy.data.materials.new(item.name)
    mat['English'] = item.en
    # PMX's display RGB multipliers are authored for the sRGB preview.
    def linear(x):
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
    tint = (*map(linear, item.color[:3]), 1.)
    mat.diffuse_color = tint
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()

    def node(kind, x, y):
        n = tree.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        return n

    # A simple studio cel shader lets the artist edit the two light bands.
    link = tree.links.new
    geometry = node('NewGeometry', -860, -120)
    dot = node('VectorMath', -640, -120)
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = (-.45, -.66, .60)
    link(geometry.outputs['Normal'], dot.inputs[0])
    ramp = node('ValToRGB', -410, -120)
    ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].color = (.68, .61, .74, 1)
    ramp.color_ramp.elements[1].position = .08
    link(dot.outputs['Value'], ramp.inputs[0])
    shade = node('MixRGB', -70, 130)
    shade.blend_type = 'MULTIPLY'
    shade.inputs[0].default_value = 1.
    shade.inputs[1].default_value = tint
    link(ramp.outputs[0], shade.inputs[2])
    if item.tid >= 0:
        image = node('TexImage', -860, 260)
        image.image = textures[item.tid]
        tint_tex = node('MixRGB', -410, 240)
        tint_tex.blend_type = 'MULTIPLY'
        tint_tex.inputs[0].default_value = 1.
        tint_tex.inputs[1].default_value = tint
        link(image.outputs[0], tint_tex.inputs[2])
        link(tint_tex.outputs[0], shade.inputs[1])
        tree.nodes.active = image
    emit = node('Emission', 160, 130)
    link(shade.outputs[0], emit.inputs[0])
    link(emit.outputs[0], node('OutputMaterial', 370, 130).inputs[0])
    return mat


def joint(b):
    return Vector((b[2], b[4], b[3])) * .1


def rig(model, scene):
    data = bpy.data.armatures.new('Lumi')
    arm = bpy.data.objects.new('Lumi · FK', data)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    data.display_type = 'STICK'
    bpy.ops.object.mode_set(mode='EDIT')
    heads = list(map(joint, model.bones))
    names = [b[0] for b in model.bones]
    edit = [data.edit_bones.new(n) for n in names]
    for i, (name, parent, *_) in enumerate(model.bones):
        b = edit[i]
        b.head = heads[i]
        children = [j for j, c in enumerate(model.bones) if c[1] == i]
        if parent >= 0:
            b.parent = edit[parent]
        # An end bone follows the parent axis. At branch points keep the
        # spine vertical and choose the middle finger for a wrist.
        if len(children) == 1:
            end = heads[children[0]]
        elif name.endswith('手首'):
            end = heads[names.index(name[0] + '中指１')]
        elif not children and parent >= 0:
            end = b.head + (b.head - heads[parent]).normalized() * .025
        else:
            end = b.head + Vector((0, 0, .07))
        if (b.head - end).length < .001:
            end = b.head + Vector((0, 0, .025))
        b.tail = end
        b.use_deform = 'ＩＫ' not in name
    bpy.ops.object.mode_set(mode='OBJECT')
    for b in data.bones:
        key = ('IK markers' if not b.use_deform else
               'Fingers' if '指' in b.name else
               'Hair' if '髪' in b.name else
               'Eyes' if '目' in b.name else 'Body')
        (data.collections.get(key) or data.collections.new(key)).assign(b)
    arm.select_set(False)
    return arm


def build(model):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.view_settings.view_transform = 'Standard'
    scene.render.fps = 30
    scene['Lumi PMX sha256'] = model.sha
    scene['Notes'] = 'FK / shape keys / packed textures. Use Lumi.pmx for MMD IK and Bullet simulation.'
    arm = rig(model, scene)
    pos, normal, uv, faces, weights = geometry(model)
    mesh = bpy.data.meshes.new('Lumi')
    obj = bpy.data.objects.new('Lumi', mesh)
    scene.collection.objects.link(obj)
    mesh.from_pydata(pos.tolist(), [], faces.tolist())
    mesh.update()
    mesh.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    mesh.normals_split_custom_set_from_vertices(normal.tolist())
    layer = mesh.uv_layers.new(name='PMX')
    layer.uv.foreach_set('vector', np.ascontiguousarray(uv[faces]).ravel())
    textures = list(images(model))
    for item in model.items:
        mesh.materials.append(material(item, textures))
    ids = np.repeat(np.arange(len(model.items), dtype='i'), [m.count // 3 for m in model.items])
    mesh.polygons.foreach_set('material_index', ids)
    groups = [obj.vertex_groups.new(name=b[0]) for b in model.bones]
    for v, mapping in enumerate(weights):
        for bone, weight in mapping.items():
            groups[bone].add([v], weight, 'REPLACE')
    obj.parent = arm
    obj.modifiers.new('FK', 'ARMATURE').object = arm
    obj.shape_key_add(name='Basis')
    for name, xyz in shapes(model, pos):
        key = obj.shape_key_add(name=name, from_mix=False)
        key.data.foreach_set('co', xyz.ravel())
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # Frame the entire rig from the front in the saved Layout workspace.
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            view = area.spaces.active
            view.overlay.show_overlays = False
            view.shading.type = 'MATERIAL'
            region = view.region_3d
            region.view_location = (0, 0, .79)
            region.view_distance = 2.25
            region.view_rotation = (.70710678, .70710678, 0, 0)
            region.view_perspective = 'ORTHO'
    # Blender stores the local Documents folder in the default Shading workspace.
    # Clear the fixed-size field before assigning a project-relative directory.
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == 'FILE_BROWSER' and space.params:
                    space.params.directory = b'/' * len(space.params.directory)
                    space.params.directory = b'//'
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True, relative_remap=False)


def read(items, prop, shape, dtype='f'):
    result = np.empty(shape, dtype=dtype)
    items.foreach_get(prop, result.ravel())
    return result


def verify(model):
    bpy.ops.wm.open_mainfile(filepath=str(BLEND), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    assert scene['Lumi PMX sha256'] == model.sha
    assert not bpy.utils.blend_paths(), 'External files present'
    obj = scene.objects['Lumi']
    arm = obj.parent
    assert obj.modifiers['FK'].object == arm
    mesh = obj.data
    pos, _, uv, faces, weights = geometry(model)
    assert len(mesh.vertices) == len(pos) and mesh.has_custom_normals
    assert len(mesh.polygons) == len(faces)
    assert np.array_equal(read(mesh.vertices, 'co', pos.shape), pos)
    assert np.array_equal(read(mesh.loops, 'vertex_index', faces.shape, 'i'), faces)
    assert np.array_equal(read(mesh.uv_layers['PMX'].uv, 'vector', (faces.size, 2)), uv[faces.ravel()])
    assert [m.name for m in mesh.materials] == [m.name for m in model.items]
    ids = np.repeat(np.arange(len(model.items)), [m.count // 3 for m in model.items])
    assert np.array_equal(read(mesh.polygons, 'material_index', len(faces), 'i'), ids)
    for item, mat in zip(model.items, mesh.materials):
        if item.tid >= 0:
            im, = [node.image for node in mat.node_tree.nodes if node.type == 'TEX_IMAGE']
            filename = model.textures[item.tid]
            assert im.filepath == '//' + filename and min(im.size) > 1
            assert im.packed_file.data == (INPUT.parent / filename).read_bytes()
    assert len(arm.data.bones) == len(model.bones)
    assert [g.name for g in obj.vertex_groups] == [b[0] for b in model.bones]
    for b in model.bones:
        bone = arm.data.bones[b[0]]
        assert (bone.head_local - joint(b)).length < 1.e-5
        assert (bone.parent.name if bone.parent else None) == (model.bones[b[1]][0] if b[1] >= 0 else None)
    for v, values in zip(mesh.vertices, weights):
        assert len(v.groups) == len(values)
        assert all(abs(values[g.group] - g.weight) < 1.e-5 for g in v.groups)
    keys = mesh.shape_keys.key_blocks
    assert len(keys) == 1 + len(model.morphs)
    for name, xyz in shapes(model, pos):
        assert np.allclose(read(keys[name].data, 'co', pos.shape), xyz, rtol=0, atol=1.e-6)

    def evaluated():
        graph = bpy.context.evaluated_depsgraph_get()
        return read(obj.evaluated_get(graph).data.vertices, 'co', pos.shape)

    rest = evaluated()
    assert np.allclose(rest, pos, atol=1.e-5)
    keys['まばたき'].value = 1
    assert np.max(abs(evaluated() - rest)) > .001
    keys['まばたき'].value = 0
    arm.pose.bones['頭'].rotation_quaternion = (.996195, 0, 0, .087156)
    assert np.max(abs(evaluated() - rest)) > .005
    print('Verified Lumi.blend', model.info())


if __name__ == '__main__':
    model = Model(INPUT.read_bytes())
    if '--verify' in sys.argv:
        verify(model)
    else:
        build(model)
