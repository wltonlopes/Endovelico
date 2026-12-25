#!/usr/bin/env python3
"""Generate the three Germanic civs of Duileoga's design (forum posts "Cimbrios", "Suevos", "Queruscos"):

  cimb  Cimbri    new civ
  sueb  Suebi     civ the mod already had: gets the new buildings and the units it lacked; its old unit
                  names, heroes and the old art (art/actors/structures/suebians) are kept
  cher  Cherusci  new civ

Run after tools/export_germanic_structures.py (meshes, AO maps, tools/germanic_export_info/<civ>.json) and
tools/make_germanic_emblems.py (flags, banners, emblems).

  python3 tools/make_germanic_civs.py

Structures: new meshes, gameplay of the vanilla Germans (germ) plus the cultural buildings of each civ.
Units: the actors of the vanilla Germans and of the mod's Suebi (the forum has no unit textures for these
civs), and a few new actors combined from them. Uses the helpers of tools/make_hiber_civ.py. The bonuses
that need game logic are in simulation/components/ZZ_GermanicBonuses.js.
"""
import copy
import json
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_hiber_civ as H  # noqa: E402

MOD = H.MOD
ART = {"cimb": "cimbri", "sueb": "suebi", "cher": "cherusci"}
U = "units/{civ}/"
G = "gaia/fauna_"
RANKS = "bae"


class Pub(H.Public):
    """Actors and templates of the public mod, or of this mod when it has its own."""

    def _read(self, path):
        own = MOD / path
        return ET.parse(own).getroot() if own.exists() else self.xml(path)

    def actor(self, name):
        return self._read(f"art/actors/{name}.xml")


def el(text):
    return ET.fromstring(text)


# ================================================================ structures

def T(*names):
    return [n if n.startswith("gaia/") else U + n for n in names]


ANIMALS = [G + "pig_trainable", G + "sheep_trainable"]
WALLS = ("wall_long", "wall_medium", "wall_short", "wall_tower", "wall_gate")
GENERIC = {
    "civil_centre": "Civic Center", "house": "House", "storehouse": "Storehouse", "farmstead": "Farmstead",
    "corral": "Corral", "dock": "Dock", "barracks": "Barracks", "range": "Practice Range", "stable": "Stable",
    "forge": "Forge", "temple": "Temple", "market": "Market", "sentry_tower": "Sentry Tower",
    "defense_tower": "Defense Tower", "fortress": "Fortress", "arsenal": "Siege Workshop",
    "wall_long": "Wooden Wall", "wall_medium": "Wooden Wall", "wall_short": "Wooden Wall",
    "wall_tower": "Wall Tower", "wall_gate": "Gate",
}
WEST = dict(   # names shared by the Suebi and the Cherusci
    civil_centre="Fulkasrēdaz", house="Hūsą", storehouse="Skattasfriþuz", farmstead="Kurnahūsą", field="Fuldō",
    corral="Seljǭ", dock="Habanō", barracks="Harjalagrą", range="Arhwōgardô", stable="Stallaz", forge="Smiþjǭ",
    temple="Hailagastadiz", market="Kaupôsbōþlą", outpost="Wardōz", defense_tower="Warīnīz Staupilaz",
    sentry_tower="Warjaną Staupilaz", fortress="Burgz", arsenal="Wēpnasfriþuz", wall="Walląz",
    wall_gate="Walląz Durą", wall_tower="Walląz Staupilaz")
NAMES = {
    "cimb": dict(
        civil_centre="Mōtahūsą", house="Hús", storehouse="Skammijō", farmstead="Salją", field="Felþu", corral="Hagjō",
        dock="Habnō", barracks="Harjabergaz", range="Skutą Gardaz", stable="Hrossąhús", forge="Smiðja", temple="Wīhaz",
        market="Kaupōną", outpost="Timrą Stǫpull", defense_tower="Wardō", sentry_tower="Vörðr", fortress="Borg",
        arsenal="Smiþjō", wall="Garðr", wall_gate="Hurð", wall_tower="Warða"),
    "sueb": WEST, "cher": WEST,
}
WONDER = {"cimb": ("Sanctuary", "Hörgr"), "sueb": ("Royal Palace", "Rīkijaz"), "cher": ("Assembly of the Tribes", "Þingą")}

# Trainer lists (None keeps the one of the template)
TRAIN = {
    "cimb": {
        "civil_centre": T("support_female_citizen", "support_amazon", "infantry_spearman_b", "infantry_javelineer_b",
                          "cavalry_javelineer_b", "support_wagon"),
        "house": T("support_female_citizen_house", "support_amazon"),
        "barracks": T("infantry_spearman_b", "infantry_javelineer_b", "infantry_slinger_b", "infantry_swordsman_b",
                      "champion_infantry_axeman"),
        "range": T("infantry_javelineer_b", "infantry_slinger_b"),
        "stable": T("cavalry_javelineer_b", "cavalry_spearman_b", "champion_cavalry_javelineer"),
        "corral": ANIMALS, "temple": T("support_healer_b"), "market": T("support_trader"),
        "dock": T("ship_fishing", "ship_merchant", "ship_scout", "ship_arrow"),
        "arsenal": T("siege_ram"), "fortress": [],
    },
    "sueb": {
        "civil_centre": T("support_female_citizen", "support_civilian", "infantry_spearman_b", "infantry_javelineer_b",
                          "cavalry_javelineer_b", "cavalry_scout"),
        "house": T("support_female_citizen_house"),
        "barracks": T("infantry_spearman_b", "infantry_javelineer_b", "infantry_swordsman_b", "infantry_archer_b",
                      "infantry_axeman_b", "champion_infantry_swordsman"),
        "range": T("infantry_javelineer_b", "infantry_archer_b"),
        "stable": T("cavalry_scout", "cavalry_javelineer_b", "cavalry_swordsman_b", "cavalry_spearman_b",
                    "champion_cavalry_javelineer"),
        "corral": ANIMALS + [G + "cattle_cow_trainable"], "temple": T("support_healer_b"), "market": T("support_trader"),
        "dock": T("ship_fishing", "ship_merchant", "ship_scout", "ship_arrow"),
        "arsenal": T("siege_ram", "siege_ram_covered", "siege_infantry_incendiary"),
        "fortress": T("champion_infantry_axeman", "champion_infantry", "champion_cavalry"),
    },
    "cher": {
        "civil_centre": T("support_female_citizen", "infantry_javelineer_b", "infantry_spearman_b", "cavalry_javelineer_b"),
        "house": T("support_female_citizen_house"),
        "barracks": T("infantry_javelineer_b", "infantry_spearman_b", "infantry_archer_b", "infantry_axeman_b",
                      "champion_infantry_swordsman"),
        "range": T("infantry_javelineer_b", "infantry_archer_b"),
        "stable": T("cavalry_javelineer_b", "cavalry_spearman_b", "cavalry_swordsman_b", "champion_cavalry_axeman"),
        "corral": ANIMALS, "temple": T("support_healer_b"), "market": T("support_trader"),
        "dock": T("ship_fishing", "ship_merchant", "ship_scout", "ship_arrow"),
        "arsenal": T("siege_ram"), "fortress": [],
    },
}

