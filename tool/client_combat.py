"""Данные действия, типа и затрат из таблиц снимка 27353744."""

# Идентификаторы вариантов перечислены явно. Порядок в массиве клиента не
# всегда соответствует порядку ударов, а некоторые наборы относятся к усилениям.
ATTACKS = {
    "EarthshatterPlayer": ("mace", {"EarthshatterPlayer": "Разлом", "EarthshatterSpikePlayer": "Взрыв шипа"}),
    "BoneshatterPlayer": ("mace", {"BoneshatterPlayer": "Удар", "BoneshatterShockwavePlayer": "Ударная волна"}),
    "RollingSlamPlayer": ("mace", {"RollingSlamFirstSlamPlayer": "Первый удар", "RollingSlamSecondSlamPlayer": "Второй удар"}),
    "LightningArrowPlayer": ("bow", {"LightningArrowPlayer": "Стрела"}),
    "IceShotPlayer": ("bow", {"IceShotPlayer": "Стрела"}),
    "IceStrikePlayer": ("staff", {"IceStrikePlayer": "Обычный удар", "IceStrikeThirdAttackPlayer": "Третий удар"}),
    "VaultingImpactPlayer": ("staff", {"VaultingImpactPlayer": "Удар при приземлении"}),
    "WaveOfFrostPlayer": ("staff", {"WaveOfFrostPlayer": "Ледяная волна"}),
    "ShieldWallPlayer": ("shield", {"ShieldWallPlayer": "Взрыв участка стены"}),
}

# Отдельные группы для вариантов одной поддержки. Эффекты зависящих от
# условий боя вариантов пока не рассчитываются.
FAMILIES = {
    "SupportRapidCastingPlayer": "rapidCasting",
    "SupportRapidAttacksPlayer": "rapidAttacks",
    "SupportElementalArmamentPlayer": "elementalArmament",
}
EFFECTS = {
    "base_cast_speed_+%": "cast",
    "attack_speed_+%": "attack",
    "support_faster_attacks_damage_+%_final": "attackDamage",
    "support_controlled_destruction_spell_damage_+%_final": "spellDamage",
    "support_slow_cast_spell_damage_+%_final": "spellDamage",
    "support_slow_cast_cast_speed_+%_final": "castMore",
    "support_attack_skills_elemental_damage_+%_final": "elemental",
}


def pairs(stats, table, row, refs, numbers):
    keys = (stats.text(x) for x in table.array(row, refs))
    return dict(zip(keys, table.array(row, numbers, numbers=True), strict=True))


def support_effects(groups, stats, group):
    name = groups.text(group)
    family = next((value for key, value in FAMILIES.items() if name in (key, key+"Two", key+"Three")), None)
    if not family and name not in ("SupportControlledDestructionPlayer", "SupportConsideredCastingPlayer"):
        return {}
    out = {"family": family or name}
    fixed = pairs(stats, groups, group, 40, 56)
    flags = {stats.text(x) for x in groups.array(group, 24)}
    if fixed.keys() <= EFFECTS.keys() and flags <= {"global_cannot_crit"}:
        out["effects"] = {EFFECTS[k]: v for k, v in fixed.items()}
        if "global_cannot_crit" in flags:
            out["effects"]["noCrit"] = 1
    return out


def support_rules(table, effects, links, gems):
    active = table("activeskills", 348)
    types = table("activeskilltype", 24)
    groups = table("grantedeffectstatsets", 125)
    stats = table("stats", 106)
    levels = table("grantedeffectsperlevel", 120)
    costs = {}
    for i in range(levels.count):
        costs.setdefault(levels.get(i, 0), {})[levels.get(i, 16)] = levels.get(i, 20)
    rules, tags = {}, {}
    for gem in gems:
        key = gem["id"]
        row = links[key]
        if not gem["support"]:
            skill = effects.get(row, 80)
            if skill < active.count:
                tags[key] = [types.text(i) for i in active.array(skill, 64)]
            continue
        required, excluded = ([types.text(i) for i in effects.array(row, col)] for col in (9, 50))
        rule = support_effects(groups, stats, effects.get(row, 169))
        rules[key] = dict(required=required, excluded=excluded, costs=costs.get(row, {}), **rule)
    return dict(supports=rules, tags=tags)


