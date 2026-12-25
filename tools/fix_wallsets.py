#!/usr/bin/env python3
"""Connect the wall pieces of the civs to their own meshes and give the templates the size of the meshes.

  python3 tools/fix_wallsets.py actors               actors, civ files and the templates' actors
  python3 tools/fix_wallsets.py list                 meshes to measure (one per line)
  python3 tools/fix_wallsets.py sizes <info.json>    template sizes, from the measures of tools/make_wall_pieces.py

The medium and short meshes come from tools/make_wall_pieces.py. They share the ambient occlusion of the long wall.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

MOD = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
Z = zipfile.ZipFile("/snap/0ad/current/binaries/data/mods/public/public.zip")
PUB = set(Z.namelist())
PIECES = ("long", "medium", "short", "gate")

# civ: folder of the actors, folder of the meshes, mesh of the medium and the short piece
OWN = {c: (a, m, "wall_medium", "wall_short") for c, a, m in (
    ("azan", "azania", "azania"), ("bantu", "southern_bantu", "nguni"), ("damar", "damara", "damara"), ("kwa", "kwa", "kwa"),
    ("mauret", "mauretania", "mauretania"), ("mand", "mande", "mande"), ("dalm", "delmatae", "dalmatae"),
    ("urew", "urewe", "urewe"), ("arme", "armenia", "armenia"), ("bosp", "bosporan", "bosf"), ("tocha", "tocharians", "tocharians"),
    ("cyre", "cyrene", "cyrene"), ("epir", "epiro", "epiro"), ("gaet", "gaet", "gaet"), ("kartl", "kartlians", "kartlians"),
    ("lenc", "lencas", "lencas"), ("malay", "malaydwipa", "malaydwipa"), ("miny", "minyue", "minyue"), ("pyu", "pyu", "pyu"),
    ("sonin", "soninke", "soninke"), ("suva", "suvarnabhumi", "suvarnabhumi"), ("swcr", "swcreek", "swcreek"), ("ural", "ural", "ural"))}
OWN.update(gojo=("koreans", "koreans", "wall_medium", "wall_short_b"), chibc=("chibchas", "chibchas", "wall_medium_b", "wall_short_b"),
           puka=("pukara", "pukara", "wall_medium_b", "wall_short_b"))
OWN_AO = {"kartl", "urew"}                                       # their medium and short meshes have their own AO
GATES = {"bosp": "13", "epir": "13", "gaet": "13", "ural": "13", "pamp": "13"}   # two ends of the wall and a wooden gate
GATE_DOOR = "props/special/palisade_rocks_gate.xml"
# the sizes of these were fine or are vanilla
SIZES_KEPT = {"achae", "athen", "brit", "cart", "gaul", "germ", "han", "iber", "kush", "mace", "maur", "ptol", "rome", "sele",
              "spart", "syrac", "himya", "hiber", "cimb", "sueb", "cher",
              "hasmo", "yawa"}  # the last two: Blender reads another scale than the game


def path_of(rel):
    return os.path.join(MOD, rel)


def text_of(rel):
    if os.path.exists(path_of(rel)):
        return open(path_of(rel), encoding="utf-8-sig").read()
    return Z.read(rel).decode("utf-8-sig") if rel in PUB else None


def save(rel, text):
    if os.path.exists(path_of(rel)) and open(path_of(rel), encoding="utf-8-sig").read() == text:
        return
    with open(path_of(rel), "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote", rel)


def exists(rel):
    return os.path.exists(path_of(rel)) or rel in PUB or rel + ".cached.dds" in PUB or rel + ".cached.pmd" in PUB


def template(civ, piece):
    return f"simulation/templates/structures/{civ}/wall_{piece}.xml"


def actor_of(civ, piece):
    return re.search(r"<Actor>\s*([^<]*?)\s*</Actor>", text_of(template(civ, piece))).group(1)


def set_actor(civ, piece, actor):
    rel = template(civ, piece)
    save(rel, re.sub(r"<Actor>[^<]*</Actor>", f"<Actor>{actor}</Actor>", text_of(rel)))


def derived_actor(civ, piece, mesh, source, points):
    """The actor of the long wall with another mesh; props without attachment point or counterpart are left out."""
    flag = f"props/special/common/garrison_flag_{civ}.xml"
    text = re.sub(r"<mesh>[^<]*</mesh>", f"<mesh>{mesh}</mesh>", source)
    out = []
    for line in text.split("\n"):
        m = re.search(r'<prop actor="([^"]*)" attachpoint="([^"]*)"', line)
        if m:
            actor, point = m.groups()
            if "spart_barracks" in actor or (point != "root" and points is not None and "prop_" + point not in points):
                if point != "garrisoned":
                    continue
                line = line.replace('attachpoint="garrisoned"', 'attachpoint="root"')
            if "wall_long" in actor:
                other = actor.replace("wall_long", "wall_" + piece)
                if not exists("art/actors/" + other):
                    continue
                line = line.replace(actor, other)
            if "garrison_flag" in actor and exists("art/actors/" + flag):
                line = line.replace(actor, flag)
        out.append(line)
    text = "\n".join(out)
    return re.sub(r'(<variant frequency="\d+" name=")[^"]*(">\s*<mesh>)', rf"\g<1>wall_{piece}\2", text)


def mesh_points(mesh):
    text = text_of("art/meshes/" + mesh)
    return set(re.findall(r'<node [^>]*name="(prop_[^"]*)"', text)) | {"prop_" + n for n in re.findall(r'<node [^>]*name="prop-([^"]*)"', text)}


def actors():
    for rel in ("delmatae/wall_long", "bosporan/wall_long"):         # placeholders: the barracks, and its ground decal
        rel = f"art/actors/structures/{rel}.xml"
        text = re.sub(r'\n\s*<props>\s*<prop actor="props/structures/decals/spart_barracks.xml" attachpoint="root"/>\s*</props>', "", text_of(rel))
        save(rel, text.replace("dalmatae/barracks.dae", "dalmatae/wall_long.dae"))
    for piece in ("tower", "gate"):
        rel = f"art/actors/structures/delmatae/wall_{piece}.xml"
        text = text_of(rel).replace("dalmatae/barracks.dae", f"dalmatae/wall_{piece}.dae")
        text = re.sub(r'\n\s*<prop [^>]*(spart_barracks.xml|attachpoint="projectile")[^>]*/>', "", text)
        text = re.sub(r"\n\s*<props>\s*</props>", "", text)
        if piece == "gate" and GATE_DOOR not in text:
            text = text.replace("wall_gate.dae</mesh>", f'wall_gate.dae</mesh>\n      <props>\n        <prop actor="{GATE_DOOR}" attachpoint="root"/>\n      </props>')
        save(rel, text)
    for piece in ("long", "medium", "short", "tower"):                # bushes for which the meshes have no attachment points
        rel = f"art/actors/structures/damara/wall_{piece}.xml"
        text = re.sub(r'\n\s*<prop [^>]*attachpoint="bush_\d+"[^>]*/>', "", text_of(rel))
        save(rel, re.sub(r"\n\s*<props>\s*</props>", "", text))
    for civ, (folder, meshes, medium, short) in OWN.items():
        source = text_of("art/actors/" + actor_of(civ, "long"))
        for piece, name in (("medium", medium), ("short", short)):
            mesh = f"structural/{meshes}/{name}.dae"
            actor = actor_of(civ, piece)
            if f"structures/{folder}/" not in actor:
                actor = f"structures/{folder}/wall_{'med' if piece == 'medium' else piece}.xml"
            text = derived_actor(civ, piece, mesh, source, mesh_points(mesh))
            if civ in OWN_AO:
                text = text.replace("wall_long_ao", f"wall_{piece}_ao")
            save("art/actors/" + actor, text)
            set_actor(civ, piece, actor)
    for civ in GATES:
        folder, meshes = OWN[civ][:2] if civ in OWN else ("pampas", "pampas")
        mesh = f"structural/{meshes}/wall_gate.dae"
        text = derived_actor(civ, "gate", mesh, text_of("art/actors/" + actor_of(civ, "long")), mesh_points(mesh))
        text = text.replace("</mesh>", f'</mesh>\n      <props>\n        <prop actor="{GATE_DOOR}" attachpoint="root"/>\n      </props>', 1)
        actor = f"structures/{folder}/wall_gate.xml"
        save("art/actors/" + actor, text)
        set_actor(civ, "gate", actor)
    for rel, old, new in (
            ("lencas/wall_gate", "structures/yaruma/", "structures/lencas/"),
            ("libyans/wall_gate", "structures/libyan/", "structures/libyans/"),
            ("shonas/wall_short", "</mesh>opllllllllllllll", "</mesh>"),
            ("tamiles/wall_medium", "ao/tami/wall_medium_ao.png", "ao/tami/tami_wall_medium_ao.png"),
            ("tamiles/wall_med", "ao/tami/wall_medium_ao.png", "ao/tami/tami_wall_medium_ao.png"),
            ("thracians/wall_med", "ao/thracians/wall_medium_ao.png", "ao/thracians/wall_medium.png")):
        rel = f"art/actors/structures/{rel}.xml"
        if text_of(rel):
            save(rel, text_of(rel).replace(old, new))
    rel = "art/actors/structures/chibchas/wall_gate.xml"              # the gate has its own posts
    save(rel, re.sub(r'\n\s*<prop [^>]*attachpoint="tower_0\d"/>', "", text_of(rel)))
    for civ in ("batw", "dalm"):
        rel = f"simulation/data/civs/{civ}.json"
        entry = f'"structures/{civ}/wallset_stone"'
        if entry not in text_of(rel):
            save(rel, re.sub(r'(\n\s*)"structures/wallset_palisade"', rf'\g<0>,\g<1>{entry}', text_of(rel), count=1))


def civ_pieces():
    """(civ, piece, mesh) of the walls whose size can be corrected: meshes of the mod, not made of towers."""
    for f in sorted(os.listdir(path_of("simulation/data/civs"))):
        civ = f[:-5]
        if civ in SIZES_KEPT or f"structures/{civ}/wallset_stone" not in text_of("simulation/data/civs/" + f):
            continue
        for piece in PIECES:
            if not os.path.exists(path_of(template(civ, piece))):
                continue
            mesh = re.search(r"<mesh>\s*([^<]*?)\s*</mesh>", text_of("art/actors/" + actor_of(civ, piece))).group(1)
            if os.path.exists(path_of("art/meshes/" + mesh)) and "gate_and_towers" not in mesh:
                yield civ, piece, "art/meshes/" + mesh


def chain(name):
    for part in reversed(name.split("|")):
        rel = next((r for r in (f"simulation/templates/{part}.xml", f"simulation/templates/mixins/{part}.xml") if exists(r)), None)
        if rel:
            root = ET.fromstring(text_of(rel).encode())
            yield root
            if root.get("parent"):
                yield from chain(root.get("parent"))


def sub(parent, tag):
    e = parent.find(tag)
    return ET.SubElement(parent, tag) if e is None else e


def sizes(info):
    for civ, piece, mesh in civ_pieces():
        m = info[mesh]
        name = f"structures/{civ}/wall_{piece}"
        roots = list(chain(name))
        old = float(next(r.findtext("WallPiece/Length") for r in roots if r.findtext("WallPiece/Length")))
        length = round(min(m["width"], m["upper"] if m["upper"] > 0.5 * m["width"] else 0.7 * m["width"]), 1)
        # not where the difference cannot be seen: the pieces and towers overlap a little
        if m["width"] / old >= 0.97 and m["upper"] / old <= 1.1:
            continue
        rel = template(civ, piece)
        root = ET.fromstring(text_of(rel).encode(), ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
        fp = root.find("Footprint/Square")
        if fp is None:
            inherited = next(r.find("Footprint/Square") for r in roots if r.find("Footprint/Square") is not None)
            fp = ET.SubElement(sub(root, "Footprint"), "Square", dict(inherited.attrib))
        fp.set("width", f"{length + 0.5:.1f}")
        if piece == "gate":
            parts = {}
            for r in reversed(roots):
                for e in r.findall("Obstruction/Obstructions/*"):
                    parts.setdefault(e.tag, {}).update(e.attrib)
            total = sum(float(p["width"]) for p in parts.values())
            obs = sub(sub(root, "Obstruction"), "Obstructions")
            for tag, p in parts.items():
                e = sub(obs, tag)
                e.attrib.update(p)
                e.set("width", f"{float(p['width']) * length / total:.1f}")
                e.set("x", f"{float(p['x']) * length / total:g}" if float(p["x"]) == 0 else f"{float(p['x']) * length / total:.2f}")
        else:
            st = next(r.find("Obstruction/Static") for r in roots if r.find("Obstruction/Static") is not None)
            sub(sub(root, "Obstruction"), "Static").attrib.update(dict(st.attrib, width=f"{length - 0.5:.1f}"))
        points = {}
        for r in reversed(roots):
            for p in r.findall("TurretHolder/TurretPoints/*"):
                if not isinstance(p.tag, str):
                    continue
                if p.get("disable") is not None:
                    points.pop(p.tag, None)
                else:
                    points.setdefault(p.tag, {}).update({c.tag: c.text for c in p})
        for tag, p in points.items():
            x = float(p["X"])
            if piece == "gate":
                new = round(x * length / old, 1)
                if abs(new - x) > 0.3:
                    sub(sub(sub(sub(root, "TurretHolder"), "TurretPoints"), tag), "X").text = f"{new:g}"
            elif abs(x) > length / 2 - 1:
                tp = sub(sub(root, "TurretHolder"), "TurretPoints")
                e = sub(tp, tag)
                inherited = any(r.find(f"TurretHolder/TurretPoints/{tag}") is not None for r in roots[1:])
                if inherited:
                    for c in list(e):
                        e.remove(c)
                    e.set("disable", "")
                else:
                    tp.remove(e)
        sub(sub(root, "WallPiece"), "Length").text = f"{length:g}"
        ET.indent(root, "  ")
        save(rel, '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n")
        print(f"   {civ} {piece}: {old:g} -> {length:g} (mesh {m['width']}, upper part {m['upper']})")


if __name__ == "__main__":
    if sys.argv[1] == "actors":
        actors()
    elif sys.argv[1] == "list":
        print("\n".join(sorted({mesh for _, _, mesh in civ_pieces()})))
    else:
        sizes(json.load(open(sys.argv[2])))