HALL, CITY, TOWN = "structures/hall.png", "phase_city", "phase_town"
# Cultural buildings: names, icon, cost, health, phase, visible class, tooltip, trainer, options
SPECIAL = {
    "cimb": {
        "great_hall": (("Great Hall", "Hǫll"), HALL, dict(stone=200, metal=200), 2000, TOWN, "GreatHall",
                       "Train Champions and the Prophetess.",
                       T("champion_infantry_axeman", "champion_infantry_javelineer", "champion_healer",
                         "champion_cavalry_javelineer", "champion_cavalry_swordsman"), {}),
        "assembly": (("Assembly", "Þing"), "structures/monument.png", dict(wood=200, stone=200), 2000, TOWN, "Assembly",
                     "Research the technologies of the Cimbri.", [],
                     dict(techs=["cimb/amber_monopoly", "cimb/axe_tradition", "cimb/scandinavian_piracy"])),
        "palace": (("Palace", "Salą"), "structures/palace.png", dict(stone=300, metal=300), 3000, CITY, "Palace",
                   "Train Heroes. Territory root.", T("hero_lugius", "hero_teutobod", "hero_boiorix"), dict(root=True)),
        "camp": (("Nordic Camp", "Wīk"), "structures/military_settlement.png", dict(wood=300, stone=100), 1750, TOWN,
                 "Encampment", "Train the allied warriors of the migration and wagons. Buildable in own or neutral territory. "
                 "Can be packed onto wagons and moved.",
                 T("infantry_helvetii_b", "infantry_volcae_b", "infantry_ambrones_b", "infantry_teutones_b", "support_wagon"),
                 dict(nomad=True)),
    },
    "sueb": {
        "great_hall": (("Great Hall", "Hallą"), HALL, dict(stone=200, metal=200), 2000, TOWN, "GreatHall",
                       "Train Champions.",
                       T("champion_infantry_swordsman", "champion_infantry_archer", "champion_infantry_spearman",
                         "champion_cavalry_javelineer", "champion_cavalry_spearman"), {}),
        "assembly": (("Assembly", "Þingą"), "structures/monument.png", dict(stone=300, metal=300), 3000, CITY, "Palace",
                     "Train Heroes. Territory root.",
                     T("hero_cimberius_infantry", "hero_ariovistus_infantry", "hero_maroboduus_infantry",
                       "hero_ballomar_infantry"), dict(root=True)),
        "wagon": (("Wagon Fort", "Wagnaz"), "structures/mercenary_camp.png", dict(wood=250, metal=50), 1500, TOWN,
                  "Encampment", "Research the technologies of the Suebi.", [],
                  dict(techs=["sueb/mane_support", "sueb/uriga_infantry"])),
        "village": (("Germanic Village", "Wīhsą"), "structures/military_settlement.png", dict(wood=300, stone=100), 2000,
                    TOWN, "Village", "Train the auxiliary raiders of the Suebi.",
                    T("infantry_maceman_b", "infantry_slinger_b", "infantry_harii_b", "infantry_pikeman_b"), {}),
    },
    "cher": {
        "great_hall": (("Communal House", "Hallą"), HALL, dict(stone=200, metal=200), 2000, TOWN, "GreatHall",
                       "Train Champions and the Prophetess.",
                       T("champion_infantry_swordsman", "champion_infantry_javelineer", "champion_infantry_trumpeter",
                         "champion_healer", "champion_cavalry_axeman"), {}),
        "oracle": (("Oracle", "Wōþuz"), "structures/temple_epic.png", dict(stone=300, metal=300), 3000, CITY, "Palace",
                   "Train Heroes and the Prophetess. Research the technologies of the Cherusci. Territory root.",
                   T("hero_inguiomer", "hero_segimer", "hero_arminius", "champion_healer"),
                   dict(root=True, techs=["cher/seeresses", "cher/beard_vow"])),
        "embassy": (("Germanic Embassy", "Ambahtiją"), "structures/embassy_celtic.png", dict(wood=300, stone=100), 2000,
                    TOWN, "Embassy", "Train the allied warriors and horsemen of the anti-Roman coalition.",
                    T("infantry_angrivarii_b", "infantry_marsi_b", "infantry_mattiaci_b", "infantry_chauci_b",
                      "cavalry_spearman_b", "cavalry_swordsman_b"), {}),
    },
}


def special_template(name, trainer):
    names, icon, cost, hp, phase, cls, tooltip, trainer, opt = SPECIAL[H.CIV][name]
    root = ET.Element("Entity", parent="template_structure_special_palace" if opt.get("root") else "template_structure_special")
    if opt.get("nomad"):
        root.append(el("<BuildRestrictions><Territory>own neutral</Territory></BuildRestrictions>"))
    c = ET.SubElement(root, "Cost")
    ET.SubElement(c, "BuildTime").text = "150" if phase == TOWN else "200"
    res = ET.SubElement(c, "Resources")
    if opt.get("root"):
        cost = dict(dict(stone=0, metal=0), **cost)
    for k, val in cost.items():
        ET.SubElement(res, k).text = str(val)
    root.append(el(f"<Health><Max>{hp}</Max></Health>"))
    ident = ET.SubElement(root, "Identity")
    ET.SubElement(ident, "Classes", datatype="tokens").text = "CivSpecific"
    ET.SubElement(ident, "VisibleClasses", datatype="tokens").text = ("-City Town " if phase == TOWN else "") + cls
    ET.SubElement(ident, "Icon").text = icon
    ET.SubElement(ident, "Tooltip").text = tooltip
    ET.SubElement(ET.SubElement(ident, "Requirements"), "Techs", datatype="tokens").text = \
        "-phase_city phase_town" if phase == TOWN else phase
    if opt.get("root"):
        root.append(el("<TerritoryInfluence><Root>true</Root><Radius>40</Radius><Weight>40000</Weight></TerritoryInfluence>"))
    if opt.get("nomad"):
        root.append(el("<TerritoryDecay disable=''/>"))
        root.append(el(f"""<Upgrade><Pack><Entity>units/{H.CIV}/camp_packed</Entity><Icon>units/germ/support_wagon.png</Icon>
            <Tooltip>Load the camp onto wagons to move it.</Tooltip><Time>20</Time></Pack></Upgrade>"""))
    if trainer:
        tr = ET.SubElement(root, "Trainer")
        ET.SubElement(tr, "BatchTimeModifier").text = "0.8"
        ET.SubElement(tr, "Entities", datatype="tokens", replace="").text = H.tokens(trainer)
    elif opt.get("root"):
        ET.SubElement(root, "Trainer", disable="")
    if opt.get("techs"):
        ET.SubElement(ET.SubElement(root, "Researcher"), "Technologies", datatype="tokens").text = H.tokens(opt["techs"])
    ET.SubElement(root, "ProductionQueue")
    root.append(el("<Vision><Range>40</Range></Vision>"))
    return root


PLANT_TEX = {"tree": "gaia/dead_deciduous_tree.png", "grass": "gaia/grass_field_dry_b.dds"}


def structure_actor(name, meshes, info):
    """The actor of make_hiber_civ, plus the plants (separate meshes with transparent textures)."""
    H.make_structure_actor(name, meshes, info)
    art = ART[H.CIV]
    path = MOD / f"art/actors/structures/{art}/{name}.xml"
    root = ET.parse(path).getroot()
    changed = False
    for v in root.iter("variant"):
        m = v.get("name")
        for kind in (info[m]["plants"] if m in meshes else []):
            prop = f"props/structures/{art}/{m}_{kind}.xml"
            p = el(f"""<actor version="1"><castshadow/><group><variant frequency="1" name="Base">
                <mesh>structural/{art}/{m}_{kind}.dae</mesh>
                <textures><texture file="{PLANT_TEX[kind]}" name="baseTex"/></textures></variant></group>
                <material>basic_trans.xml</material></actor>""")
            H.write_xml(p, MOD / f"art/actors/{prop}")
            ps = v.find("props")
            if ps is None:
                ps = ET.SubElement(v, "props")
            ET.SubElement(ps, "prop", actor=prop, attachpoint="root")
            changed = True
    if changed:
        H.write_xml(root, path)


