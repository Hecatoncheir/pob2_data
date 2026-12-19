"""Данные персонажа, предметов и базового времени применения из клиента 27491293."""
import hashlib
import json
import re

from client_catalog import Table, items
from client_resources import gem_links
from pins import BUILD, PINS, read
from client_combat import rotation_data, ailment_rules, offence_data, attack_levels, support_rules, ongoing_effects

CATALOG = PINS["catalogSHA256"]


def shield_chances(table, base):
    shields = table("shieldtypes", 20)
    chances = {}
    for i in range(shields.count):
        row, pct = shields.get(i, 0, "Q"), shields.get(i, 16)
        if row in chances or not 0 < pct <= 100 or "/Shields/" not in base.text(row):
            raise ValueError(f"Проверьте строку ShieldTypes {i}")
        chances[row] = pct
    return chances


def hit_defence(template, keywords):
    limit = re.search(r"object_inherent_base_maximum_block_%_from_ot = (\d+)", template)
    if not limit or "Blocking completely prevents the damage of an incoming [Hit]" not in keywords:
        raise ValueError("Изменились правила блока")
    if "[Chaos] damage removes twice as much Energy Shield" not in keywords:
        raise ValueError("Проверьте расход энергетического щита при уроне хаосом")
    return dict(blockLimit=int(limit[1]), chaosShieldCost=2)


def equipment(table, base, expected):
    chances = shield_chances(table, base)
    data = {"baseitemtypes": base, "ru-baseitemtypes": table("ru-baseitemtypes", 365),
            "armourtypes": table("armourtypes", 40)}
    armour = data["armourtypes"]
    ward = {armour.get(i, 0, "Q"): armour.get(i, 32) for i in range(armour.count)}
    attrs = table("attributerequirements", 28)
    weapons = table("weapontypes", 56)
    requirements = {attrs.get(i, 0): [attrs.get(i, off) for off in (16, 24, 20)]
                    for i in range(attrs.count)}
    damage = {weapons.get(i, 0): [weapons.get(i, off) for off in (40, 44, 36, 16)]
              for i in range(weapons.count)}
    index = base.index()
    for entry, reference in zip(items(data, include_id=True), expected, strict=True):
        key = entry.pop("id")
        if entry != reference:
            raise ValueError(f"Данные базы {key} отличаются от каталога")
        row = index[key]
        item = {"id": key}
        if any(requirements.get(row, [])):
            item["requires"] = requirements[row]
        if ward.get(row):
            item["runicWard"] = ward[row]
        if row in chances:
            item["block"] = chances.pop(row)
        if row in damage:
            item["weapon"] = damage[row]
        yield item
    if chances:
        raise ValueError("Щиты из ShieldTypes отсутствуют в каталоге")


# Отбираем только проверенные попадания. Урон горящей земли имеет другой смысл.
EXPLOSIONS = {
    "BallLightningInfusedExplosionPlayer": ("fire", "Взрыв с усилением огнём"),
    "FrostboltExplosionPlayer": ("cold", "Взрыв"),
}


def variants(table, effects, links):
    groups = table("grantedeffectstatsets", 125)
    per = table("grantedeffectstatsetsperlevel", 180)
    stats = table("stats", 106)
    ids = {i: EXPLOSIONS[groups.text(i)] for i in range(groups.count)
           if groups.text(i) in EXPLOSIONS}
    damage = {key: {} for key in ids}
    for i in range(per.count):
        group = per.get(i, 0)
        if group not in ids:
            continue
        kind = ids[group][0]
        values = dict(zip((stats.text(ref) for ref in per.array(i, 92)),
                          per.array(i, 28, numbers=True)))
        low, high = (values[f"spell_{side}_base_{kind}_damage"]
                     for side in ("minimum", "maximum"))
        damage[group][per.get(i, 16)] = [kind, low, high]
    result = {}
    for key, row in links.items():
        for index, group in enumerate(effects.array(row, 185), 2):
            if group in ids:
                result.setdefault(key, {})[index] = dict(
                    label=ids[group][1], effect=groups.text(group), damage=damage[group])
    if not result:
        raise ValueError("Нет проверенных вариантов умений")
    return result


def skill_levels(table, effects, links):
    costs = table("costtypes", 37)
    levels = table("grantedeffectsperlevel", 120)
    owners = {effect: key for key, effect in links.items()}
    result = {}
    for i in range(levels.count):
        effect = levels.get(i, 0)
        if effect not in owners:
            continue
        kinds = [costs.text(row) for row in effects.array(effect, 209)]
        values = levels.array(i, 92, numbers=True)
        mana = values[0] if kinds == ["Mana"] and len(values) == 1 else -1
        cooldown = levels.get(i, 28)
        added = levels.get(i, 116, "i")
        speed = levels.get(i, 56, "i")
        base_time = levels.get(i, 80, "i")
        if mana >= 0 or cooldown or added or speed or base_time:
            result.setdefault(owners[effect], {})[levels.get(i, 16)] = [mana, cooldown, added, speed, base_time]
    return result


def monster_ratings(table, constants):
    # Проверяем назначение полей на каждом уровне по константам той же сборки.
    if table.count != 100:
        raise ValueError("Изменился диапазон уровней монстров")
    rows = []
    for row in range(table.count):
        level = row + 1
        if table.text(row) != str(level):
            raise ValueError("Нарушена нумерация уровней монстров")
        evasion = (constants["MonsterEvasionBase"] + level * constants["MonsterEvasionIncremental"])
        evasion *= (1 + constants["MonsterEvasionImprovement"] / 100) ** level
        accuracy = (constants["MonsterAccuracyBase"] + level * constants["MonsterAccuracyIncremental"] / 100)
        accuracy *= (1 + constants["MonsterAccuracyImprovement"] / 100) ** level
        pair = [table.get(row, 12), table.get(row, 16)]
        if pair != [int(evasion), round(accuracy)]:
            raise ValueError(f"Изменилась зависимость уклонения или меткости от уровня {level}")
        rows.append(pair)
    return rows


