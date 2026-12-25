"""Export the buildings of the three Germanic civs from Duileoga's catalog .blend files.

  cimb  Cimbri    "A- Catálogo predios Escand FINAIS.blend"
  sueb  Suebi     "A-Catálogo predios germa.blend"
  cher  Cherusci  "A-Catálogo predios Querus.blend"

Usage (Blender 4.1 - 4.5, which still has the Collada exporter):
  blender -b <catalog.blend> --python tools/export_germanic_structures.py -- --civ cimb [--no-ao] [--only a,b] [--info out.json]

Same pipeline as tools/export_hiber_structures.py, whose functions are used here. The dead trees and the
dry grass of the catalogs have their own transparent textures, so they are written to separate meshes
(<name>_tree.dae, <name>_grass.dae) which the actors attach as props.
Writes
  art/meshes/structural/<art>/<name>.dae
  art/textures/skins/structural/ao/<civ>/<name>_ao.png
  tools/germanic_export_info/<civ>.json   (read by tools/make_germanic_civs.py)
With --info the measures go to another file, so that several processes can export parts of one civ.
"""
import json
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import export_hiber_structures as ex  # noqa: E402

COMMON = {   # the three catalogs share this layout
    "civil_centre": ("Plano.012", "projectile"),
    "house_a": ("Plano.038", None), "house_b": ("Plano.046", None),
    "house_c": ("Plano.006", None), "house_d": ("Plano.039", None),
    "storehouse": ("Plano.045", None), "farmstead": ("Plano.033", None), "corral": ("Plano.003", None),
    "range": ("Plano.028", None), "barracks": ("Plano.035", None), "stable": ("Plano.017", None),
    "forge": ("Plano.031", None), "arsenal": ("Plano.024", None),
    "sentry_tower": ("Plano.048", "projectile"), "defense_tower": ("Plano.044", "projectile"),
    "fortress": ("Plano.010", "projectile"),
    # not as in the Hibernian catalog: here Plano.004 is the gate and Plano.030 the plain wall
    "wall_long": ("Plano.030", "wall"), "wall_tower": ("Plano.047", "projectile"), "wall_gate": ("Plano.004", "wall"),
    "wonder": ("Plano.009", None),
}
CIVS = {
    "cimb": ("cimbri", {"dock": ("Plano.002", None), "market": ("Plano.026", None), "temple": ("Plano.001", None),
                        "palace": ("Plano.032", None), "great_hall": ("Plano.005", None),
                        "assembly": ("Plano.007", None), "camp": ("Plano.011", "projectile")}),
    "sueb": ("suebi", {"dock": ("Plano.002", None), "market": ("Plano.026", None), "temple": ("Plano.001", None),
                       "great_hall": ("Plano.032", None), "wagon": ("Plano.005", None),
                       "village": ("Plano.042", None), "assembly": ("Plano.011", None)}),
    "cher": ("cherusci", {"dock": ("Plano.037", None), "market": ("Plano.018", None), "temple": ("Plano.019", None),
                          "great_hall": ("Plano.032", None), "embassy": ("Plano.043", None),
                          "oracle": ("Plano.057", None)}),
}
# The shorter walls are the long one without some of its modules (a high and a low wicker panel each),
# so that the texture is not squeezed: blocks of modules taken out.
WALL_MODULE = 5.194
SHORTER_WALLS = {"wall_medium": 2, "wall_short": 3}
PLANTS = {"rbol muerto": "tree", "hierva": "grass"}     # material name -> mesh suffix


def option(name, default=None):
    argv = sys.argv[sys.argv.index("--") + 1:]
    return argv[argv.index(name) + 1] if name in argv else default


def is_plane(o):
    return o.name.startswith("Plano") and len(o.data.vertices) == 4 and o.dimensions.z < 0.01


def pieces_in(box, margin=0.3):
    out = []
    for o in bpy.data.objects:
        if o.type != 'MESH' or not o.data.vertices or is_plane(o):
            continue
        cx, cy = ex.centre_xy(o)
        if box[0] - margin <= cx <= box[1] + margin and box[2] - margin <= cy <= box[3] + margin:
            out.append(o)
    return out


def plant_kind(o):
    for m in o.data.materials:
        for key, kind in PLANTS.items():
            if m and key in m.name:
                return kind
    return None