def make_structures(pub, info):
    civ, names = H.CIV, NAMES[H.CIV]
    n = 0
    for name, generic in GENERIC.items():
        meshes = [f"house_{x}" for x in "abcd"] if name == "house" else [name]
        if any(m not in info for m in meshes):
            print("skip", civ, name)
            continue
        spec = names.get(name, names["wall"])
        structure_actor(name, meshes, info)
        H.make_structure(pub, name, f"germ/{name}", meshes, (generic, spec), TRAIN[civ].get(name), info)
        n += 1
    structure_actor("wonder", ["wonder"], info)
    H.make_structure(pub, "wonder", "germ/wonder", ["wonder"], WONDER[civ], None, info)
    for name, data in SPECIAL[civ].items():
        structure_actor(name, [name], info)
        H.make_structure(pub, name, "special", [name], data[0], None, info)
        n += 1
    out = MOD / f"simulation/templates/structures/{civ}"
    # details that differ from the vanilla Germans
    p = out / "civil_centre.xml"
    root = ET.parse(p).getroot()
    r = root.find("Researcher")                   # "resettlement" is only for the vanilla Germans
    if r is not None:
        root.remove(r)
    H.write_xml(root, p)
    if civ == "sueb":                             # tech the old Suebian dock had
        p = out / "dock.xml"
        root = ET.parse(p).getroot()
        root.append(el('<Researcher><Technologies datatype="tokens">fishing_culture</Technologies></Researcher>'))
        H.write_xml(root, p)
    for base in ("field", "outpost"):
        root = copy.deepcopy(pub.template(f"structures/germ/{base}"))
        ident = H.sub(root, "Identity")
        H.sub(ident, "Civ", civ)
        H.sub(ident, "SpecificName", names[base])
        H.write_xml(root, out / f"{base}.xml")
    H.write_xml(el(f"""<Entity parent="template_wallset">
  <Identity><Civ>{civ}</Civ><SpecificName>{names['wall']}</SpecificName></Identity>
  <WallSet><Templates>
      <Tower>structures/{civ}/wall_tower</Tower>
      <Gate>structures/{civ}/wall_gate</Gate>
      <WallLong>structures/{civ}/wall_long</WallLong>
      <WallMedium>structures/{civ}/wall_medium</WallMedium>
      <WallShort>structures/{civ}/wall_short</WallShort>
    </Templates><MaxTowerOverlap>0.90</MaxTowerOverlap><MinTowerOverlap>0.05</MinTowerOverlap></WallSet>
</Entity>"""), out / "wallset_stone.xml")
    return n + 4


# ================================================================ new unit actors

PONY, BEARD = "props/units/heads/germ_01_ponytails.xml", "props/units/heads/germ_02_beards.xml"
PANTS = [f"skeletal/gaul/pants_basic_0{k}.png" for k in range(1, 7)]
SHIRTS = [f"skeletal/germans/basic/shirt2{k}.png" for k in "abc"]
DRESS = [f"skeletal/germans/female/a_0{k}.png" for k in range(1, 6)]
AXE = "props/units/weapons/xion_axe.xml"
CSWORD = "props/units/weapons/csword.xml"


def edit_actor(path, fn):
    p = MOD / f"art/actors/{path}"
    root = ET.parse(p).getroot()
    fn(root)
    H.write_xml(root, p)


def pikemen(pub):
    for r in RANKS:
        basic = r == "b"
        H.retexture(pub, f"units/kushites/infantry_pikeman_{r}", f"infantry_pikeman_{r}", PANTS if basic else SHIRTS,
                    "skeletal/new/m_pants.dae" if basic else "skeletal/new/m_pants_tunic_long.dae",
                    head=PONY if basic else BEARD, shields=None, drop=("helmet", "armpad_L"))


def cavalry_swordsmen(pub):
    art = ART[H.CIV]
    for r in RANKS:
        H.retexture(pub, f"units/gauls/cavalry_swordsman_{r}_r", f"cavalry_swordsman_{r}_r", head=PONY, shields=None, drop=())
        H.retexture(pub, f"units/gauls/cavalry_swordsman_{r}_m", f"cavalry_swordsman_{r}_m", head=None, shields=None, drop=(),
                    swap={f"units/gauls/cavalry_swordsman_{r}_r.xml": f"units/{art}/cavalry_swordsman_{r}_r.xml"})


def make_new_actors(pub):
    civ, art = H.CIV, ART[H.CIV]
    if civ == "cimb":
        # the Ambronian women of Aquae Sextiae: dress and head of the women, axe and moves of the axemen
        H.retexture(pub, "units/suebians/infantry_axeman_a", "amazon", DRESS, "skeletal/new/f_dress.dae",
                    head="props/units/heads/new/head_female_celt.xml", shields=None, drop=())
    if civ == "sueb":
        pikemen(pub)
        cavalry_swordsmen(pub)
        H.retexture(pub, "units/lencas/infantry_incendiary", "infantry_incendiary", PANTS, "skeletal/new/m_pants.dae",
                    head=PONY, shields=(), drop=("helmet",))
    if civ == "cher":
        pikemen(pub)
        cavalry_swordsmen(pub)
        # two-handed axe: no shield, two-handed sword moves
        for r in RANKS:
            path = H.retexture(pub, f"units/suebians/infantry_axeman_{r}", f"infantry_axeman_{r}", head=PONY, shields=(),
                               drop=(), swap={AXE: "props/units/weapons/kush_axe_twohanded.xml"})

            def two_hands(root):
                for v in root.iter("variant"):
                    if "base_axeman" in (v.get("file") or ""):
                        v.set("file", "biped/base_swordsman_2hand_relax.xml")
                        v.set("name", "Two-Handed-Relax")
            edit_actor(path, two_hands)
        H.retexture(pub, "units/gauls/infantry_carnyx_c", "infantry_lur_c", head=BEARD, shields=None, drop=(),
                    swap={CSWORD: AXE, "props/units/weapons/sheath_celt_iron_e.xml": None})
        rider = H.retexture(pub, "units/suebians/cavalry_swordsman_c_r", "cavalry_axeman_c_r", head=BEARD, shields=None,
                            drop=(), swap={CSWORD: AXE, "props/units/weapons/sheath_celt_iron_e.xml": None})
        H.retexture(pub, "units/suebians/cavalry_swordsman_c_m", "cavalry_axeman_c_m", head=None, shields=None, drop=(),
                    swap={"units/germans/cavalry_swordsman_c_r.xml": rider, "units/suebians/cavalry_swordsman_c_r.xml": rider})
    return art


# ================================================================ unit templates

