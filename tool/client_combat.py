"""Данные действия, типа и затрат из таблиц снимка 27615557."""

# Идентификаторы вариантов перечислены явно. Порядок в массиве клиента не
# всегда соответствует порядку ударов, а некоторые наборы относятся к усилениям.
ATTACKS = {
    "FlickerStrikePlayer": ("staff", {"FlickerStrikePlayer": "Внезапный удар"}),
    "SiphoningStrikePlayer": ("staff", {"SiphoningStrikePlayer": "Удар", "SiphoningStrikePulsePlayer": "Импульс"}),
    "FallingThunderPlayer": ("staff", {"FallingThunderPlayer": "Удар", "FallingThunderProjectilePlayer": "Снаряд"}),
    "SpiralVolleyPlayer": ("bow", {"SpiralVolleyPlayer": "Стрела залпа"}),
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


# Учитываем только целиком разобранные наборы статов поддержки.
FAMILIES.update({
    "SupportIgnitePlayer": "ignition",
    "SupportBleedPlayer": "bleed", "SupportPoisonPlayer": "poison",
    "SupportDeepCutsPlayer": "deepCuts", "SupportDeadlyPoisonPlayer": "deadlyPoison",
    "SupportDeadlyIgnitesPlayer": "searingFlame", "SupportIgniteDurationPlayer": "eternalFlame",
    "SupportSwiftAfflictionPlayer": "swiftAffliction",
    "ProlongedDurationSupportPlayer": "prolongedDuration",
    "CompressedDurationSupportPlayer": "compressedDuration",
    "SupportHeightenedAccuracyPlayer": "heightenedAccuracy",
})
SINGLE = {
    "SupportControlledDestructionPlayer", "SupportConsideredCastingPlayer",
    "SupportIncreasedCriticalDamagePlayer", "SupportPinpointCriticalPlayer",
    "SupportElementalPenetrationPlayer", "SupportFirePenetrationPlayerTwo",
    "SupportMeleePhysicalDamagePlayer", "SupportShockPlayer", "SupportLastingShockPlayer",
    "SupportEscalatingPoisonPlayer", "SupportBloodlustPlayer",
}
FLAGS = {"global_cannot_crit": "noCrit", "hits_ignore_enemy_fire_resistance": "ignoreFire",
         "cannot_cause_bleeding": "noBleed"}
EFFECTS.update({
    "base_critical_strike_multiplier_+": "critBonus",
    "support_critical_damage_critical_strike_chance_+%_final": "critMore",
    "support_pinpoint_critical_strike_chance_+%_final": "critMore",
    "support_pinpoint_critical_strike_multiplier_+%_final": "bonusMore",
    "base_penetrate_elemental_resistances_%": "penetration",
    "support_melee_physical_damage_+%_final": "meleePhysical",
    "support_melee_physical_damage_attack_speed_+%_final": "attackMore",
    "support_additional_accurary_rating_+%_final": "accuracy",
    "support_ignition_chance_to_ignite_+%_final": "igniteChance", "faster_burn_%": "igniteFaster",
    "support_conduction_chance_to_shock_+%_final": "shockChance",
    "support_lasting_shock_chance_to_shock_+%_final": "shockChance",
    "shock_duration_+%": "shockDuration",
    "base_chance_to_inflict_bleeding_%": "bleedChance",
    "base_chance_to_poison_on_hit_%": "poisonChance",
    "support_deep_cuts_hit_damage_+%_final": "hitDamage",
    "support_deadly_poison_hit_damage_+%_final": "hitDamage",
    "support_stronger_ignites_hit_damage_+%_final": "hitDamage",
    "support_deep_cuts_bleeding_effect_+%_final": "bleedMagnitude",
    "support_deadly_poison_poison_effect_+%_final": "poisonMagnitude",
    "support_stronger_ignites_ignite_effect_+%_final": "igniteMagnitude",
    "mixed_maladies_poison_effect_+%_final_vs_bleeding": "poisonVsBleeding",
    "support_bloodlust_melee_physical_damage_+%_final_vs_bleeding_enemies": "bloodlust",
    "number_of_additional_poison_stacks": "extraPoison",
    "support_multi_poison_poison_duration_+%_final": "poisonDuration",
    "ignite_duration_+%": "igniteDuration",
    "support_rapid_decay_damage_over_time_+%_final": "dot",
    "support_swift_affliction_damaging_ailment_effect_+%_final": "ailmentMagnitude",
    "support_swift_affliction_skill_effect_and_damaging_ailment_duration_+%_final": "bothDurations",
    "support_reduced_duration_skill_effect_duration_+%_final": "duration",
    "support_more_duration_skill_effect_duration_+%_final": "duration",
    "support_reduced_duration_damage_+%_final": "damage",
})


def ailment_rules(keywords):
    import re

    def value(pattern):
        found = re.search(pattern, keywords)
        if not found:
            raise ValueError(f"Изменилась подсказка о состоянии {pattern}")
        return int(found[1])

    return dict(
        bleedPct=value(r"of Bleeding is .*?per second equal to (\d+)%"),
        bleedSeconds=value(r"Bleeding lasts \d+ seconds on players and (\d+) seconds on non-players"),
        movingBonus=value(r"Bleeding deals an extra (\d+)% damage while the target is moving"),
        poisonPct=value(r"of Poison is .*?per second equal to (\d+)%"),
        poisonSeconds=value(r"Poison is an .*?lasts (\d+) seconds by default"),
        ignitePct=value(r"of Ignite is .*?per second equal to (\d+)%"),
        igniteSeconds=value(r"Ignite is an .*?lasts for (\d+) seconds by default"),
        freezeSeconds=value(r"Freeze lasts (\d+) seconds on non-players"),
        flammabilitySeconds=value(r"Each instance of Flammability has its own independent duration, lasting (\d+) seconds"),
        flammabilityStep=value(r"1% chance to Ignite the target for every (\d+)%"),
        shockPct=value(r"Shock is an .*?causes targets to take (\d+)% increased damage"),
        shockSeconds=value(r"Shock is an .*?seconds on players or (\d+) seconds on non-players"),
        shockStep=value(r"1% chance to Shock for every (\d+)%"),
        witherPct=value(r"Withered applies (\d+)% increased Damage Over Time Taken"),
        witherLimit=value(r"Withered applies .*?inflicted up to (\d+) times"),
    )


QUALITY = {
    "base_projectile_speed_+%": "projectileSpeed",
    "active_skill_projectile_damage_+%_final_if_pierced_enemy": "pierced",
    "attack_speed_+%": "attackSpeed", "number_of_chains": "chains",
    "active_skill_shock_chance_+%_final": "shockChance",
    "base_skill_effect_duration": "durationMs",
    "skill_effect_duration_+%": "durationPct",
    "active_skill_critical_strike_chance_+%_final": "critMore",
    "active_skill_chill_effect_+%_final": "chillMagnitude",
    "contagion_number_of_additional_targets": "extraTargets",
    "spell_skills_fire_2_additional_projectiles_final_chance_%": "extraPairChance",
    "base_reduce_enemy_cold_resistance_%": "coldPenetration",
}


def offence_data(table, effects, links):
    groups = table("grantedeffectstatsets", 125)
    stats = table("stats", 106)
    quality = table("grantedeffectqualitystats", 144)
    rows = {quality.get(i, 0): i for i in range(quality.count)}
    if len(rows) != quality.count:
        raise ValueError("Повторная строка качества умения")
    result = {}
    for key, row in links.items():
        group = effects.get(row, 169)
        if group >= groups.count:
            continue
        fixed = pairs(stats, groups, group, 40, 56)
        entry = {}
        if "shock_effect_+%" in fixed:
            entry["shockMagnitude"] = fixed["shock_effect_+%"]
        if "active_skill_shock_chance_+%_final" in fixed:
            entry["shockChance"] = fixed["active_skill_shock_chance_+%_final"]
        if "active_skill_ignite_effect_+%_final" in fixed:
            entry["igniteMagnitude"] = fixed["active_skill_ignite_effect_+%_final"]
        if row in rows:
            values = pairs(stats, quality, rows[row], 16, 32)
            if values and values.keys() <= QUALITY.keys():
                entry["quality"] = {QUALITY[k]: v for k, v in values.items()}
        if entry:
            result[key] = entry
    return result


def pairs(stats, table, row, refs, numbers):
    keys = (stats.text(x) for x in table.array(row, refs))
    return dict(zip(keys, table.array(row, numbers, numbers=True), strict=True))


def support_effects(groups, stats, group):
    name = groups.text(group)
    family = next((value for key, value in FAMILIES.items() if name in (key, key+"Two", key+"Three")), None)
    if not family and name not in SINGLE:
        return {}
    out = {"family": family or name}
    fixed = pairs(stats, groups, group, 40, 56)
    flags = {stats.text(x) for x in groups.array(group, 24)}
    if fixed.keys() <= EFFECTS.keys() and flags <= FLAGS.keys():
        out["effects"] = {EFFECTS[k]: v for k, v in fixed.items()}
        out["effects"].update({FLAGS[flag]: 1 for flag in flags})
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
             "EssenceDrainDotPlayer": "chaos", "RaiseZombiePlayer": "zombie", "FlameWallPlayer": "fire"}
    records = {}
    indices = {}
    for key, row in links.items():
        for idx in [effects.get(row, 169), *effects.array(row, 185)]:
            if idx >= groups.count or groups.text(idx) not in names:
                continue
            fixed = pairs(stats, groups, idx, 40, 56)
            flags = {stats.text(x) for x in groups.array(idx, 24)}
            kind = names[groups.text(idx)]
            if groups.text(idx) == "FlameWallPlayer":
                records[key] = dict(kind=kind, durations={}, values={})
                indices[idx] = records[key]
                continue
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
        if "durations" in effect:
            props = pairs(stats, per, i, 124, 44)
            effect["durations"][per.get(i, 16)] = props["base_skill_effect_duration"]
        effect["values"][per.get(i, 16)] = value
    return records


