#!/usr/bin/env python3
"""Put the Central Asian and Himalayan animals of Duileoga's catalog on the skirmish maps of Asia.

Works on the finished maps: whole herds of the animals that stood in for them (European wild ass, alpine
marmot, tarpan...) change species in place, so positions, resources and everything else stay the same.
The biomes of tools/import_novos_mapas.py have the same animals for maps generated from now on.

  python3 tools/place_asian_fauna.py           (running it again changes nothing on the maps already done)
"""
import math
import re
import zlib
from pathlib import Path

MAPS = Path(__file__).resolve().parent.parent / "maps/skirmishes"
# map: {animal on the map: [(new animal, share of the herds)]}; what is left of the share stays as it is
SWAPS = {
    "lago_balkhas_4p": {"wild_ass_european": [("onager", 1)], "marmot_alpine": [("marmot_tarbagan", 1)],
                        "horse": [("horse_takhi", 0.6)], "goat": [("argali", 1)], "goose_greylag": [("crane_demoiselle", 0.35)],
                        "saiga": [("bustard_great", 0.08), ("argali", 0.05)]},
    "lago_baikal_4p": {"marmot_alpine": [("marmot_tarbagan", 1)], "horse": [("horse_takhi", 0.7)], "goat": [("argali", 1)],
                       "deer_roe": [("gazelle_mongolian", 0.3), ("bustard_great", 0.06), ("crane_demoiselle", 0.05),
                                    ("crane_siberian", 0.04)], "deer_red": [("argali", 0.1)]},
    "dahistan_4p": {"wild_ass_european": [("onager", 1)], "goose_greylag": [("crane_demoiselle", 0.3), ("crane_siberian", 0.15)],
                    "saiga": [("bustard_great", 0.08)]},
    "crimea_4p": {"saiga": [("bustard_great", 0.1), ("crane_demoiselle", 0.08)]},
    "zhongyuan_4p": {"horse": [("horse_takhi", 1)], "deer_red": [("takin", 0.15), ("gazelle_mongolian", 0.25)],
                     "goose_greylag": [("crane_siberian", 0.3)]},
    "jiangnan_4p": {"egret_little": [("crane_siberian", 0.5)]},
    "saurasthra_4p": {"wild_ass_european": [("onager", 1)], "goat": [("markhor", 0.4)],
                      "flamingo_greater": [("crane_demoiselle", 0.3)]},
}
FEMALES = {"argali", "gazelle_mongolian", "chiru"}      # two of three in a herd are females
NEW = set(sum(([n for n, _ in v] for s in SWAPS.values() for v in s.values()), []))
ENTITY = re.compile(r"<Template>gaia/fauna_(\w+)</Template>(.*?)<Position x=\"([-\d.]+)\" z=\"([-\d.]+)\"", re.S)


def convert(name, table):
    path = MAPS / f"{name}.xml"
    text = path.read_text(encoding="utf-8")
    if any(f"gaia/fauna_{n}<" in text for n in NEW):
        return "already done"
    herds, last = [], None
    for m in ENTITY.finditer(text):
        kind, x, z = m[1], float(m[3]), float(m[4])
        if kind not in table:
            last = None
            continue
        if not (last and last[0] == kind and math.hypot(x - last[1], z - last[2]) < 25):
            herds.append((kind, []))
        herds[-1][1].append(m)
        last = (kind, x, z)
    changes, count = [], {}
    by_kind = {}
    for kind, members in herds:
        by_kind.setdefault(kind, []).append(members)
    for kind, groups in by_kind.items():
        # fixed pseudo-random order, so that each share is taken from all over the map
        groups.sort(key=lambda g: zlib.crc32(f"{name}{g[0][3]}{g[0][4]}".encode()))
        total, done, i = sum(map(len, groups)), 0, 0
        limit = 0
        for new, share in table[kind]:
            limit += share * total
            while i < len(groups) and done < limit - 0.5:
                for k, m in enumerate(groups[i]):
                    final = new + ("_female" if new in FEMALES and k % 3 else "")
                    changes.append((m.start(1), m.end(1), final))
                    count[final] = count.get(final, 0) + 1
                done += len(groups[i])
                i += 1
    before = text.count("<Entity ")
    for a, b, new in sorted(changes, reverse=True):
        text = text[:a] + new + text[b:]
    assert text.count("<Entity ") == before
    path.write_text(text, encoding="utf-8")
    return count


for map_name, swaps in SWAPS.items():
    print(map_name, convert(map_name, swaps))