INF, CAV, CH = "template_unit_infantry_", "template_unit_cavalry_", "template_unit_champion_"
GE, SU = "units/germans/", "units/suebians/"
# name: (parent, generic, specific, icon, actor, phase); "{r}" in the actor = rank, ranked units end in _b
NEW_UNITS = {
    "cimb": {
        "infantry_spearman_b": (INF + "melee_spearman", "Cimbrian Spearman", "Kimbrōz Gaizaharjaz",
                                "units/germ/infantry_spearman.png", GE + "infantry_spearman_{r}", None),
        "infantry_javelineer_b": (INF + "ranged_javelineer", "Cimbrian Skirmisher", "Kimbrōz Speruwraz",
                                  "units/germ/infantry_javelineer.png", GE + "infantry_javelinist_{r}", None),
        "infantry_slinger_b": (INF + "ranged_slinger", "Cimbrian Slinger", "Kimbrōz Slingārijaz",
                               "units/germ/infantry_slinger.png", GE + "infantry_slinger_{r}", None),
        "infantry_swordsman_b": (INF + "melee_swordsman", "Cimbrian Swordsman", "Kimbrōz Mēkijaz",
                                 "units/germ/infantry_swordsman.png", GE + "infantry_swordsman_{r}", TOWN),
        "infantry_helvetii_b": (INF + "melee_swordsman", "Helvetian Warrior", "Eluētijōz Wigô",
                                "units/gaul/infantry_swordsman.png", "units/gauls/infantry_swordsman_{r}", TOWN),
        "infantry_volcae_b": (INF + "ranged_archer", "Volcae Archer", "Walhaz Wigô",
                              "units/gaul/infantry_javelinist.png", SU + "infantry_archer_{r}", TOWN),
        "infantry_ambrones_b": (INF + "melee_axeman", "Ambronian Warrior", "Ambrōniz Wigô",
                                "units/germ/infantry_axeman.png", SU + "infantry_axeman_{r}", TOWN),
        "infantry_teutones_b": (INF + "melee_maceman", "Teutonic Warrior", "Þeudōnōz Wigô",
                                "units/germ/infantry_clubman.png", GE + "infantry_clubman", TOWN),
        "cavalry_javelineer_b": (CAV + "ranged_javelineer", "Cimbrian Mounted Skirmisher", "Kimbrōz Ridjô Framjōwraz",
                                 "units/germ/cavalry_javelineer.png", GE + "cavalry_javelinist_{r}_m", None),
        "cavalry_spearman_b": (CAV + "melee_spearman", "Cimbrian Mounted Spearman", "Kimbrōz Ridjô Þramjawraz",
                               "units/germ/cavalry_spearman.png", GE + "cavalry_spearman_{r}_m", TOWN),
        "champion_infantry_axeman": (CH + "infantry_axeman", "Cimbrian Champion", "Kimbrōz Harjatugô",
                                     "units/germ/champion_infantry_axeman.png", GE + "infantry_axeman_c", CITY),
        "champion_infantry_javelineer": (CH + "infantry_javelineer", "Cimbrian Aristocrat", "Kimbrōz Aþulijaz",
                                         "units/germ/infantry_javelineer.png", GE + "infantry_javelinist_e", CITY),
        "champion_cavalry_javelineer": (CH + "cavalry_javelineer", "Cimbrian Champion Horseman", "Ridjô Harjatugô",
                                        "units/germ/cavalry_javelineer.png", GE + "cavalry_javelinist_e_m", CITY),
        "champion_cavalry_swordsman": (CH + "cavalry_swordsman", "Cimbrian Noble Horseman", "Ridjô Aþulijaz",
                                       "units/germ/champion_cavalry.png", GE + "cavalry_swordsman_c_m", CITY),
    },
    "sueb": {
        "infantry_swordsman_b": (INF + "melee_swordsman", "Suebian Swordsman", "Swēbōz Swerdaharjaz",
                                 "units/germ/infantry_swordsman.png", SU + "infantry_swordsman_{r}", TOWN),
        "infantry_archer_b": (INF + "ranged_archer", "Suebian Archer", "Swēbōz Skutjanzharjaz",
                              "units/sueb/infantry_javelineer.png", SU + "infantry_archer_{r}", TOWN),
        "infantry_maceman_b": (INF + "melee_maceman", "Germanic Raider", "Raubārijaz",
                               "units/sueb/infantry_clubman.png", SU + "infantry_clubman", TOWN),
        "infantry_harii_b": (INF + "melee_axeman", "Harii Ambusher", "Mukārijaz",
                             "units/sueb/merc_infantry_1.png", SU + "infantry_axeman_{r}", TOWN),
        "infantry_pikeman_b": (INF + "melee_pikeman", "Germanic Invader", "Harjagastiz",
                               "units/sueb/infantry_spearman.png", "units/suebi/infantry_pikeman_{r}", TOWN),
        "cavalry_swordsman_b": (CAV + "melee_swordsman", "Suebian Mounted Swordsman", "Swēbōz Swerdaridjô",
                                "units/sueb/cavalry_spearman.png", "units/suebi/cavalry_swordsman_{r}_m", TOWN),
        "champion_infantry_swordsman": (CH + "infantry_swordsman", "Gothic Champion", "Gutōz Aulingaz",
                                        "units/sueb/champion_infantry_swordsman.png", SU + "infantry_swordsman_c", CITY),
        "champion_infantry_archer": (CH + "infantry_archer", "Vandal Champion", "Wandilaz Aulingaz",
                                     "units/sueb/merc_infantry_2.png", SU + "infantry_archer_e", CITY),
        "champion_infantry_spearman": (CH + "infantry_spearman", "Quadi Champion", "Hwatjanaz Aulingaz",
                                       "units/sueb/infantry_spearman.png", SU + "infantry_spearman_c", CITY),
        "champion_cavalry_javelineer": (CH + "cavalry_javelineer", "Semnones Champion", "Semnaniz Haliþaridaʀ",
                                        "units/sueb/cavalry_javelineer.png", SU + "cavalry_javelinist_e_m", CITY),
        "champion_cavalry_spearman": (CH + "cavalry_spearman", "Marcomanni Champion", "Markamannōz Haliþaridaʀ",
                                      "units/sueb/champion_cavalry.png", SU + "cavalry_spearman_c_m", CITY),
    },
    "cher": {
        "infantry_javelineer_b": (INF + "ranged_javelineer", "Cheruscan Skirmisher", "Herutskīz Darōþuzharjaz",
                                  "units/sueb/infantry_javelineer.png", SU + "infantry_javelinist_{r}", None),
        "infantry_spearman_b": (INF + "melee_spearman", "Cheruscan Spearman", "Herutskīz Gaizazharjaz",
                                "units/sueb/infantry_spearman.png", SU + "infantry_spearman_{r}", None),
        "infantry_archer_b": (INF + "ranged_archer", "Cheruscan Archer", "Herutskīz Skutjanzharjaz",
                              "units/germ/infantry_javelineer.png", SU + "infantry_archer_{r}", TOWN),
        "infantry_axeman_b": (INF + "melee_axeman", "Cheruscan Axeman", "Herutskīz Biljąharjaz",
                              "units/germ/infantry_axeman.png", "units/cherusci/infantry_axeman_{r}", TOWN),
        "infantry_angrivarii_b": (INF + "ranged_slinger", "Angrivarii Slinger", "Angrawarjaz Slingwǭharjaz",
                                  "units/germ/infantry_slinger.png", SU + "infantry_slinger_{r}", TOWN),
        "infantry_marsi_b": (INF + "melee_swordsman", "Marsi Swordsman", "Marsiz Swerdaharjaz",
                             "units/germ/infantry_swordsman.png", SU + "infantry_swordsman_{r}", TOWN),
        "infantry_mattiaci_b": (INF + "melee_maceman", "Mattiaci Clubman", "Matjakōz Klumbōnharjaz",
                                "units/sueb/infantry_clubman.png", SU + "infantry_clubman", TOWN),
        "infantry_chauci_b": (INF + "melee_pikeman", "Chauci Pikeman", "Xabukaz Pīkazharjaz",
                              "units/germ/infantry_spearman.png", "units/cherusci/infantry_pikeman_{r}", TOWN),
        "cavalry_javelineer_b": (CAV + "ranged_javelineer", "Cheruscan Mounted Skirmisher", "Heruskōz Darōþuzridjô",
                                 "units/sueb/cavalry_javelineer.png", SU + "cavalry_javelinist_{r}_m", None),
        "cavalry_spearman_b": (CAV + "melee_spearman", "Tencteri Horseman", "Þenhteraz Gaizazridjô",
                               "units/sueb/cavalry_spearman.png", SU + "cavalry_spearman_{r}_m", TOWN),
        "cavalry_swordsman_b": (CAV + "melee_swordsman", "Usipetes Horseman", "Gōdamarhaz Swerdaridjô",
                                "units/germ/cavalry_spearman.png", "units/cherusci/cavalry_swordsman_{r}_m", TOWN),
        "champion_infantry_swordsman": (CH + "infantry_swordsman", "Cheruscan Aristocrat", "Heruskōz Aþulijaz",
                                        "units/germ/champion_infantry_swordsman.png", SU + "infantry_swordsman_c", CITY),
        "champion_infantry_javelineer": (CH + "infantry_javelineer", "Chatti Envoy", "Xattīz Ragin",
                                         "units/sueb/infantry_javelineer.png", SU + "infantry_javelinist_e", CITY),
        "champion_infantry_trumpeter": (CH + "infantry_trumpeter", "Sicambrian Lur Bearer", "Sukambōz Haurnjô",
                                        "units/gaul/champion_swordsman_carnyx.png", "units/cherusci/infantry_lur_c", CITY),
        "champion_cavalry_axeman": (CH + "cavalry_axeman", "Cheruscan Champion Horseman", "Heruskōz Haliþaridjô",
                                    "units/germ/champion_cavalry.png", "units/cherusci/cavalry_axeman_c_m", CITY),
    },
}
CULT = {"cimb": GE, "sueb": SU, "cher": SU}
# units of the vanilla Germans, wrapped: name: {civ: (generic, specific)}
WRAPPED = {
    "support_healer_b": {"cimb": ("Cimbrian Priest", "Gudijô"), "sueb": ("Suebian Priest", "Gudjô"),
                         "cher": ("Cheruscan Priest", "Völva")},
    "support_trader": {"cimb": ("Cimbrian Trader", "Kaupaz"), "sueb": ("Suebian Trader", "Kaupô"),
                       "cher": ("Cheruscan Trader", "Kaupô")},
    "ship_fishing": {"cimb": ("Cimbrian Fishing Boat", "Kuggō"), "cher": ("Frisian Fishing Boat", "Frīsô Fiskārijaz")},
    "ship_merchant": {"cimb": ("Cimbrian Merchantman", "Nōtz"), "cher": ("Chamavi Merchantman", "Hamawiz Skipą")},
    "ship_arrow": {"cimb": ("Cimbrian Warship", "Skipąwraz"), "cher": ("Batavian Warship", "Batawjō Harjazskipą")},
    "ship_scout": {"cimb": (None, None), "cher": (None, None)},
    "siege_ram": {"cimb": ("Log Ram", "Rammaztrewą"), "cher": ("Log Ram", "Rammabagmaz")},
    "champion_healer": {"cimb": ("Prophetess", "Wōđanaz"), "cher": ("Bructeri Prophetess", "Bruhtiwarjaz Frōdaz")},
    "hero_lugius": {"cimb": ("Lugius", "Lugijaz")},
    "hero_teutobod": {"cimb": ("Teutobod", "Þeudōbudô")},
    "hero_boiorix": {"cimb": ("Boiorix", "Bajārīks")},
    "support_civilian": {"cimb": ("Cimbrian Freeman", "Būraz"), "cher": ("Cheruscan Freeman", "Būraz")},
    "support_civilian_house": {"cimb": ("Cimbrian Freeman", "Būraz"), "cher": ("Cheruscan Freeman", "Būraz")},
}
WOMAN = {"cimb": ("Cimbrian Woman", "Kimbrōz Kwenōn"), "sueb": ("Suebian Woman", "Swēbōz Wībą"),
         "cher": ("Cheruscan Woman", "Heruskaz Wībą")}