# Дополнительные параметры ротации. Берём реальные эффекты, поскольку
# несколько записей базовых камней могут вести на один и тот же эффект.
FAMILIES.update({
    "SupportFeedingFrenzyPlayer": "feedingFrenzy",
    "SupportMeatShieldPlayer": "meatShield",
    "SupportEfficiencyPlayer": "efficiency",
    "SupportBoundlessEnergyPlayer": "boundlessEnergy",
    "SupportCooldownRecoveryPlayer": "cooldown",
})
SINGLE.update({"SupportEnergyRetentionPlayer", "SupportEnergyCapacitorPlayer",
               "SupportMinionMasteryPlayer", "SupportBloodMagicPlayer"})
EFFECTS.update({
    "feeding_frenzy_minion_damage_+%_final": "minionDamage",
    "feeding_frenzy_minion_damage_taken_+%_final": "minionTaken",
    "support_meat_shield_minion_damage_+%_final": "minionDamage",
    "support_minion_defensive_stance_minion_damage_taken_+%_final": "minionTaken",
    "supported_minion_skill_gem_level_+": "minionLevel",
    "support_inspiration_cost_+%_final": "costMore",
    "blood_magic_skill_life_cost_+%_final": "lifeCostMore",
    "base_skill_cost_life_instead_of_mana_%": "lifeInstead",
    "energy_generated_+%": "energy",
    "skill_maximum_energy_+%": "capacity",
    "trigger_skills_refund_half_energy_spent_chance_%": "refundHalf",
    "support_cooldown_reduction_cooldown_recovery_+%": "cooldown",
})

