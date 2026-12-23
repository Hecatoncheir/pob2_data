"""Собирает автономные данные из локального data.json выпуска GGG 1.0.1."""
import math
import re
from collections import Counter

from pins import TREE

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


def check_position(skills, row, key):
    if row is None or skills.get(row, 48, "H") != int(key):
        raise ValueError(f"Дерево и PassiveSkills расходятся в позиции {key}")


def campaign_reward(node):
    return node.get("isFree") and not node.get("ascendancyId")


def quest_flags(nodes, skills, quests):
    # В экспорте GGG нет ссылок PassiveSkills → QuestFlags. Проверяем
    # и строковый ID, и номер позиции до чтения полей клиента 1.0.1.
    rows = skills.index()
    result = {}
    positions = ((key, node["id"]) for key, node in nodes.items() if node.get("id"))
    for key, skill_id in positions:
        row = rows.get(skill_id)
        check_position(skills, row, key)
        # В 1.0.1 награды кампании тоже имеют QuestFlag. Их бонусы уже
        # рассчитываются отдельно и не относятся к пути очков восхождения.
        if campaign_reward(nodes[key]):
            continue
        ref = skills.get(row, 439, "Q")
        if ref == 0xfefefefefefefefe:
            continue
        if not skills.get(row, 359, "B") or ref >= quests.count:
            raise ValueError(f"Некорректное условие открытия позиции {key}")
        result[key] = quests.text(ref)
    return result


def placement(nodes, key, asc, current):
    variant = asc["id"]
    angle = math.tau * RING.index(variant) / len(RING)
    if current:
        # Портрет привязан к старту. Открытие ветви не сдвигает остальные узлы.
        start = next(n for n in nodes.values() if n.get("ascendancyId") == key and n.get("isAscendancyStart"))
        return dict(cx=start["x"] + asc["offsetX"], cy=start["y"] + asc["offsetY"],
                    scale=1, x=17100*math.sin(angle), y=-17100*math.cos(angle))

    points = [(n["x"], n["y"]) for n in nodes.values() if n.get("ascendancyId") == key and n.get("id")]
    x, y = zip(*points)
    cx, cy = (max(x) + min(x)) / 2, (max(y) + min(y)) / 2
    radius = max(math.hypot(u-cx, v-cy) for u, v in points)
    return dict(cx=cx, cy=cy, scale=min(1.25, 1370/radius),
                x=17100*math.sin(angle), y=-17100*math.cos(angle))


def branch(tree, asc, starts, portrait, current):
    if not asc.get("name"):
        return {}
    # Отдельный вариант Лича заменяет эффекты на тех же позициях.
    key = "Witch3" if asc["id"] == "Witch3b" else asc["id"]
    overrides = {k: passive(tree["skillOverrides"][str(v)])
                 for k, v in (asc.get("overridePairs") or {}).items()}
    return dict(id=key, start=starts[key], name=asc["name"], overrides=overrides,
                intro=asc.get("flavourText", ""), portrait=portrait,
                **placement(tree["nodes"], key, asc, current))


def ascendant(n):
    if n.get("isAscendancyStart"):
        return "AscendClassStart"
    if n.get("isJewelSocket"):
        return "Socket"
    return "AscendNotable" if n.get("isNotable") else "AscendNormal"


def hidden_positions(nodes):
    # Требования отрядов ссылаются на умения, а Оракул имеет отдельный граф.
    for key, node in nodes.items():
        constraint = node.get("unlockConstraint", {})
        if not node.get("id") or node.get("ascendancyId") or node.get("isMastery"):
            continue
        if constraint.get("nodes") and not constraint.get("ascendancy"):
            yield key


def position_links(nodes, allowed, key, legacy_bridge):
    node = nodes[key]
    adjacent = set(node["in"] + node["out"]) & allowed
    # В графе клиента 1.0.0c нет этой перемычки из экспорта 1.0.0.
    if legacy_bridge and key in ("37084", "58815"):
        adjacent.difference_update(("37084", "58815"))
    return sorted(int(p) for p in adjacent if nodes[p].get("ascendancyId") == node.get("ascendancyId"))