HERO_AURA = "units/heroes/"
HEROES = {   # (parent, generic, specific, icon, actor, auras)
    "sueb": {},
    "cher": {
        "hero_inguiomer": ("template_unit_hero_infantry_swordsman", "Inguiomer", "Ingwjamēraz", "units/germ/hero_teutobod.png",
                           SU + "hero_infantry_swordsman_teutobod", ["germ_hero_teutobod_1"]),
        "hero_segimer": ("template_unit_hero_cavalry_swordsman", "Segimer", "Sigimariz", "units/germ/hero_boiorix.png",
                         SU + "hero_cavalry_swordsman_boiorix_m", ["germ_hero_boiorix_1"]),
        "hero_arminius": ("template_unit_hero_cavalry_swordsman", "Arminius", "Irminaz", "units/sueb/hero_arminius.png",
                          SU + "hero_cavalry_swordsman_arminius_m", ["iber_hero_viriato_1", "germ_hero_lugius_2"]),
    },
}


def ident(root, generic=None, specific=None, icon=None, group=None):
    return H.identity(root, generic, specific, icon, group)


def visual(root, actor):
    ET.SubElement(ET.SubElement(root, "VisualActor"), "Actor").text = actor + ".xml"


def requires(identity, phase):
    if phase:
        ET.SubElement(ET.SubElement(identity, "Requirements"), "Techs", datatype="tokens").text = phase