MINIONS = {
    "RaiseZombiePlayer": "Zombies/PlayerSummoned/PlayerSummonedZombie_",
    "SummonSkeletalReaversPlayer": "Skeletons/PlayerSummoned/SkeletonReaverPlayerSummoned",
    "SummonSkeletalBrutesPlayer": "Skeletons/PlayerSummoned/SkeletonBrutePlayerSummoned_",
    "SummonSkeletalSnipersPlayer": "Skeletons/PlayerSummoned/SkeletonArcherPlayerSummoned",
    "SummonSkeletalWarriorsPlayer": "Skeletons/PlayerSummoned/SkeletonWarriorPlayerSummoned",
}

TRIGGERS = {
    "MetaCastOnShockPlayer", "MetaCastOnIgnitePlayer", "MetaCastOnCritPlayer",
    "MetaCastOnFreezePlayer", "MetaCastOnElementalAilmentPlayer",
    "MetaCastWhileChannellingPlayer", "MetaCastOnBlockPlayer",
}
ENERGY = {
    "cast_on_crit_gain_X_centienergy_per_monster_power_on_crit": "critical",
    "cast_on_ignite_gain_X_centienergy_per_monster_power_on_ignite": "ignite",
    "cast_on_shock_gain_X_centienergy_per_monster_power_on_shock": "shock",
    "cast_on_freeze_gain_X_centienergy_per_monster_power_on_freeze": "freeze",
    "cast_on_block_gain_X_centienergy_on_block": "block",
}
ROTATION_QUALITY = {
    "raise_zombie_empowerment_effect_+%": "empowerment",
    "active_skill_minion_damage_+%_final": "minionDamage",
    "energy_generated_+%": "energy",
    "base_reservation_efficiency_+%": "reservation",
}