def combat_ratings(table, template, keywords, monster):
    raw = table("gameconstants", 16)
    constants = {raw.text(i): raw.get(i, 8, "i") / raw.get(i, 12, "i") for i in range(raw.count)}
    falloff = re.search(r"no penalty for targets within (\d+) metres and up to (\d+)% less Accuracy "
                        r"for targets further than (\d+) metres away", keywords)
    blind = re.search(r"Being Blinded causes (\d+)% less \[Accuracy\|Accuracy\] Rating and \[Evasion\|Evasion\] Rating", keywords)
    penalty = re.search(r"accuracy_rating_\+%_final_at_max_distance_scaled = -(\d+)", template)
    cap = re.search(r"maximum_physical_damage_reduction_% = (\d+)", template)
    target_cap = re.search(r"maximum_physical_damage_reduction_% = (\d+)", monster)
    target_crit = re.search(r"base_critical_hit_damage_bonus = (\d+)", monster)
    if not target_cap or not target_crit:
        raise ValueError("Проверьте предел снижения урона и критический бонус в Monster.ot")
    if not falloff or not blind or not penalty or not cap or falloff[2] != penalty[1]:
        raise ValueError("Проверьте правила защиты и меткости в Character.ot и KeywordPopups")
    return dict(monsters=monster_ratings(table("defaultmonsterstats", 88), constants),
                monsterPhysicalCap=int(target_cap[1]), monsterCritBonus=int(target_crit[1]),
                evadeCap=constants["DefaultMaxEvadeChancePercent"], physicalCap=int(cap[1]),
                deflectedPct=constants["BasePercentDamageDeflected"], blindPct=int(blind[1]),
                nearMetres=int(falloff[1]), farMetres=int(falloff[3]), penaltyPct=int(penalty[1]))


def character_rates(template, keywords):
    def number(field):
        found = re.search(r"(?m)^\s*" + re.escape(field) + r" = (\d+)\s*$", template)
        if not found:
            raise ValueError(f"Нет параметра {field} в Character.ot")
        return int(found[1])

    dex = re.search(r"\+(\d+) to \[Accuracy\|Accuracy Rating\] per 1 Dexterity\b", keywords)
    if not dex:
        raise ValueError("Нет зависимости меткости от ловкости в KeywordPopups")
    recharge = re.search(r"Lost \[EnergyShield\|Energy Shield\] will start Recharging at a rate of "
                         r"([\d.]+)% per second after a base delay of ([\d.]+) seconds", keywords)
    shield = number("energy_shield_recharge_rate_per_minute_%")
    if not recharge or float(recharge[1]) * 60 != shield:
        raise ValueError("Расхождение параметров перезарядки щита в Character.ot и KeywordPopups")
    return dict(manaPerMinutePct=number("character_inherent_mana_regeneration_rate_per_minute_%"),
                shieldPerMinutePct=shield, shieldDelaySeconds=float(recharge[2]),
                accuracyPerLevel=number("accuracy_rating_per_level"), accuracyPerDexterity=int(dex[1]))


def build(root, catalog):
    def table(name, size):
        return Table(read(root, name + ".datc64"), size)

    raw = catalog.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CATALOG:
        raise ValueError("Неизвестный каталог")
    reference = json.loads(raw)
    base = table("baseitemtypes", 365)
    template = read(root, "character.ot").decode("utf-16")
    keywords = read(root, "keywordpopups.datc64").decode("utf-16le", errors="ignore")
    trials = re.search(r"You can obtain (\d+) sets of (\d+) Ascendancy Points", keywords)
    effects = table("grantedeffects", 298)
    wanted = {g["id"] for g in reference["gems"] if g.get("damage") and not g["support"]}
    active = {g["id"] for g in reference["gems"] if not g["support"]}
    gem_rows = {k: i for k, i in gem_links(table, base) if i < effects.count}
    all_links = {k: i for k, i in gem_rows.items() if k in active}
    links = {k: i for k, i in all_links.items() if k in wanted}
    crit, attacks = attack_levels(table, effects, all_links, links)
    bonus = re.search(r"base_critical_hit_damage_bonus = (\d+)", template)
    if "gain 1% more [Physical] damage per Quality" not in keywords:
        raise ValueError("Изменилось действие качества оружия")
    ongoing = ongoing_effects(table, effects, all_links)
    timed = {**links, **{key: all_links[key] for key, v in ongoing.items() if v["kind"] != "zombie"}}
    casts = {key: effects.get(row, 76, "i") for key, row in timed.items()
             if effects.get(row, 76, "i") > 0}
    return dict(build=BUILD, league=PINS["league"], catalog=CATALOG, crit=crit, attacks=attacks,
                hitDefence=hit_defence(template, keywords),
                combatRatings=combat_ratings(table, template, keywords, read(root, "monster.ot").decode("utf-16")),
                characterRates=character_rates(template, keywords),
                critBonus=int(bonus[1]), levels=skill_levels(table, effects, all_links), casts=casts, variants=variants(table, effects, links), trials=int(trials[1]),
                perTrial=int(trials[2]), evasion=int(re.search(r"base_evasion_rating = (\d+)", template)[1]),
                items=list(equipment(table, base, reference["items"])),
                ongoing=ongoing, ailments=ailment_rules(keywords),
                offence=offence_data(table, effects, {k: all_links[k] for k in timed.keys() | attacks.keys()}),
                **rotation_data(table, effects, all_links, keywords),
                **support_rules(table, effects, gem_rows, reference["gems"]))