def shorten_wall(obj, modules):
    """Take out `modules` wall modules from the middle and close the gap, keeping both ends."""
    gap = modules * WALL_MODULE
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    layer = bm.verts.layers.int.new("wall_part")      # 1: left of the cut, 2: right of it, 3: runs through
    parts, seen = [], set()
    for v in bm.verts:
        if v in seen:
            continue
        seen.add(v)
        part, stack = [], [v]
        while stack:
            a = stack.pop()
            part.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b)
                    stack.append(b)
        parts.append(part)
    span = lambda part: (min(v.co.x for v in part), max(v.co.x for v in part))
    # the cut runs along a post of the timber frame (z 4.8 to 8.9), which hides the seam; of the posts,
    # the one with the most regular distance to the next post after the cut
    posts = sorted({round(sum(span(q)) / 2, 2) for q in parts
                    if span(q)[1] - span(q)[0] < 0.6 and max(v.co.z for v in q) < 9.0 and min(v.co.z for v in q) > 4.0})
    x0, x1 = min(v.co.x for v in bm.verts), max(v.co.x for v in bm.verts)
    def regularity(p):
        after = [q - gap - p for q in posts if q - gap - p > 0.5]
        return abs(min(after) - 2.6) if after else 99
    inner = [p for p in posts if x0 + 2 < p < x1 - gap - 2]
    cut = min(inner, key=lambda p: (round(regularity(p), 1), abs(p - (x0 + x1 - gap) / 2)))
    for part in parts:
        a, b = span(part)
        side = 3 if b - a > 5 else 1 if (a + b) / 2 < cut + 0.05 else 2 if (a + b) / 2 > cut + gap + 0.05 else 0
        for v in part:
            v[layer] = side
    def half(side, plane, normal):
        out = bm.copy()
        lay = out.verts.layers.int["wall_part"]
        bmesh.ops.delete(out, geom=[v for v in out.verts if v[lay] not in (side, 3)], context='VERTS')
        through = [v for v in out.verts if v[lay] == 3]
        geom = through + list({e for v in through for e in v.link_edges}) + list({f for v in through for f in v.link_faces})
        bmesh.ops.bisect_plane(out, geom=geom, plane_co=(plane, 0, 0), plane_no=(normal, 0, 0), clear_outer=True)
        return out
    left, right = half(1, cut, 1), half(2, cut + gap, -1)
    bmesh.ops.translate(right, verts=right.verts, vec=(-gap, 0, 0))
    tmp = bpy.data.meshes.new("half")
    right.to_mesh(tmp)
    left.from_mesh(tmp)
    left.to_mesh(obj.data)
    for b in (bm, left, right):
        b.free()
    bpy.data.meshes.remove(tmp)
    print("  shortened by %.2f at x = %.2f" % (gap, cut))


def repair_normals(obj):
    """Corners whose smoothed normal points behind their own face would be drawn black: use the face normal.

    The mesh is triangulated first, as the Collada exporter would do, because it happens in the triangles of
    large polygons (the floor of the wonder of the Cherusci)."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    normals = [Vector(n.vector) for n in me.corner_normals]
    bad = 0
    for p in me.polygons:
        for i in p.loop_indices:
            if normals[i].dot(p.normal) < 0:
                normals[i] = p.normal.copy()
                bad += 1
    if bad:
        me.normals_split_custom_set(normals)
        print("repaired normals:", obj.name, bad)


def export_building(name, srcs, offset, props, info, no_ao, modules=0):
    main = [o for o in srcs if not plant_kind(o)]
    print("=== exporting", name, [s.name for s in srcs])
    ex.clear_work()
    obj = ex.build_object(name, main, offset, ex.MAT)
    if modules:
        shorten_wall(obj, modules)
    ex.fix_orientation(obj)
    repair_normals(obj)
    x0, x1, y0, y1, _ = ex.ground_bounds(obj)
    shift = Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0.0))
    if props != "wall" and max(abs(shift.x), abs(shift.y)) <= 1.0:
        shift = Vector((0, 0, 0))
    obj.data.transform(Matrix.Translation(-shift))
    pts = ex.add_props(obj, props)
    x0, x1, y0, y1, top = ex.ground_bounds(obj)
    plants = sorted({plant_kind(o) for o in srcs} - {None})
    info[name] = {"width": round(x1 - x0, 2), "depth": round(y1 - y0, 2), "height": round(top, 2),
                  "props": {k: [round(c, 2) for c in v] for k, v in pts.items()}, "plants": plants}
    if not no_ao:
        ex.bake_ao(obj, os.path.join(ex.AO_DIR, name + "_ao.png"))
    ex.export_dae(obj, os.path.join(ex.MESH_DIR, name + ".dae"))
    for kind in plants:
        ex.clear_work()
        plant = ex.build_object(name + "_" + kind, [o for o in srcs if plant_kind(o) == kind], offset, ex.MAT)
        plant.data.transform(Matrix.Translation(-shift))
        ex.export_dae(plant, os.path.join(ex.MESH_DIR, "%s_%s.dae" % (name, kind)))


def main():
    civ = option("--civ")
    only = set(option("--only", "").split(",")) - {""}
    no_ao = "--no-ao" in sys.argv
    art, special = CIVS[civ]
    ex.MESH_DIR = os.path.join(ex.MOD, "art/meshes/structural", art)
    ex.AO_DIR = os.path.join(ex.MOD, "art/textures/skins/structural/ao", civ)
    info_path = option("--info", os.path.join(ex.MOD, "tools/germanic_export_info", civ + ".json"))
    for d in (ex.MESH_DIR, ex.AO_DIR, os.path.dirname(info_path)):
        os.makedirs(d, exist_ok=True)
    scene = bpy.context.scene
    for o in scene.objects:
        o.hide_render = True
        o.hide_set(True)
    scene.collection.children.link(bpy.data.collections.new("hiber_work"))
    if scene.world is None:
        scene.world = bpy.data.worlds.new("w")
    table = dict(COMMON, **special)
    ex.MAT = bpy.data.objects[table["house_a"][0]].data.materials[0].name
    info = json.load(open(info_path)) if os.path.exists(info_path) else {}
    jobs = []
    for name, (plane, props) in table.items():
        box = ex.plane_box(bpy.data.objects[plane])
        offset = Vector(((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, 0.0))
        jobs.append((name, pieces_in(box), offset, props, 0))
        if name == "wall_long":
            jobs += [(n, pieces_in(box), offset, props, f) for n, f in SHORTER_WALLS.items()]
    used = {o.name for j in jobs for o in j[1]}
    print("NOT ASSIGNED:", [o.name for o in bpy.data.objects if o.type == 'MESH' and not is_plane(o) and o.name not in used])
    for name, srcs, offset, props, modules in jobs:
        if not only or name in only:
            export_building(name, srcs, offset, props, info, no_ao, modules)
            json.dump(info, open(info_path, "w"), indent=1)
    print("DONE")


if __name__ == "__main__":
    main()