def summon_rules(table, stats):
    intrinsic = table("playerminionintrinsicstats", 20)
    rules = {stats.text(intrinsic.get(i, 0)): intrinsic.get(i, 16) for i in range(intrinsic.count)}
    scale = table("miniongemlevelscaling", 8)
    base = table("defaultmonsterstats", 88)
    if rules.get("global_always_hit") != 1 or scale.count != 40:
        raise ValueError("Изменились характеристики призванных существ")
    levels = {scale.get(i, 0): scale.get(i, 4) for i in range(scale.count)}
    if set(levels) != set(range(1, 41)) or not all(1 <= n <= base.count for n in levels.values()):
        raise ValueError("Недопустимый диапазон MinionGemLevelScaling")
    return dict(levels=levels, critBonus=rules["base_critical_hit_damage_bonus"],
                alwaysHit=rules["global_always_hit"],
                # В DefaultMonsterStats отдельная колонка для союзных существ.
                damage=[round(base.get(i, 40, "f"), 2) for i in range(base.count)])


def minion_profile(monsters, index, name, cast):
    row = index["Metadata/Monsters/" + MINIONS[name]]
    # В поле 284 хранится множитель здоровья.
    damage, interval = monsters.get(row, 280), monsters.get(row, 288)
    if not 0 < damage <= 500 or not 100 <= interval <= 5000:
        raise ValueError(f"Изменилась атака {name}")
    return dict(variety=monsters.text(row), damagePct=damage, attackMS=interval, castMS=cast)


def trigger_profile(groups, stats, main, other, values):
    base = pairs(stats, groups, main, 40, 56)
    source = pairs(stats, groups, other, 40, 56)
    flags = {stats.text(i) for i in groups.array(other, 24)}
    if "triggered_by_generic_ongoing_trigger" not in flags:
        raise ValueError("Изменился механизм срабатывания")
    entry = {ENERGY[k]: v / 100 for k, v in base.items() if k in ENERGY}
    if "cast_while_channelling_gain_X_energy_per_second_while_channelling" in base:
        entry["channel"] = base["cast_while_channelling_gain_X_energy_per_second_while_channelling"]
        entry["loss"] = base["cast_while_channelling_lose_X_energy_per_second_while_not_channelling"]
    if not entry:
        raise ValueError("Неизвестен источник энергии")
    return dict(**entry, gain=values, damage=source.get("trigger_meta_gem_damage_+%_final", 0),
                msPerEnergy=source["generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time"])


def rotation_data(table, effects, links, keywords):
    groups, stats = table("grantedeffectstatsets", 125), table("stats", 106)
    unique = groups.index()
    per = table("grantedeffectstatsetsperlevel", 180)
    quality = table("grantedeffectqualitystats", 144)
    qrows = {quality.get(i, 0): i for i in range(quality.count)}
    monsters = table("monstervarieties", 1046)
    indices = monsters.index()
    triggers, minions = {}, {}
    for key, row in links.items():
        name = effects.text(row)
        if name not in TRIGGERS and name not in MINIONS:
            continue
        if name in MINIONS:
            entry = minion_profile(monsters, indices, name, effects.get(row, 76))
            minions[key] = entry
        else:
            group = effects.get(row, 169)
            gain = {per.get(i, 16): pairs(stats, per, i, 124, 44).get("energy_generated_+%", 0)
                    for i in per.referencing(group)}
            entry = trigger_profile(groups, stats, group, unique["Support" + name], gain)
            triggers[key] = entry
        if row in qrows:
            values = pairs(stats, quality, qrows[row], 16, 32)
            if values and values.keys() <= ROTATION_QUALITY.keys():
                entry["quality"] = {ROTATION_QUALITY[k]: v for k, v in values.items()}
    special = minion_attacks(table, effects, groups, stats, per)
    for key, entry in minions.items():
        name = effects.text(links[key])
        if name in special:
            entry["special"] = special[name]
    return dict(minions=minions, triggers=triggers, summonRules=summon_rules(table, stats),
                chargeSkills=charge_skills(effects, groups, stats, per, links),
                recoveryRules=recovery_rules(table, keywords))