def available_positions(nodes, current):
    allowed = {k for k, v in nodes.items() if v.get("id") and not EXCLUDE.intersection(v)}
    allowed.update(k for k, v in nodes.items() if v.get("ascendancyId") and v["id"])
    if current:
        allowed.update(hidden_positions(nodes))
    return allowed


def build_class(tree, item, i, starts, asc_starts, allowed, current):
    pairs = item.get("overridePairs") or {}
    overrides = {k: passive(tree["skillOverrides"][str(v)])
                 for k, v in pairs.items() if k in allowed}
    return dict(start=starts[i], overrides=overrides, id=i,
                                 branches=[branch(tree, a, asc_starts, f"class{item['name']}:Class{j}", current)
                                           for j, a in enumerate(item["ascendancies"], 1)],
                                 strength=item["base_str"], dexterity=item["base_dex"],
                                 intelligence=item["base_int"])


def playable_classes(tree, nodes, allowed, current):
    asc_starts = {v["ascendancyId"]: int(k) for k, v in nodes.items() if v.get("isAscendancyStart")}
    starts = {i: int(k) for k, v in nodes.items() for i in v.get("classStartIndex", [])}
    classes = {}
    for i, item in enumerate(tree["classes"]):
        if not item.get("ascendancies"):
            continue
        classes[item["name"]] = build_class(tree, item, i, starts, asc_starts, allowed, current)
    return classes


def node_backgrounds(nodes):
    return {key: n["activeEffectImage"] for n in nodes.values()
                   if n.get("isMastery") and not n.get("unlockConstraint")
                   for key in n["in"] + n["out"]}


def make_vertex(k, nodes, allowed, flags, backgrounds, version):
    n = nodes[k]
    edges = position_links(nodes, allowed, k, version == "1.0.0")
    kind = next((name for key, name in (('isKeystone', 'Keystone'), ('isNotable', 'Notable'),
                                         ('isJewelSocket', 'Socket'), ('classStartIndex', 'ClassStart'))
                 if n.get(key)), 'Normal')
    group = n.get("ascendancyId")
    vertex = dict(edges=edges, x=n['x'], y=n['y'], kind=kind, **passive(n))
    if flags and k in flags:
        vertex["questFlag"] = flags[k]
    if k in backgrounds:
        vertex["background"] = backgrounds[k]
    if group:
        vertex.update(branch=group, kind=ascendant(n), free=bool(n.get("isFree")),
                      parent=n.get("multipleChoiceParent", 0), locked=bool(n.get("unlockConstraint")))
    if version in ("1.0.0", "1.0.1") and n.get("unlockConstraint") and group != "Duelist1" and not n["unlockConstraint"].get("ascendancy"):
        vertex["requires"] = n["unlockConstraint"]["nodes"]
        vertex.pop("locked", None)
    return vertex


def build(tree, version=TREE["version"], *, flags=None):
    nodes = tree["nodes"]
    if version == "1.0.0" and not flags:
        # В архивном data.json нет ссылок на задания. Сохраняем их из
        # зафиксированного снимка 1.0.0c, независимо от версии текущей игры.
        flags = {"30100": "AscendancyHuntress3HiddenNotableUnlocked",
                 "38813": "AscendancyHuntress3HiddenNotableUnlocked",
                 "34567": "ChayulaAlternateSkin", "60251": "ChayulaAlternateSkin"}
    current = version in ("1.0.0", "1.0.1")
    allowed = available_positions(nodes, current)
    classes = playable_classes(tree, nodes, allowed, current)
    backgrounds = node_backgrounds(nodes)
    graph = {k: make_vertex(k, nodes, allowed, flags, backgrounds, version) for k in allowed}
    return dict(version=version, classes=classes, nodes=graph)
