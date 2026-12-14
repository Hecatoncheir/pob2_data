"""Данные целей и исходные числовые ряды для моделирования боя."""
from client_catalog import Table
from pins import BUILD, read


def bosses(table):
    monsters = table("monstervarieties", 1046)
    names = table("ru-monstervarieties", 1046)
    mods = table("mods", 693)
    translated = names.index()
    result = {}
    for key, i in monsters.index().items():
        flags = [mods.text(j) for offset in (80, 408) for j in monsters.array(i, offset)]
        kind = boss_kind(flags, key)
        if not kind:
            continue
        name = monsters.text(i, 272)
        if not name or name in {"Daemon", "Invisible"}:
            continue
        result[key] = dict(name=name, ru=names.text(translated[key], 272) or name,
                           kind=kind, mods=sorted(set(flags)))
    if not {"mapBoss", "pinnacle"}.issubset({m["kind"] for m in result.values()}):
        raise ValueError("Нет ожидаемых типов боссов")
    return result


def boss_kind(flags, key):
    if "PinnacleAtlasBoss" in flags or "MonsterMapBossPinnacle" in flags:
        return "pinnacle"
    if any(f.startswith("MonsterMapBossT") for f in flags):
        return "mapBoss"
    if any(f.startswith("MonsterUniqueT") for f in flags):
        return "mapBoss" if key.endswith("Map") else "unique"
    return ""


def armour(base, constants):
    start = constants["MonsterArmourBase"]
    step = constants["MonsterArmourIncremental"]
    factor = 1 + constants["MonsterArmourImprovement"] / 100
    values = [base.get(i, 32) for i in range(base.count)]
    expected = [int((start + n * step) * factor**n) for n in range(1, 101)]
    if values != expected:
        raise ValueError("Изменилась зависимость брони от уровня")
    return values


def resistances(source):
    # Пары из значений и границ. Номер варианта не доказывает редкость цели.
    result = {}
    for name, i in source.index().items():
        profiles = []
        for variant in range(4):
            parts = {}
            for j, element in enumerate(("Fire", "Cold", "Lightning", "Chaos")):
                offset = 8 + j * 128 + variant * 32
                values = source.array(i, offset, numbers=True)
                levels = source.array(i, offset + 16, numbers=True)
                if len(levels) != len(values) or levels != sorted(set(levels)) or levels[0] != 0:
                    raise ValueError("Изменились границы сопротивлений " + name)
                if any(values):
                    parts[element] = list(zip(levels, values))
            profiles.append(parts)
        result[name] = profiles
    return result


def difficulty(table, stats, name, size):
    rows = table(name, size)
    result = {}
    for i in range(rows.count):
        keys = [stats.text(rows.get(i, k)) for k in (12, 28)]
        if keys != ["map_hidden_monster_life_+%_final", "map_hidden_monster_damage_+%_final"]:
            raise ValueError("Изменились модификаторы карты")
        result[rows.get(i, 0)] = [rows.get(i, k, "i") for k in (4, 8)]
    return result


def reference_curves(rows):
    # Это три ряда чисел для сравнительных сценариев. Игра не маркирует их
    # как готовые пороги состояний или здоровье конкретного противника.
    curves = {}
    for column in (20, 48, 52):
        points = [rows.get(i, column, "i") for i in range(rows.count)]
        if len(points) != 100 or min(points) <= 0 or points != sorted(points):
            raise ValueError(f"Изменилась шкала DefaultMonsterStats, столбец {column}")
        curves[str(column)] = points
    return curves


def boss_thresholds(rows, stats):
    result = {}
    for i in range(rows.count):
        if stats.text(rows.get(i, 84)) != "ailment_threshold_pluspercent_final_for_map_boss":
            raise ValueError("Изменилась поправка к порогу босса карты")
        result[rows.get(i, 0)] = rows.get(i, 100, "i")
    return result


def build(root):
    def table(name, size):
        return Table(read(root, name + ".datc64"), size)

    raw = table("gameconstants", 16)
    constants = {raw.text(i): raw.get(i, 8, "i") / raw.get(i, 12, "i") for i in range(raw.count)}
    stats = table("stats", 106)
    return dict(build=BUILD, monsters=bosses(table),
                referenceCurves=reference_curves(table("defaultmonsterstats", 88)),
                bossThresholdPct=boss_thresholds(table("monstermapbossdifficulty", 104), stats),
                armour=armour(table("defaultmonsterstats", 88), constants),
                resistances=resistances(table("monsterresistances", 520)),
                maps=difficulty(table, stats, "monstermapdifficulty", 84),
                mapBosses=difficulty(table, stats, "monstermapbossdifficulty", 104),
                electrocution={k: constants[k] for k in ("ElectrocuteDuration", "ElectrocuteDamageScale",
                    "ElectrocuteThresholdModifier", "ElectrocuteModifierDuration")})