FAMILIES.update({"SupportLifeLeechPlayer": "lifeLeech",
                 "SupportChargeProfusionPlayer": "profusion",
                 "SupportHeavyStunEndurancePlayerOne": "enduringImpact",
                 "SupportHeavyStunEndurancePlayerTwo": "enduringImpact"})
SINGLE.update({"SupportManaLeechPlayer", "SupportOisinsOathPlayer", "SupportPerpetualChargePlayer",
               "SupportHeightenedChargesPlayer", "SupportChargeInhibitionPlayer"})
EFFECTS.update({
    "base_life_leech_from_physical_attack_damage_permyriad": "lifeLeechPerMyriad",
    "base_mana_leech_from_physical_attack_damage_permyriad": "manaLeechPerMyriad",
    "charge_skip_consume_chance_%": "keepCharge",
    "chance_to_gain_1_more_charge_%": "extraCharge",
    "chance_to_gain_1_more_random_charge_%": "randomCharge",
    "chance_%_to_double_effect_of_removing_charges": "doubleCharge",
    "support_charge_inhibitor_damage_+%_final_if_you_have_charge": "heldChargeDamage",
    "surpassing_chance_x%_to_gain_endurance_charge_per_monster_power_on_heavy_stun": "stunCharge",
})
FLAGS.update({
    "life_leech_from_source_not_removed_at_full_life": "retainLifeLeech",
    "mana_leech_from_elemental_instead": "elementalManaLeech",
    "cannot_consume_power_frenzy_endurance_charges": "noChargeSpend",
})


def recovery_rules(table, keywords):
    import re
    constants = table("gameconstants", 16)
    cap = constants.get(constants.index()["EffectiveMaxDamageForLeech"], 8)
    if f"Hits that deal more than {cap:,} total damage" not in keywords:
        raise ValueError("Изменился предел урона для похищения")
    for resource in ("Life", "Mana"):
        if (f"single instance of {resource} Leech at a time" not in keywords or
                f"all {resource} Leech is removed when {resource} is filled" not in keywords or
                "over a period of one second" not in keywords):
            raise ValueError("Проверьте правила похищения")
    charges = re.search(r"Charges last for (\d+) seconds by default", keywords)
    limit = re.search(r"players can have up to (\d+) of each type of Charge", keywords)
    rage = re.search(r"Rage grants (\d+)% more .*? per 1 Rage. By default, you have (\d+) maximum Rage", keywords)
    delay = re.search(r"Only one .*? every ([\d.]+) seconds can cause you to gain Rage", keywords)
    if not all((charges, limit, rage, delay)):
        raise ValueError("Изменились описания зарядов или свирепости")
    # Две одинаковые кривые в DefaultMonsterStats. Назначение колонок
    # остаётся гипотезой, поэтому передаём их как оценку с ручной заменой.
    base = table("defaultmonsterstats", 88)
    life, mana = ([base.get(i, col) for i in range(base.count)] for col in (60, 72))
    if life != mana or len(life) != 100 or sorted(life) != life or max(life) > 10000:
        raise ValueError("Проверьте уровни сопротивления похищению")
    return dict(leechCap=cap, leechSeconds=1, estimatedResistance=life,
                chargeLimit=int(limit[1]), chargeSeconds=int(charges[1]),
                rageDamage=int(rage[1]), rageLimit=int(rage[2]), rageInterval=float(delay[1]))


