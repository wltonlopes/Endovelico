"""Make the medium and short pieces (and gate posts) of a wall from its long piece.

A stretch is taken out of the middle of the long wall and the gap is closed, so both ends, the size of the
stones and the texture stay as they are. The place and the length of the cut are searched: where the outline
and the texture of the wall on both sides fit best. Small parts (posts, shields, logs) are kept or dropped whole.
Both UV sets are kept, so the ambient occlusion texture of the long wall serves for the new pieces as well.

Usage (Blender 4.1 - 4.5, which still has the Collada exporter):
  blender -b --python tools/make_wall_pieces.py -- <info.json> <long.dae>:<name>=<length>[,<name>=<length>...] ...
The new meshes are written next to the long one; existing files are kept unless --force is given. A name "<name>@<opening>" writes two pieces of that length with
an opening between them (a gate without door). The length "all*0.9" takes the whole mesh (a tower as gate post), 0.9 times as high. <info.json> receives the size of each mesh and the attachment
points that were dropped; tools/fix_wallsets.py reads it.
"""
import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


def load(path):
    """The mesh of a .dae in world space, and its attachment points."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.collada_import(filepath=path)
    bpy.context.view_layer.update()
    obj = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.polygons))
    points = {o.name: o.matrix_world.translation.copy() for o in bpy.data.objects if o.name.startswith("prop")}
    me = obj.data.copy()
    me.transform(obj.matrix_world)
    if obj.matrix_world.determinant() < 0:
        me.flip_normals()
    return me, points


def parts_of(me):
    """Index of the connected part of every vertex; vertices at the same place belong together."""
    parent = list(range(len(me.vertices)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    first = {}
    for v in me.vertices:
        key = tuple(round(c, 3) for c in v.co)
        parent[root(v.index)] = root(first.setdefault(key, v.index))
    for e in me.edges:
        parent[root(e.vertices[0])] = root(e.vertices[1])
    return np.array([root(i) for i in range(len(parent))])


def sections(me, through, xs):
    """Outline of the long parts at each x: rows of y, z, u, v."""
    uv = me.uv_layers[0].data
    a, b = [], []
    for p in me.polygons:
        loops = list(p.loop_indices)
        if not through[me.loops[loops[0]].vertex_index]:
            continue
        for i, j in zip(loops, loops[1:] + loops[:1]):
            vi, vj = me.vertices[me.loops[i].vertex_index].co, me.vertices[me.loops[j].vertex_index].co
            a.append((*vi, *uv[i].uv))
            b.append((*vj, *uv[j].uv))
    if not a:
        return [np.zeros((0, 4))] * len(xs)
    a, b = np.array(a), np.array(b)
    out = []
    for x in xs:
        cross = (a[:, 0] - x) * (b[:, 0] - x) < 0
        t = (x - a[cross, 0]) / (b[cross, 0] - a[cross, 0])
        out.append((a[cross] + (b[cross] - a[cross]) * t[:, None])[:, 1:])
    return out


def mismatch(p, q):
    if not len(p) and not len(q):
        return 0.0
    if not len(p) or not len(q):
        return 9.0
    d = np.sqrt(((p[:, None, :2] - q[None, :, :2]) ** 2).sum(-1))
    t = np.abs(p[:, None, 2:] - q[None, :, 2:]) % 1.0
    t = np.minimum(t, 1 - t).sum(-1)
    d = np.minimum(d, 3) + 4 * np.minimum(t, 0.15)
    return float(d.min(1).mean() + d.min(0).mean())


def shorten(me, points, length):
    """bmesh with the stretch taken out, the moved attachment points, and how well the cut fits."""
    co = np.array([v.co for v in me.vertices])
    x0, x1 = co[:, 0].min(), co[:, 0].max()
    part = parts_of(me)
    span = {p: (co[part == p, 0].min(), co[part == p, 0].max()) for p in np.unique(part)}
    limit = min(0.3 * (x1 - x0), 0.8 * length)
    through = np.array([span[p][1] - span[p][0] > limit for p in part])
    step = 0.1
    xs = np.arange(x0 + 0.05, x1, step)
    sec = sections(me, through, xs)
    # rows of equal small parts (battlements, stones): their spacing has to go on over the seam
    rows = {}
    for p, (a, b) in span.items():
        if b - a <= limit:
            c = co[part == p]
            key = (round(c[:, 2].min()), round(c[:, 2].max()), c[:, 1].mean() > co[:, 1].mean())
            rows.setdefault(key, []).append((a, b, min(1.0, (b - a) * float(np.ptp(c[:, 2])) / 3)))
    rows = [sorted(v) for v in rows.values() if len(v) >= 3]
    spaces = [[y[0] - x[1] for x, y in zip(v, v[1:])] for v in rows]

    def spacing(cut, gap):
        cost = 0
        for v, d in zip(rows, spaces):
            left = [b for a, b, _ in v if (a + b) / 2 < cut]
            right = [a - gap for a, b, _ in v if (a + b) / 2 > cut + gap]
            if left and right:
                g = min(right) - max(left)
                cost += v[0][2] * max(0, min(d) - 0.1 - g, g - max(d) - 0.1)
            else:
                cost += v[0][2] * 2
        return cost
    best = None
    wanted = (x1 - x0) - length
    for n in range(int((wanted - 0.3 * length) / step), int((wanted + 0.12 * length) / step) + 1):
        gap = n * step
        for i in range(0, len(xs) - n):
            cut = xs[i]
            if min(cut - x0, x1 - cut - gap) < 0.28 * length:
                continue
            score = mismatch(sec[i], sec[i + n]) + abs(gap - wanted) / length + \
                0.1 * abs((cut - x0) - (x1 - cut - gap)) / length
            if best is None or score < best[0]:
                score += 0.6 * spacing(cut, gap)
            if best is None or score < best[0]:
                best = (score, cut, gap)
    score, cut, gap = best

    def half(left):
        plane = cut if left else cut + gap
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        gone, long_verts = [], []
        for v in bm.verts:
            if through[v.index]:
                long_verts.append(v)
                continue
            centre = sum(span[part[v.index]]) / 2
            if (centre >= cut) if left else (centre <= cut + gap):
                gone.append(v)
        geom = long_verts + list({e for v in long_verts for e in v.link_edges}) + list({f for v in long_verts for f in v.link_faces})
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(plane, 0, 0), plane_no=(1 if left else -1, 0, 0), clear_outer=True)
        bmesh.ops.delete(bm, geom=[v for v in gone if v.is_valid], context='VERTS')
        if not left:
            bmesh.ops.translate(bm, verts=bm.verts, vec=(-gap, 0, 0))
        tmp = bpy.data.meshes.new("half")
        bm.to_mesh(tmp)
        bm.free()
        return tmp
    shift = -(x0 + x1 - gap) / 2
    bm = bmesh.new()
    for m in (half(True), half(False)):
        bm.from_mesh(m)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(shift, 0, 0))
    moved = {}
    for n, p in points.items():
        if abs(p.x - (x0 + x1) / 2) < 0.15 * (x1 - x0) and n.startswith(("prop_garrisoned", "prop_projectile")):
            moved[n] = Vector((0, p.y, p.z))
        elif p.x < cut:
            moved[n] = p + Vector((shift, 0, 0))
        elif p.x > cut + gap:
            moved[n] = p + Vector((shift - gap, 0, 0))
    return bm, moved, score


def write(path, bm, points):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    name = os.path.basename(path)[:-4]
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(bpy.data.materials.new("wall"))
    me.shade_smooth()
    me.set_sharp_from_angle(angle=0.5236)
    normals = [Vector(n.vector) for n in me.corner_normals]
    for p in me.polygons:
        for i in p.loop_indices:
            if normals[i].dot(p.normal) < 0:
                normals[i] = p.normal.copy()
    me.normals_split_custom_set(normals)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    for n, p in points.items():
        e = bpy.data.objects.new(n, None)
        e.location = p
        e.parent = obj
        bpy.context.scene.collection.objects.link(e)
    for o in bpy.context.scene.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.collada_export(filepath=path, selected=True, include_children=True, apply_modifiers=True, triangulate=True,
                              use_texture_copies=False, export_global_forward_selection='Y', export_global_up_selection='Z')
    return measure(me)


def measure(me):
    co = np.array([v.co for v in me.vertices])
    size = np.ptp(co, axis=0)
    upper = co[co[:, 2] > 0.45 * co[:, 2].max()]
    return {"width": round(float(size[0]), 2), "depth": round(float(size[1]), 2), "height": round(float(co[:, 2].max()), 2),
            "upper": round(float(np.ptp(upper[:, 0])), 2)}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    info = {}
    for job in [a for a in argv[1:] if a != "--force"]:
        path, wanted = job.rsplit(":", 1)
        me, points = load(path)
        info[path] = dict(measure(me), points=sorted(points))
        for item in wanted.split(","):
            if not item:
                continue
            name, length = item.split("=")
            name, _, opening = name.partition("@")
            me, points = load(path)
            if length.startswith("all*"):
                me.transform(Matrix.Diagonal((1, 1, float(length[4:]), 1)))
                bm, moved, score = bmesh.new(), {n: Vector((p.x, p.y, p.z * float(length[4:]))) for n, p in points.items()}, 0
                bm.from_mesh(me)
                bmesh.ops.translate(bm, verts=bm.verts, vec=(-(min(v.co.x for v in bm.verts) + max(v.co.x for v in bm.verts)) / 2, 0, 0))
            else:
                bm, moved, score = shorten(me, points, float(length))
            if opening:
                half = (max(v.co.x for v in bm.verts) - min(v.co.x for v in bm.verts) + float(opening)) / 2
                tmp = bpy.data.meshes.new("post")
                bm.to_mesh(tmp)
                bmesh.ops.translate(bm, verts=bm.verts, vec=(-half, 0, 0))
                tmp.transform(Matrix.Translation((half, 0, 0)))
                bm.from_mesh(tmp)
                moved = {n: p for n, p in moved.items() if n.startswith(("prop_garrisoned", "prop_projectile"))}
            out = os.path.join(os.path.dirname(path), name + ".dae")
            if os.path.exists(out) and "--force" not in argv:
                sys.exit("exists, not overwritten (--force): " + out)
            info[out] = dict(write(out, bm, moved), points=sorted(moved), fit=round(score, 2))
            print("WALL", out, info[out])
    json.dump(info, open(argv[0], "w"), indent=1)


main()
