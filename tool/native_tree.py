"""Собирает автономные данные из локального data.json выпуска GGG 1.0.0."""
import math
import re
from collections import Counter

SHA256 = "765bcfa6f95d7361d8f0dbd820a38b32fe0a02ecf616bfbac75eba4b8e0f5966"

# Совпадение должно быть полным. Например, прибавка при оглушении
# противника не должна стать постоянным бонусом к урону.
PATTERNS = {
    "+# to any [Attributes|Attribute]": "choice",
    "+#% to [Resistances|Fire Resistance]": "fireResist",
    "+#% to [Resistances|Cold Resistance]": "coldResist",
    "+#% to [Resistances|Lightning Resistance]": "lightningResist",
    "+#% to [Resistances|Chaos Resistance]": "chaosResist",
    "-#% to [Resistances|Chaos Resistance]": "-chaosResist",
    "+#% to all [ElementalDamage|Elemental] [Resistances]": "fireResist coldResist lightningResist",
    "-#% to all [ElementalDamage|Elemental] [Resistances]": "-fireResist -coldResist -lightningResist",
    "+#% to [MaximumResistances|Maximum Cold Resistance]": "coldResistMax",
    "+#% to [MaximumResistances|Maximum Lightning Resistance]": "lightningResistMax",
    "+#% to [MaximumResistances|Maximum Chaos Resistance]": "chaosResistMax",
    "+# to [Strength]": "strength",
    "+# to [Dexterity]": "dexterity",
    "+# to [Intelligence]": "intelligence",
    "Grants # Passive Skill Point": "passiveBonus",
    "# Passive Skill Points become [WeaponSetPassiveSkillPoints|Weapon Set Skill Points]": "weaponConverted",
    "+# to [Evasion] Rating": "evasion",
    "#% increased [Armour], [Evasion] and [EnergyShield|Energy Shield]": "armourPct evasionPct energyShieldPct",
    "#% less [Armour] and [Evasion] Rating": "-armourMore -evasionMore",
    "#% less [Evasion|Evasion Rating]": "-evasionMore",
    "+# to [Armour]": "armour",
    "+# to [Evasion|Evasion Rating]": "evasion",
    "+# to maximum [EnergyShield|Energy Shield]": "energyShield",
    "+# to maximum Life": "life",
    "+# to maximum Mana": "mana",
    "+# to [Spirit|Spirit]": "spirit",
    "#% increased maximum Life": "lifePct",
    "#% increased maximum Mana": "manaPct",
    "#% increased maximum Life, Mana and [EnergyShield|Energy Shield]": "lifePct manaPct energyShieldPct",
    "#% increased [Spirit]": "spiritPct",
    "#% reduced maximum Life": "-lifePct",
    "#% reduced maximum Mana": "-manaPct",
    "#% less maximum Life": "-lifeMore",
    "#% less maximum Mana": "-manaMore",
    "#% more Maximum Life": "lifeMore",
    "#% increased [Spirit] [Reservation] [Efficiency] of Skills": "spiritEfficiency",
    "#% reduced [Spirit] [Reservation] [Efficiency] of Skills": "-spiritEfficiency",
    "#% increased [Reservation] [Efficiency] of [Herald] Skills": "heraldEfficiency",
    "#% increased [Reservation] [Efficiency] of [Minion] Skills": "minionEfficiency",
    "#% reduced [Reservation] [Efficiency] of [Minion] Skills": "-minionEfficiency",
    "#% increased [Reservation] [Efficiency] of non-[Minion] Skills": "otherEfficiency",
    "#% increased [Reservation] [Efficiency] of [Companion] Skills": "companionEfficiency",
    "[Meta] Skills have #% increased [Reservation] [Efficiency]": "metaEfficiency",
    "[Reservation|Reserves] #% of Life": "lifeReservedPct",
    "#% increased [Armour]": "armourPct",
    "#% increased [Evasion|Evasion Rating]": "evasionPct",
    "#% increased maximum [EnergyShield|Energy Shield]": "energyShieldPct",
    "#% increased [Armour] and [Evasion] Rating": "armourPct evasionPct",
    "#% increased [Stun] Buildup": "stunPct",
    "Regenerate #% of maximum Life per second": "regenPct",
    "#% increased Damage": "damage",
    "#% increased [Melee] Damage": "melee",
    "#% increased [Attack] Damage": "attack",
    "#% increased [Projectile] Damage": "projectile",
    "#% increased [Spell] Damage": "spell",
    "#% increased [Physical] Damage": "physical",
    "#% increased [Cold] Damage": "cold",
    "#% increased [Fire] Damage": "fire",
    "#% increased [Lightning] Damage": "lightning",
    "#% increased [Chaos] Damage": "chaos",
    "#% increased [ElementalDamage|Elemental Damage]": "elemental",
    "#% increased [Attack] Speed": "attackSpeed",
    "#% increased [CriticalDamageBonus|Critical Damage Bonus]": "critBonus",
    "#% increased [CriticalDamageBonus|Critical Spell Damage Bonus]": "spellCritBonus",
    "#% increased [CriticalDamageBonus|Critical Damage Bonus] for [Attack] Damage": "attackCritBonus",
    "#% increased [Critical|Critical Hit Chance]": "critChance",
    "#% increased [Critical|Critical Hit Chance] for [Spell|Spells]": "spellCritChance",
    "#% reduced [Critical|Critical Hit Chance]": "-critChance",
    "#% increased Cast Speed": "castSpeed",
    "#% increased [SkillSpeed|Skill Speed]": "skillSpeed",
}
EXCLUDE = {"isMastery", "isBlighted", "unlockConstraint", "ascendancyId",
           "isFree", "isMultipleChoice", "isMultipleChoiceOption",
           "isMultipleChoiceVariant", "multipleChoiceParent"}


