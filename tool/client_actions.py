"""Действия камня и части удара по прямым ссылкам таблиц клиента."""
from collections import defaultdict
import json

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
        damage, values = {}, {}
        if attack:
            for i in damage_rows[key]:
                level = levels.get(i, 16)
                damage[level] = 10000 + levels.get(i, 176, "i")
                extra = pairs(stats, levels, i, 124, 44)
                if extra:
                    values[level] = extra
        return compact(id=groups.text(key), stats=pairs(stats, groups, key, 40, 56),
                       flags=[stats.text(x) for x in groups.array(key, 24)],
                       damage=damage, values=values)

    def action(key):
        skill = effects.get(key, 80)
        tags = [] if skill >= skills.count else [types.text(i) for i in skills.array(skill, 64)]
        keys = [effects.get(key, 169), *effects.array(key, 185)]
        attack = "Attack" in tags and "Hit" in tags
        charges = {uses.get(i, 16): [uses.get(i, 24), uses.get(i, 28)]
                   for i in use_rows[key] if uses.get(i, 28)}
        bonus = {}
        for i in quality_rows[key]:
            bonus.update(pairs(stats, quality, i, 16, 32))
        return compact(id=effects.text(key), tags=tags, cooldown=charges, quality=bonus,
                       parts=[part(k, attack) for k in keys if k < groups.count])

    def chain(row):
        return compact(root=action(links.get(row, 16)),
                       linked=[action(k) for k in links.array(row, 100)])

    ids = {base.text(gems.get(i, 0)): i for i in range(gems.count)}
    graph = {}
    for gem in json.loads(catalog.read_bytes())["gems"]:
        key = gem["id"]
        graph[key] = [chain(j) for j in gems.array(ids[key], 140)]
        if not graph[key]:
            raise ValueError(f"Нет действия у камня {key}")
    return dict(build=BUILD, actions=graph)
