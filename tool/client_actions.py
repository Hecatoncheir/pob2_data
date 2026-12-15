"""Действия камня и части удара по прямым ссылкам таблиц клиента."""
from collections import defaultdict
import json
import re

from client_catalog import Table
from client_combat import pairs
from pins import BUILD, read


def by_owner(table):
    rows = defaultdict(list)
    for row in range(table.count):
        rows[table.get(row, 0)].append(row)
    return rows


def compact(**fields):
    return {k: v for k, v in fields.items() if v}


def action_kind(tags, support=False):
    """Роль нужна для выбора расчёта. Все исходные признаки сохраняются отдельно."""
    if support:
        return "support"
    if "Hit" in tags and "Attack" in tags:
        return "attack"
    if "Hit" in tags and "Spell" in tags:
        return "spell"
    for tag, kind in (("AppliesCurse", "curse"), ("CreatesMinion", "summon"),
                      ("Meta", "trigger"), ("DamageOverTime", "dot"), ("Buff", "buff"),
                      ("HasReservation", "reservation"), ("Warcry", "warcry")):
        if tag in tags:
            return kind
    return "action"


def build(folder, catalog):
    def table(name, width):
        return Table(read(folder, name + ".datc64"), width)

    base = table("baseitemtypes", 365)
    gems = table("skillgems", 250)
    links = table("gemeffects", 146)
    effects = table("grantedeffects", 298)
    skills = table("activeskills", 348)
    types = table("activeskilltype", 24)
    groups = table("grantedeffectstatsets", 125)
    stats = table("stats", 106)
    levels = table("grantedeffectstatsetsperlevel", 180)
    uses = table("grantedeffectsperlevel", 120)
    quality = table("grantedeffectqualitystats", 144)
    damage_rows = by_owner(levels)
    use_rows = by_owner(uses)
    quality_rows = by_owner(quality)

    def part(key, attack):
        damage, values, base, critical = {}, {}, {}, {}
        for i in damage_rows[key]:
            level = levels.get(i, 16)
            if attack:
                damage[level] = 10000 + levels.get(i, 176, "i")
            fixed = pairs(stats, levels, i, 92, 28)
            extra = pairs(stats, levels, i, 124, 44)
            if groups.text(key) in {"ContagionPlayer", "EssenceDrainDotPlayer", "TornadoPlayer"}:
                extra.update(fixed)
            if fixed:
                base[level] = fixed
            if extra:
                values[level] = extra
            chance = levels.get(i, 20, "i")
            if chance > 0:
                critical[level] = chance
        return compact(id=groups.text(key), stats=pairs(stats, groups, key, 40, 56),
                       flags=[stats.text(x) for x in groups.array(key, 24)],
                       damage=damage, values=values, base=base, critical=critical)

    def action(key, support=False):
        skill = effects.get(key, 80)
        tags = [] if skill >= skills.count else [types.text(i) for i in skills.array(skill, 64)]
        keys = [effects.get(key, 169), *effects.array(key, 185)]
        attack = "Attack" in tags and "Hit" in tags
        charges = {uses.get(i, 16): [uses.get(i, 24), uses.get(i, 28)]
                   for i in use_rows[key] if uses.get(i, 28)}
        bonus = {}
        for i in quality_rows[key]:
            bonus.update(pairs(stats, quality, i, 16, 32))
        return compact(id=effects.text(key), kind=action_kind(tags, support), tags=tags, cooldown=charges, quality=bonus,
                       parts=[part(k, attack) for k in keys if k < groups.count])

    def chain(row, gem, tabs):
        return compact(root=action(links.get(row, 16), gem["support"]), categories=tabs,
                       unused=gem["name"].startswith("[DNT-UNUSED]"),
                       linked=[action(k) for k in links.array(row, 100)])

    ids = {base.text(gems.get(i, 0)): i for i in range(gems.count)}
    graph = {}
    for gem in json.loads(catalog.read_bytes())["gems"]:
        key = gem["id"]
        row = ids[key]
        tabs = gems.array(row, 107)
        graph[key] = [chain(j, gem, tabs) for j in gems.array(row, 140)]
        if not graph[key]:
            raise ValueError(f"Нет действия у камня {key}")
    keywords = read(folder, "keywordpopups.datc64").decode("utf-16le", errors="ignore")
    return dict(build=BUILD, actions=graph, hazards=hazard_rules(keywords))


def hazard_rules(keywords):
    """Значения описаний клиента. При изменении формулировки требуем сверку."""
    def values(pattern):
        found = re.search(pattern, keywords)
        if not found:
            raise ValueError(f"Изменилась подсказка GGG для правила {pattern}")
        return [int(x) for x in found.groups()]

    def one(pattern):
        result, = values(pattern)
        return result

    sight = values(r"Stolen Sight \[Buff\] grants:[^%]+?(\d+)% more \[Accuracy[^\x00%]+?(\d+)% more \[Evasion[^\x00%]+?(\d+)% increased \[Critical")
    uses = values(r"Freeze can be .*? (\d+) additional time .*? or (\d+) additional times")
    if uses != values(r"Electrocution can be .*? (\d+) additional time .*? or (\d+) additional times"):
        raise ValueError("Разные правила расходования заморозки и электризации")
    maim = values(r"Maimed enemies suffer from (\d+)% .*? Movement Speed and (\d+)% reduced .*? Maim lasts for (\d+) seconds")
    cull = values(r"Culling Strikes kill Normal enemies .*?(\d+)% .*?Magic enemies .*?(\d+)%, Rare at (\d+)% and Unique at (\d+)%")
    primed = values(r"Normal enemies are Primed for \[Freeze\].*?(\d+)% Freeze buildup.*?Magic enemies .*?(\d+)% buildup, Rare at (\d+)%, and Unique at (\d+)%")
    normal, magic = values(r"Players Break (\d+) times Armour against Normal Monsters and (\d+) times Armour against Magic Monsters")
    return dict(presence=one(r"Your Presence is .*? a (\d+) metre radius"),
                armourBreakSeconds=one(r"is Fully Broken for (\d+) seconds, or \d+ seconds for players"),
                normalBreakMultiplier=normal, magicBreakMultiplier=magic,
                brokenArmourPct=one(r"non-player targets with Fully Broken .*? take (\d+)% increased \[Physical\] damage from"),
                sunderedArmourPct=one(r"Sundered Armour is .*? by an additional (\d+)%"),
                primedFreeze=primed, dazeSeconds=one(r"Daze lasts for (\d+) seconds"),
                sight=sight, additionalUses=uses, maim=maim, cull=cull,
                impalePct=one(r"Impale is .*? stores (\d+)%"),
                impaleLimit=one(r"a maximum of (\d+) Impale"),
                impalePoisonPct=one(r"erupt, dealing unscalable \[Physical\] damage equal to (\d+)%"),
                electrocuteSeconds=one(r"Electrocution is .*? lasts (\d+) seconds"))