def make_units(pub):
    civ, art = H.CIV, ART[H.CIV]
    out = MOD / f"simulation/templates/units/{civ}"
    written = []

    def save(root, name):
        H.write_xml(root, out / f"{name}.xml")
        written.append(name)

    for name, (parent, gen, spec, icon, actor, phase) in NEW_UNITS[civ].items():
        ranked = name.endswith("_b")
        root = H.unit_root(parent)
        if name == "infantry_harii_b":
            root.append(el('<Auras datatype="tokens">units/sueb/harii_night</Auras>'))
        requires(ident(root, gen, spec, icon, f"units/{civ}/{name}" if ranked else None), phase)
        if ranked:
            root.append(el(f"<Promotion><Entity>units/{civ}/{name[:-2]}_a</Entity></Promotion>"))
        visual(root, actor.replace("{r}", "b"))
        save(root, name)
        if not ranked:
            continue
        for r, rank, nxt in (("a", "Advanced", "e"), ("e", "Elite", None)):
            root = H.unit_root(f"units/{civ}/{name[:-2]}_{'b' if r == 'a' else 'a'}")
            root.append(el(f"<Identity><Rank>{rank}</Rank></Identity>"))
            root.append(el(f"<Promotion><Entity>units/{civ}/{name[:-2]}_e</Entity></Promotion>" if nxt else
                           "<Promotion disable=''/>"))
            if "{r}" in actor:
                visual(root, actor.replace("{r}", r))
            save(root, f"{name[:-2]}_{r}")

    for name, civs in WRAPPED.items():
        if civ not in civs or (civ == "sueb" and (out / f"{name}.xml").exists()):
            continue
        ranks = [name] + ([name[:-1] + "a", name[:-1] + "e"] if name.endswith("_b") else [])
        for n in ranks:
            src = pub.template(f"units/germ/{n}")
            root = H.unit_root(f"units/germ/{n}")
            i = ident(root, *civs[civ], None, f"units/{civ}/{name}" if len(ranks) > 1 else None)
            if n == "champion_healer":
                ET.SubElement(i, "Tooltip").text = "Heal units. Weakens enemies and inspires warriors nearby."
            prom = src.find("Promotion/Entity")
            if prom is not None:
                root.append(el(f"<Promotion><Entity>{prom.text.replace('units/germ/', f'units/{civ}/')}</Entity></Promotion>"))
            actor = src.find("VisualActor/Actor")
            if civ != "cimb" and actor is not None:       # Suebian look when the mod has that actor
                own = actor.text.replace("units/germans/", SU)
                if own != actor.text and (MOD / "art/actors" / own.replace("{phenotype}", "male")).exists():
                    visual(root, own[:-4])
            save(root, n)

    # women
    for name in ("support_female_citizen", "support_female_citizen_house"):
        root = H.unit_root("template_unit_support_female_citizen" if not name.endswith("house") else
                           f"units/{civ}/support_female_citizen")
        if name.endswith("house"):
            root.append(el("<Cost><BuildTime>30</BuildTime></Cost>"))
            root.append(el('<Identity><Requirements><Techs datatype="tokens">unlock_civilians_house_generic</Techs></Requirements></Identity>'))
        else:
            if civ == "cimb":
                root.append(el('<Auras datatype="tokens">units/cimb/female_spirit</Auras>'))
            ident(root, *WOMAN[civ], "units/celt/support_female_citizen.png")
            visual(root, CULT[civ] + "citizen_female")
        save(root, name)
    if civ == "cimb":
        root = H.unit_root("template_unit_infantry_melee_axeman")
        root.append(el('<Auras datatype="tokens">units/cimb/female_spirit</Auras>'))
        i = ident(root, "Ambronian Amazon", "Ambrōniz Kwenōn", "units/celt/support_female_citizen.png")
        i.insert(0, el("<Phenotype>female</Phenotype>"))
        ET.SubElement(i, "Classes", datatype="tokens").text = "FemaleCitizen"
        ET.SubElement(i, "Tooltip").text = "The women of the Ambrones took up axes and swords to defend the wagons."
        requires(i, TOWN)
        root.append(el("<Promotion disable=''/>"))
        visual(root, f"units/{art}/amazon")
        save(root, "support_amazon")
        root = H.unit_root("template_unit_support_wagon")
        root.append(el("<Cost><Resources><food>25</food><wood>50</wood></Resources></Cost>"))
        ident(root, "Cimbrian Wagon", "Waǵnaz", "units/germ/support_wagon.png")
        visual(root, "structures/germans/wagon")
        save(root, "support_wagon")
        # the Nordic camp on the move
        root = H.unit_root("template_unit_support_wagon")
        root.append(el("<Cost><BuildTime>150</BuildTime><Resources><food>0</food><wood>300</wood><stone>100</stone></Resources></Cost>"))
        root.append(el("<Health><Max>1000</Max></Health>"))
        i = ident(root, "Nordic Camp (packed)", "Wīk", "units/germ/support_wagon_covered.png")
        ET.SubElement(i, "Tooltip").text = "Unload to raise the Nordic Camp here."
        root.append(el("<Population><Bonus>0</Bonus></Population>"))
        root.append(el(f"""<Upgrade><Unpack><Entity>structures/{civ}/camp</Entity><Tooltip>Raise the Nordic Camp.</Tooltip>
            <Time>20</Time></Unpack></Upgrade>"""))
        visual(root, "structures/germans/wagon_house")
        save(root, "camp_packed")
    if civ == "sueb":
        root = el(f"""<Entity parent="template_unit_siege_incendiary">
  <Identity><Civ>sueb</Civ><Classes datatype="tokens">Siege</Classes><GenericName>Torch Bearer</GenericName>
    <SpecificName>Harjazbrandaz</SpecificName><Icon>units/sueb/infantry_clubman.png</Icon>
    <Requirements><Techs datatype="tokens">phase_town</Techs></Requirements></Identity>
  <Promotion disable=""/>
</Entity>""")
        visual(root, "units/suebi/infantry_incendiary")
        save(root, "siege_infantry_incendiary")
        # Cimberius, built like the other heroes of the mod's Suebi (on foot, can mount)
        for kind in ("infantry", "mounted"):
            src = ET.parse(out / f"hero_maroboduus_{kind}.xml").getroot()
            i = src.find("Identity")
            i.find("GenericName").text, i.find("SpecificName").text = "Cimberius", "Kimbraharjaz"
            i.find("Icon").text = "units/germ/hero_lugius.png"
            src.find("Auras").text = HERO_AURA + "germ_hero_lugius_1"
            up = src.find("Upgrade/Mount")
            if up is not None:
                up.find("Entity").text = "units/sueb/hero_cimberius_mounted"
                up.find("Tooltip").text = "This gives Cimberius his War Horse, with trample effects and greater health."
            src.find("VisualActor/Actor").text = SU + ("hero_infantry_swordsman_lugius.xml" if kind == "infantry" else
                                                       "hero_cavalry_swordsman_lugius_m.xml")
            save(src, f"hero_cimberius_{kind}")
    for name, (parent, gen, spec, icon, actor, auras) in HEROES.get(civ, {}).items():
        root = H.unit_root(parent)
        a = ET.SubElement(root, "Auras", datatype="tokens")
        a.text = H.tokens([HERO_AURA + x for x in auras])
        ident(root, gen, spec, icon)
        visual(root, actor)
        save(root, name)
    if civ != "sueb":
        root = H.unit_root("units/germ/cavalry_scout")
        ident(root)
        save(root, "cavalry_scout")
        root = H.unit_root("template_unit_catafalque")
        ident(root, {"cimb": "Cimbrian Catafalque", "cher": "Cheruscan Catafalque"}[civ])
        save(root, "catafalque")
    return written


# ================================================================ bonuses

ATTACK = [f"Attack/{t}/Damage/{d}" for t in ("Melee", "Ranged") for d in ("Hack", "Pierce", "Crush")]
ICON = "art/textures/ui/session/auras/"


def write_json(path, data):
    p = MOD / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent="\t", ensure_ascii=False) + "\n", encoding="utf-8")


def mods(values, **op):
    return [dict(value=v, **op) for v in values]


TEAM = {   # team bonuses: aura name, description, affects, modifications (empty: ZZ_GermanicBonuses.js)
    "cimb": [("migration", "Migration", "Wagons +10% movement speed.", ["Wagon"], mods(["UnitMotion/WalkSpeed"], multiply=1.1)),
             ("nordic_camp", "Nordic Camp", "Nomadic buildings and siege engines pack and unpack 15% faster.",
              ["Structure", "Wagon", "Siege"], mods(["Pack/Time"], multiply=0.85)
              + [dict(value="Upgrade/Time", multiply=0.85, affects=c)
                 for c in ("Encampment", "Wagon", "Storehouse", "Farmstead")])],
    "sueb": [("confederation", "Suebian Confederation", "Units −5% training time for each Civic Center you own (up to −40%).",
              ["Unit"], []),
             ("ambush", "Germanic Ambush", "Units +10% damage against units that are fleeing, gathering or building.", ["Unit"], [])],
    "cher": [("laagers", "Laagers", "Wagon forts and encampments +1.5 hack, pierce and crush resistance levels (15% less damage).",
              ["Encampment"], mods([f"Resistance/Entity/Damage/{d}" for d in ("Hack", "Pierce", "Crush")], add=1.5)),
             ("herzog", "Herzog", "Heroes attack 15% faster.", ["Hero"],
              mods(["Attack/Melee/RepeatTime", "Attack/Ranged/RepeatTime"], multiply=0.87))],
}


def tech(civ, name, generic, specific, description, cost, icon, tooltip, modifications=()):
    write_json(f"simulation/data/technologies/{civ}/{name}.json", {
        "genericName": generic, "specificName": specific, "description": description, "cost": cost,
        "requirements": {"tech": "phase_town"}, "requirementsTooltip": "Unlocked in Town Phase.", "icon": icon,
        "researchTime": 45, "tooltip": tooltip, "modifications": list(modifications),
        "soundComplete": "interface/alarm/alarm_upgradearmory.xml"})


