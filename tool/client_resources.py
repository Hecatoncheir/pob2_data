"""Собирает автономные параметры ресурсов из отдельного снимка Steam 27353744."""
import re
from collections import defaultdict

from client_catalog import Table
from pins import BUILD, read


def growth(root):
    template = read(root, "character.ot").decode("utf-16")
    keywords = read(root, "keywordpopups.datc64").decode("utf-16le", errors="ignore")

    def value(text, pattern):
        return int(re.search(pattern, text)[1])

    return {
        "lifePerLevel": value(template, r"\blife_per_level = (\d+)"),
        "manaPerLevel": value(template, r"\bmana_per_level = (\d+)"),
        "lifePerStrength": value(keywords, r"\+(\d+) to maximum Life per 1 Strength"),
        "manaPerIntelligence": value(keywords, r"\+(\d+) to maximum Mana per 1 Intelligence"),
    }


TAGS = {"AppliesCurse", "Banner", "Minion", "CreatesMinion", "Companion", "Herald", "Meta",
        "CreatesSkeletonMinion", "Persistent"}
RULES = {
    "blasphemy_base_spirit_reservation_per_socketed_curse": "perCurse",
    "enduring_legacy_base_spirit_reservation_per_socketed_banner": "perBanner",
    "skill_reserves_X_life_permyriad_per_spirit_instead_of_spirit": "lifePerSpirit",
    "first_X_minions_have_0_base_spirit_reservation": "freeMinions",
}


def gem_links(table, base):
    skills = table("skillgems", 250)
    gems = table("gemeffects", 146)
    for i in range(skills.count):
        links = skills.array(i, 140)
        if links:
            yield base.text(skills.get(i, 0)), gems.get(links[0], 16)


def reservations(table, links):
    levels = table("grantedeffectsperlevel", 120)
    costs = defaultdict(dict)
    for i in range(levels.count):
        costs[levels.get(i, 0)][levels.get(i, 16)] = levels.get(i, 84)
    result = {}
    for key, effect in links.items():
        by_level = costs[effect]
        if any(by_level.values()):
            result[key] = [by_level.get(level, -1) for level in range(1, max(by_level) + 1)]
    return result


def skill_rules(table, links):
    effects = table("grantedeffects", 298)
    sets = table("grantedeffectstatsets", 125)
    stats = table("stats", 106)
    active = table("activeskills", 348)
    types = table("activeskilltype", 24)
    result = {}
    for key, effect in links.items():
        if effect >= effects.count:
            continue
        row = effects.get(effect, 80)
        group = effects.get(effect, 169)
        rule = {}
        if row < active.count:
            tags = {types.text(ref) for ref in active.array(row, 64)}
            if TAGS & tags:
                rule["tags"] = sorted(TAGS & tags)
        if group < sets.count:
            pairs = zip(sets.array(group, 40), sets.array(group, 56, numbers=True))
            rule.update({RULES[name]: value for ref, value in pairs
                         if (name := stats.text(ref)) in RULES})
        if rule:
            result[key] = rule
    return result


def sceptres(table, base):
    spirit = table("itemspirit", 20)
    ru = table("ru-baseitemtypes", 365)
    index = ru.index()
    result = {}
    for i in range(spirit.count):
        item = spirit.get(i, 0)
        names = [base.text(item, 32), ru.text(index[base.text(item)], 32)]
        for name in names:
            value = spirit.get(i, 16)
            if result.setdefault(name, value) != value:
                raise ValueError(f"Разные значения духа для {name}")
    return result


def build(root):
    def table(name, size):
        return Table(read(root, name + ".datc64"), size)

    chars = table("characters", 672)
    base = table("baseitemtypes", 365)
    links = dict(gem_links(table, base))
    classes = {chars.text(i, 8): dict(life=chars.get(i, 32), mana=chars.get(i, 36))
               for i in range(chars.count)}
    return dict(build=BUILD, **growth(root), classes=classes,
                sceptres=sceptres(table, base), reservation=reservations(table, links),
                rules=skill_rules(table, links))