def action_data(weapon, label, groups, stats, main, part):
    fixed = pairs(stats, groups, main, 40, 56)
    fixed.update(pairs(stats, groups, part, 40, 56))
    action = dict(weapon=weapon, label=label, effect=groups.text(part), damage={})
    for kind in ("cold", "lightning"):
        amount = fixed.get("active_skill_base_physical_damage_%_to_convert_to_" + kind)
        if amount:
            action.update(element=kind, conversion=amount)
    speed = fixed.get("supplementary_stat_container_attack_speed_+%_final")
    if speed:
        action["speed"] = speed
    return action


def shield_level(stats, per, row):
    flat = pairs(stats, per, row, 92, 28)
    extra = pairs(stats, per, row, 124, 44)
    return [flat[f"off_hand_weapon_{side}_physical_damage"] for side in ("minimum", "maximum")] + [
        extra[f"off_hand_{side}_added_physical_damage_per_15_shield_armour"] for side in ("minimum", "maximum")
    ] + [per.get(row, 24)]


def attack_groups(table, effects, links):
    groups = table("grantedeffectstatsets", 125)
    stats = table("stats", 106)
    selected, attacks = {}, {}
    for key, row in links.items():
        main = effects.get(row, 169)
        if main >= groups.count or groups.text(main) not in ATTACKS:
            continue
        weapon, names = ATTACKS[groups.text(main)]
        parts = {groups.text(idx): idx for idx in [main, *effects.array(row, 185)]}
        actions = []
        for name, label in names.items():
            idx = parts[name]
            action = action_data(weapon, label, groups, stats, main, idx)
            selected.setdefault(idx, []).append(action)
            actions.append(action)
        attacks[key] = actions
    return attacks, selected


def attack_levels(table, effects, links, spells):
    per = table("grantedeffectstatsetsperlevel", 180)
    stats = table("stats", 106)
    attacks, selected = attack_groups(table, effects, links)
    crit = {}
    main = {effects.get(links[key], 169): key for key in spells}
    for i in range(per.count):
        group, level = per.get(i, 0), per.get(i, 16)
        if group in main and per.get(i, 20, "i") > 0:
            crit.setdefault(main[group], {})[level] = per.get(i, 20)
        for action in selected.get(group, []):
            action["damage"][level] = 10000 + per.get(i, 176, "i")
            if action["weapon"] == "shield":
                action.setdefault("shield", {})[level] = shield_level(stats, per, i)
    return crit, attacks


def ongoing_effects(table, effects, links):
    groups = table("grantedeffectstatsets", 125)
    per = table("grantedeffectstatsetsperlevel", 180)
    stats = table("stats", 106)
    names = {"TornadoPlayer": "physical", "ContagionPlayer": "chaos",
             "EssenceDrainDotPlayer": "chaos", "RaiseZombiePlayer": "zombie"}
    records = {}
    indices = {}
    for key, row in links.items():
        for idx in [effects.get(row, 169), *effects.array(row, 185)]:
            if idx >= groups.count or groups.text(idx) not in names:
                continue
            fixed = pairs(stats, groups, idx, 40, 56)
            flags = {stats.text(x) for x in groups.array(idx, 24)}
            kind = names[groups.text(idx)]
            if kind != "zombie" and "spell_damage_modifiers_apply_to_skill_dot" not in flags:
                raise ValueError(f"Изменились условия расчёта {key}")
            records[key] = dict(kind=kind, duration=fixed["base_skill_effect_duration"],
                                limit=fixed.get("base_number_of_zombies_allowed", 0), values={})
            indices[idx] = records[key]
    for i in range(per.count):
        effect = indices.get(per.get(i, 0))
        if not effect:
            continue
        if effect["kind"] == "zombie":
            value = pairs(stats, per, i, 124, 44)["power_charged_zombie_hit_damage_+%_final"]
        else:
            value = pairs(stats, per, i, 92, 28)["base_" + effect["kind"] + "_damage_to_deal_per_minute"]
        effect["values"][per.get(i, 16)] = value
    return records