def plain(text):
    return re.sub(r"\[([^\[\]]+)\]", lambda m: m[1].split("|")[-1], text).strip()


def descriptions(node):
    lines = list(node["stats"])
    for variant in node.get("variantEffects", []):
        lines.append(" • " + " / ".join(variant["stats"]))
    granted = node.get("grantedSkill", {})
    if isinstance(granted, dict) and granted.get("secDescrText"):
        lines.append(granted["secDescrText"])
    return [plain(s) for s in lines if s.strip()]


# В этих строках кроме ограничения ресурса есть и другие эффекты.
# Сохраняем пометку о неполном расчёте исходной строки.
LIMITS = {"Maximum Life is 1": ("lifeOverride", 1),
          "You have no Mana": ("manaOverride", 0),
          "You have no [Spirit]": ("spiritOverride", 0)}


ATTRIBUTES = ("Strength", "Dexterity", "Intelligence")


def granted_attributes(node):
    return {key.lower(): node["granted" + key] for key in ATTRIBUTES if "granted" + key in node}


def described_grant(line, grants):
    match = re.fullmatch(r"\+(\d+) to (all Attributes|(?:Strength|Dexterity|Intelligence)(?: and (?:Strength|Dexterity|Intelligence))?)", plain(line))
    if not match:
        return False
    names = ATTRIBUTES if match[2] == "all Attributes" else match[2].split(" and ")
    return all(grants.get(name.lower()) == int(match[1]) for name in names)


def passive(node):
    # Числовые поля GGG уже включают общие прибавки ко всем характеристикам.
    grants = granted_attributes(node)
    total = Counter(grants)
    unknown = 0
    for line in node["stats"]:
        if grants and described_grant(line, grants):
            continue
        first = line.split("\n", 1)[0]
        if line == "[Chaos] Resistance is doubled":
            total["chaosResistMore"] = 100
            continue
        if first in LIMITS:
            key, value = LIMITS[first]
            total[key] = value
        ratio = re.fullmatch(r"\+1 to Maximum (Mana|\[Spirit\]) per (\d+) Maximum Life", line)
        if ratio:
            key = "manaPerLife" if ratio[1] == "Mana" else "spiritPerLife"
            total[key] = int(ratio[2])
            continue
        match = re.search(r"\d+(?:\.\d+)?", line)
        pattern = re.sub(r"\d+(?:\.\d+)?", "#", line)
        if not match or pattern not in PATTERNS:
            unknown += 1
            continue
        for key in PATTERNS[pattern].split():
            if key in grants:
                unknown += 1
                continue
            total[key.lstrip("-")] += float(match[0]) * (-1 if key.startswith("-") else 1)
    return dict(id=node["id"], name=node["name"], icon=node.get("icon", ""), stats=total, lines=descriptions(node),
                unknown=unknown or int(not node["stats"]))