def make_bonuses():
    civ = H.CIV
    for key, name, desc, affects, modifications in TEAM[civ]:
        write_json(f"simulation/data/auras/teambonuses/{civ}_player_teambonus_{key}.json", {
            "type": "global", "affects": affects, "affectedPlayers": ["MutualAlly"], "modifications": modifications,
            "auraName": name, "auraDescription": desc})
    if civ == "cimb":
        write_json("simulation/data/auras/units/cimb/female_spirit.json", {
            "type": "range", "radius": 30, "affects": ["Soldier"], "modifications": mods(ATTACK, multiply=1.1),
            "auraName": "Spirit of the Women", "auraDescription": "Soldiers +10% attack damage.",
            "overlayIcon": ICON + "attack_bonus.png"})
        tech(civ, "amber_monopoly", "Amber Monopoly", "Glēsą", "The amber of the Jutland shores travelled as far as the "
             "Mediterranean, and the peoples of the coast held its trade.", dict(food=200, metal=200), "trade_routes.png",
             "Traders +10% trade gain.", [dict(value="Trader/GainMultiplier", multiply=1.1, affects="Trader")])
        tech(civ, "axe_tradition", "Axe Tradition", "Akwisī", "The axe was the tool and the weapon of the North since the "
             "Battle Axe cultures.", dict(wood=200, metal=300), "battle_axe.png", "Axemen +10% attack damage.",
             mods(ATTACK[:3], multiply=1.1, affects="Axeman"))
        tech(civ, "scandinavian_piracy", "Scandinavian Piracy", "Wīkingō", "Raiders from the northern seas took farms and "
             "villages before a defence could be raised.", dict(food=300, metal=150), "ship_ram.png",
             "Soldiers +10% capture attack.", [dict(value="Attack/Capture/Capture", multiply=1.1, affects="Soldier")])
    if civ == "sueb":
        write_json("simulation/data/auras/units/sueb/harii_night.json", {
            "type": "range", "radius": 90, "affects": ["Unit"], "affectedPlayers": ["Enemy"],
            "modifications": [dict(value="Vision/Range", multiply=0.5)],
            "auraName": "Nigra Scuta, Tincta Corpora", "auraDescription": "The Harii fight at night with black shields and "
            "painted bodies. Enemy units −50% vision range.", "overlayIcon": ICON + "fear.png"})
        tech(civ, "mane_support", "Holding the Manes", "Manō", "Young warriors on foot ran among the horsemen, holding on to "
             "the manes of the horses.", dict(food=300, metal=200), "horse_rider.png",
             "Infantry +10% movement speed while in a formation with cavalry.")
        tech(civ, "uriga_infantry", "Uriga Infantry", "Uriga", "Each horseman chose a fast and brave foot soldier who "
             "fought at his side.", dict(food=300, wood=200, metal=200), "horse_trainer.png",
             "When you train a cavalry unit, a random light infantry unit comes with it at half its cost.")
    if civ == "cher":
        tech(civ, "seeresses", "Seeresses", "Seþōz", "The Germans believed that there was something sacred and prophetic in "
             "women, and the wise women knew the healing herbs.", dict(food=200, metal=100), "feminine_mystique.png",
             "Women heal themselves: +1 health per second, 50% faster (+1.5) when idle.",
             [dict(value="Health/RegenRate", add=1, affects="FemaleCitizen"),
              dict(value="Health/IdleRegenRate", add=0.5, affects="FemaleCitizen")])
        tech(civ, "beard_vow", "Vow of the Beard and Hair", "Bardaz", "The young warriors let hair and beard grow until they "
             "had killed their first enemy.", dict(food=300, metal=200), "skull_swords.png",
             "Units that have killed their first enemy gain ranks 50% faster.")


# ================================================================ civ data

BONUSES = {
    "cimb": [("Furor Teutonicus", "The onslaught of the Cimbri and the Teutones terrified the Roman legions.",
              "The first strike of a Champion against each enemy deals +15% damage."),
             ("Spirit of the Women", "The women stood on the wagons behind the battle line and urged on the warriors.",
              "Soldiers near women +10% attack damage.")],
    "sueb": [("Cuneus", "The Germanic tribes charged in a wedge, with kinsmen side by side.",
              "The first strike of a soldier in formation against each enemy deals +15% damage."),
             ("Nigra Scuta, Tincta Corpora", "The Harii blackened their shields, dyed their bodies and chose dark nights for battle.",
              "Enemy units near the Harii −50% vision range.")],
    "cher": [("Comitatus", "A Germanic leader was followed by a retinue sworn to fight and die at his side.",
              "Each Hero you train brings a retinue of 10 light infantry."),
             ("Seers", "Priests and prophetesses read the will of the gods in the runes and the flight of the birds.",
              "While you have a priest, you see the enemy temples, priests and heroes.")],
}
PLAYER = {
    "cimb": ("Cimbri", "Kimbrōz", "The Cimbri came from Jutland, in the north of modern Denmark. In the late 2nd century BC, joined by the Teutones and the Ambrones and later by the Celtic Tigurini, they wandered through Gaul, Hispania and Noricum and destroyed several Roman armies, the greatest at Arausio in 105 BC. Gaius Marius defeated the Teutones and the Ambrones at Aquae Sextiae in 102 BC and the Cimbri at Vercellae in 101 BC."),
    "sueb": None,
    "cher": ("Cherusci", "Heruskōz", "The Cherusci lived between the Weser and the Elbe, in the north of modern Germany. Under Arminius, son of Segimer, they led the coalition of tribes that destroyed three Roman legions in the Teutoburg Forest in AD 9 and ended the Roman plans of conquest beyond the Rhine. Feuds between his kinsmen, some of them friends of Rome, later weakened the tribe."),
}
AI = {
    "cimb": ["Boiorix", "Lugius", "Claodicus", "Caesorix", "Teutobod", "Divico", "Oenomaus", "Castus", "Gannicus",
             "Ambiorix", "Indutiomarus"],
    "sueb": ["Ariovistus", "Cimberius", "Nasua", "Maroboduus", "Catualda", "Vannius", "Sido", "Vangio", "Masyos"],
    "cher": ["Arminius", "Segimer", "Inguiomer", "Thusnelda", "Chariomerus", "Catumerus", "Sesithacus", "Segimerus",
             "Albruna", "Ramis", "Segestes", "Flavus", "Segimundus", "Italicus", "Irmina"],
}
MUSIC = {"cimb": ["A_Brothers_Revenge", "Northern_Frontier", "As_Seasons_Change", "Epitaph", "Whistler"],
         "cher": ["Tale_of_Warriors", "Northern_Frontier", "Bandit_Country", "From_Every_Corner", "Whistler"]}