def minion_attacks(table, effects, groups, stats, per):
    levels = table("grantedeffectsperlevel", 120)
    costs = table("costtypes", 37)
    ids, sets = effects.index(), groups.index()

    def fixed(name):
        return pairs(stats, groups, sets[name], 40, 56)

    def attack(name):
        rows = list(per.referencing(sets[name]))
        if len(rows) != 1 or per.get(rows[0], 16) != 1:
            raise ValueError(f"Изменилась шкала урона {name}")
        return 10000 + per.get(rows[0], 176, "i")

    def interval(name):
        return levels.get(next(iter(levels.referencing(ids[name]))), 28)

    def command(name):
        row = ids[name]
        if [costs.text(x) for x in effects.array(row, 209)] != ["Mana"]:
            raise ValueError(f"Изменились затраты {name}")
        mana = {levels.get(i, 16): levels.array(i, 92, numbers=True)[0] for i in levels.referencing(row)}
        return dict(castMS=effects.get(row, 76), mana=mana)

    enrage = fixed("EnrageSkeletonReaverMinion")
    return {
        "SummonSkeletalBrutesPlayer": dict(kind="boneshatter", cooldownMS=interval("BoneshatterBruteMinion"),
            hit=attack("BoneshatterBruteMinion"), wave=attack("BoneshatterShockwaveBruteMinion")),
        "SummonSkeletalSnipersPlayer": dict(kind="gas", **command("CommandSkeletalSniperPlayer"),
            cooldownMS=interval("GasShotSkeletonSniperMinion"), hit=attack("GasShotSkeletonSniperMinion"),
            cloud=attack("GasShotCloudSkeletonSniperMinion"), explosion=attack("GasShotCloudExplodeSkeletonSniperMinion"),
            cloudMS=fixed("GasShotCloudSkeletonSniperMinion")["base_skill_effect_duration"]),
        "SummonSkeletalReaversPlayer": dict(kind="rage", **command("CommandSkeletalReaversPlayer"),
            rageOnHit=enrage["gain_x_rage_on_attack_hit"],
            speedPerRage=fixed("SummonSkeletalReaversPlayer")["attack_speed_+%_per_rage"]),
    }


def charge_skills(effects, groups, stats, per, links):
    sets = groups.index()

    def values(name):
        return pairs(stats, groups, sets[name], 40, 56)

    strike = values("FlickerStrikePlayer")
    arrow = values("SpiralVolleyPlayer")
    bolt = values("FallingThunderProjectilePlayer")
    stun = values("BoneshatterPlayer")
    cooldown = {per.get(i, 16): pairs(stats, per, i, 124, 44)["skill_combat_frenzy_x_ms_cooldown"]
                for i in per.referencing(sets["CombatFrenzyPlayer"])}
    cry = {}
    for i in per.referencing(sets["SeismicCryPlayer"]):
        flat = pairs(stats, per, i, 92, 28)
        cry[per.get(i, 16)] = [flat[f"secondary_{side}_base_physical_damage"] for side in ("minimum", "maximum")]
    actions = {
        "SeismicCryPlayer": dict(kind="warcry", damage=cry, castMS=effects.get(effects.index()["SeismicCryPlayer"], 76)),
        "FlickerStrikePlayer": dict(kind="repeat", repeats=strike["flicker_strike_additional_flickers_from_power_charges"],
                                    repeatSpeed=strike["flicker_strike_repeat_attack_speed_+%_final"]),
        "SpiralVolleyPlayer": dict(kind="volley", charged=arrow["spiral_volley_damage_+%_final_when_frenzy_charges_consumed"],
                                   perCharge=arrow["spiral_volley_damage_+%_final_per_frenzy_charge_consumed"]),
        "FallingThunderPlayer": dict(kind="thunder", charged=bolt["lightning_strike_damage_+%_final_when_charged"],
                                     perCharge=bolt["lightning_strike_damage_+%_final_per_power_charge"]),
        "BoneshatterPlayer": dict(kind="stun", grants=[stun["skill_grant_X_endurance_charges_against_"+rank+"_monsters"]
                                                       for rank in ("normal_and_magic", "rare", "unique")]),
        "SiphoningStrikePlayer": dict(kind="shock"),
        "CombatFrenzyPlayer": dict(kind="freeze", cooldownMS=cooldown),
    }
    return {key: actions[effects.text(row)] for key, row in links.items() if effects.text(row) in actions}