# По часовой стрелке, начиная с верхнего края. В файле GGG группы
# разных классов частично перекрываются.
RING = """Sorceress1 Sorceress2 Sorceress3 Shadow1 Shadow2 Monk1 Monk2 Monk3
Ranger1 Ranger3 Huntress1 Huntress2 Huntress3 Duelist1 Duelist2 Mercenary1
Mercenary2 Mercenary3 Warrior1 Warrior2 Warrior3 Druid1 Druid2 Witch1 Witch2
Witch3 Witch3b""".split()


def placement(nodes, key, variant):
    points = [(n["x"], n["y"]) for n in nodes.values() if n.get("ascendancyId") == key and n.get("id")]
    x, y = zip(*points)
    cx, cy = (max(x) + min(x)) / 2, (max(y) + min(y)) / 2
    radius = max(math.hypot(u-cx, v-cy) for u, v in points)
    angle = math.tau * RING.index(variant) / len(RING)
    return dict(cx=cx, cy=cy, scale=min(1.25, 1370/radius),
                x=17100*math.sin(angle), y=-17100*math.cos(angle))


def branch(tree, asc, starts, portrait):
    if not asc.get("name"):
        return {}
    # Отдельный вариант Лича заменяет эффекты на тех же позициях.
    key = "Witch3" if asc["id"] == "Witch3b" else asc["id"]
    overrides = {k: passive(tree["skillOverrides"][str(v)])
                 for k, v in (asc.get("overridePairs") or {}).items()}
    return dict(id=key, start=starts[key], name=asc["name"], overrides=overrides,
                intro=asc.get("flavourText", ""), portrait=portrait,
                **placement(tree["nodes"], key, asc["id"]))


def ascendant(n):
    if n.get("isAscendancyStart"):
        return "AscendClassStart"
    if n.get("isJewelSocket"):
        return "Socket"
    return "AscendNotable" if n.get("isNotable") else "AscendNormal"


def build(tree, version="1.0.0"):
    nodes = tree["nodes"]
    allowed = {k for k, v in nodes.items() if v.get("id") and not EXCLUDE.intersection(v)}
    allowed.update(k for k, v in nodes.items() if v.get("ascendancyId") and v["id"])
    asc_starts = {v["ascendancyId"]: int(k) for k, v in nodes.items() if v.get("isAscendancyStart")}
    starts = {i: int(k) for k, v in nodes.items() for i in v.get("classStartIndex", [])}
    classes = {}
    for i, item in enumerate(tree["classes"]):
        if not item.get("ascendancies"):
            continue
        pairs = item.get("overridePairs") or {}
        overrides = {k: passive(tree["skillOverrides"][str(v)])
                     for k, v in pairs.items() if k in allowed}
        classes[item["name"]] = dict(start=starts[i], overrides=overrides, id=i,
                                     branches=[branch(tree, a, asc_starts, f"class{item['name']}:Class{j}")
                                               for j, a in enumerate(item["ascendancies"], 1)],
                                     strength=item["base_str"], dexterity=item["base_dex"],
                                     intelligence=item["base_int"])
    backgrounds = {key: n["activeEffectImage"] for n in nodes.values()
                   if n.get("isMastery") and not n.get("unlockConstraint")
                   for key in n["in"] + n["out"]}
    graph = {}
    for k in allowed:
        n = nodes[k]
        edges = sorted(int(p) for p in set(n["in"] + n["out"]) & allowed)
        kind = next((name for key, name in (('isKeystone', 'Keystone'), ('isNotable', 'Notable'),
                                             ('isJewelSocket', 'Socket'), ('classStartIndex', 'ClassStart'))
                     if n.get(key)), 'Normal')
        group = n.get("ascendancyId")
        edges = [i for i in edges if nodes[str(i)].get("ascendancyId") == group]
        vertex = dict(edges=edges, x=n['x'], y=n['y'], kind=kind, **passive(n))
        if k in backgrounds:
            vertex["background"] = backgrounds[k]
        if group:
            vertex.update(branch=group, kind=ascendant(n), free=bool(n.get("isFree")),
                          parent=n.get("multipleChoiceParent", 0), locked=bool(n.get("unlockConstraint")))
        graph[k] = vertex
    return dict(version=version, classes=classes, nodes=graph)