def make_civ_files():
    civ = H.CIV
    path = MOD / f"simulation/data/civs/{civ}.json"
    bonuses = [dict(Name=n, History=h, Description=d) for n, h, d in BONUSES[civ]]
    if civ == "sueb":
        data = json.loads(path.read_text(encoding="utf-8"))
        data["CivBonuses"] = bonuses
        data["AINames"] = AI[civ]
        path.write_text(json.dumps(data, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        woman = "support_female_citizen"
        start = [dict(Template=f"structures/{civ}/civil_centre"), dict(Template=f"units/{civ}/{woman}", Count=4),
                 dict(Template=f"units/{civ}/infantry_spearman_b", Count=2),
                 dict(Template=f"units/{civ}/infantry_javelineer_b", Count=2), dict(Template=f"units/{civ}/cavalry_javelineer_b")]
        if civ == "cimb":
            start.append(dict(Template="units/cimb/support_wagon"))
        repl = {"skirmish/units/default_infantry_melee_b": f"units/{civ}/infantry_spearman_b",
                "skirmish/units/default_infantry_ranged_b": f"units/{civ}/infantry_javelineer_b",
                "skirmish/units/default_cavalry": f"units/{civ}/cavalry_javelineer_b",
                "skirmish/structures/default_house_10": f"structures/{civ}/house",
                "skirmish/structures/default_house_5": f"structures/{civ}/house",
                "skirmish/structures/default_defense_tower": "structures/{civ}/defense_tower"}
        for w in WALLS:
            repl[f"skirmish/structures/default_{w}"] = f"structures/{civ}/{w}"
        write_json(f"simulation/data/civs/{civ}.json", {
            "Code": civ, "Culture": ["germ"], "Region": ["Europe"],
            "Music": [dict(File=f + ".ogg", Type="peace") for f in MUSIC[civ]], "CivBonuses": bonuses,
            "WallSets": ["structures/wallset_palisade", f"structures/{civ}/wallset_stone"], "StartEntities": start,
            "AINames": AI[civ], "SkirmishReplacements": repl, "SelectableInGameSetup": True})
        H.write_xml(el(f"""<Entity parent="special/rallypoint"><Identity><Civ>{civ}</Civ></Identity></Entity>"""),
                    MOD / f"simulation/templates/special/rallypoints/{civ}.xml")
    auras = H.tokens([f"teambonuses/{civ}_player_teambonus_{t[0]}" for t in TEAM[civ]])
    p = MOD / f"simulation/templates/special/players/{civ}.xml"
    if civ == "sueb":
        root = ET.parse(p).getroot()
        root.find("Auras").text = auras
    else:
        gen, spec, history = PLAYER[civ]
        root = el(f"""<Entity parent="template_player">
  <Auras datatype="tokens"/>
  <Identity><Civ>{civ}</Civ><GenericName>{gen}</GenericName><SpecificName>{spec}</SpecificName><History/>
    <Icon>emblems/emblem_{civ}.png</Icon></Identity>
  <Player><Formations datatype="tokens">
      special/formations/shield_wall
      special/formations/anti_cavalry
    </Formations></Player>
</Entity>""")
        root.find("Auras").text = auras
        root.find("Identity/History").text = history
    H.write_xml(root, p)


# Battle mode catalog: template, category, cost, max
CATALOG = {
    "cimb": [("infantry_spearman_b", "infantry", 10, 30), ("infantry_swordsman_b", "infantry", 10, 30),
             ("infantry_ambrones_b", "infantry", 10, 30), ("infantry_teutones_b", "infantry", 12, 20),
             ("infantry_javelineer_b", "ranged", 10, 30), ("infantry_slinger_b", "ranged", 10, 30),
             ("infantry_volcae_b", "ranged", 10, 30), ("cavalry_javelineer_b", "cavalry", 15, 20),
             ("cavalry_spearman_b", "cavalry", 15, 20), ("champion_infantry_axeman", "champion", 22, 10),
             ("champion_infantry_javelineer", "champion", 22, 10), ("champion_cavalry_swordsman", "champion", 33, 8),
             ("siege_ram", "siege", 30, 4), ("hero_lugius", "hero", 75, 1), ("hero_teutobod", "hero", 75, 1),
             ("hero_boiorix", "hero", 75, 1)],
    "cher": [("infantry_spearman_b", "infantry", 10, 30), ("infantry_axeman_b", "infantry", 10, 30),
             ("infantry_marsi_b", "infantry", 10, 30), ("infantry_chauci_b", "infantry", 10, 30),
             ("infantry_javelineer_b", "ranged", 10, 30), ("infantry_archer_b", "ranged", 10, 30),
             ("infantry_angrivarii_b", "ranged", 10, 30), ("cavalry_javelineer_b", "cavalry", 15, 20),
             ("cavalry_spearman_b", "cavalry", 15, 20), ("champion_infantry_swordsman", "champion", 22, 10),
             ("champion_infantry_javelineer", "champion", 22, 10), ("champion_cavalry_axeman", "champion", 33, 8),
             ("siege_ram", "siege", 30, 4), ("hero_inguiomer", "hero", 75, 1), ("hero_segimer", "hero", 75, 1),
             ("hero_arminius", "hero", 75, 1)],
    "sueb": [("infantry_swordsman_b", "infantry", 10, 30), ("infantry_harii_b", "infantry", 10, 30),
             ("infantry_archer_b", "ranged", 10, 30), ("champion_cavalry_javelineer", "champion", 33, 8),
             ("hero_cimberius_mounted", "hero", 75, 1), ("hero_ariovistus_mounted", "hero", 75, 1),
             ("hero_maroboduus_mounted", "hero", 75, 1)],
}


def catalog():
    path = MOD / "simulation/data/battle_mode/army_catalog.json"
    text = path.read_text(encoding="utf-8")
    civ = H.CIV
    lines = [f'\t\t\t{{ "Template": "units/{civ}/{t}", "Category": "{c}", "Cost": {co}, "Max": {mx} }}'
             for t, c, co, mx in CATALOG[civ]]
    if f'"{civ}": [' not in text:
        anchor = '\t\t"sueb": ['
        text = text.replace(anchor, f'\t\t"{civ}": [\n' + ",\n".join(lines) + "\n\t\t],\n" + anchor, 1)
    elif civ == "sueb":
        start = text.index('\t\t"sueb": [')
        end = text.index("\n\t\t]", start)
        block = text[start:end]
        new = [ln for ln in lines if ln.split('"')[3] + '"' not in block]
        if new:
            text = text[:start] + block + ",\n" + ",\n".join(new) + text[end:]
    json.loads(text)
    path.write_text(text, encoding="utf-8")


CAMPAIGN = {   # grand strategy: name, colour, start province, hero portraits
    "cimb": ("Cimbri", "150 60 60", "denmark", ["germ/hero_boiorix", "germ/hero_teutobod", "germ/hero_lugius"]),
    "sueb": (None, None, None, ["sueb/hero_ariovistus", "sueb/hero_maroboduus", "sueb/hero_ballomar"]),
    "cher": ("Cherusci", "70 120 60", "hercynia", ["sueb/hero_arminius", "germ/hero_boiorix", "germ/hero_teutobod"]),
}


def campaign():
    civ = H.CIV
    name, colour, province, heroes = CAMPAIGN[civ]
    gs = "campaigns/grand_strategy"
    write_json(f"{gs}/heroes/{civ}.json", {
        "portraits": [f"session/portraits/units/{h}.png" for h in heroes], "traits": [],
        "bonuses": {"movement": 0, "combat": 0, "command": 0}, "titles": ["General", "Warlord", "King"]})
    if not name:
        return
    write_json(f"{gs}/tribes/{civ}.json", {"code": civ, "name": name, "civ": civ, "color": colour, "startProvinces": [province]})
    p = MOD / f"{gs}/data/civ_fallback.json"
    text = p.read_text(encoding="utf-8")
    if f'"{civ}"' not in text:
        text = text.replace('"sueb": "germ"', f'"{civ}": "germ", "sueb": "germ"', 1)
        json.loads(text)
        p.write_text(text, encoding="utf-8")
    p = MOD / f"{gs}/data/provinces.geojson"
    text = p.read_text(encoding="utf-8")
    data = json.loads(text)
    prov = next(f for f in data["features"] if f["properties"]["code"] == province)["properties"]
    if civ not in prov["civs"]:
        i = text.index(f'"{province}"')
        j = text.index('"civs"', i)
        k = text.index("[", j) + 1
        text = text[:k] + f'"{civ}", ' + text[k:].lstrip()
        check = json.loads(text)
        now = next(f for f in check["features"] if f["properties"]["code"] == province)["properties"]
        assert now["civs"][0] == civ and len(check["features"]) == len(data["features"])
        p.write_text(text, encoding="utf-8")


def main():
    pub = Pub()
    only = sys.argv[1:] or list(ART)
    for civ in only:
        H.CIV, H.ART, H.TEX_STRUCT, H.RESEARCH = civ, ART[civ], f"structural/{civ}/struct.png", {}
        H.special_template = special_template
        info = json.loads((MOD / f"tools/germanic_export_info/{civ}.json").read_text())
        make_new_actors(pub)
        n = make_structures(pub, info)
        units = make_units(pub)
        make_bonuses()
        make_civ_files()
        catalog()
        campaign()
        print(f"{civ}: {n} structures, {len(units)} unit templates")


if __name__ == "__main__":
    main()
