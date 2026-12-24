"""Ступени «Наказа Бледного владыки» и метки свойств предметов клиента GGG."""
import re
from collections import Counter, defaultdict

from client_catalog import Table
from client_text import FIELD, formats
from pins import BUILD, read


def affinity_rows(table):
    rows = table("affinities", 184)
    tiers = table("affinitytiers", 16)
    types = table("affinitytypes", 48)
    selectors = table("affinitystats", 32)
    stats = table("stats", 106)
    tags = table("tags", 44)
    seen = set()
    for i in range(rows.count):
        tier = rows.get(i, 0, "Q")
        n = rows.get(i, 16)
        kind = rows.get(i, 28, "Q")
        count = tiers.get(tier, 8)
        if (tier, n) in seen or not 1 <= n <= tiers.get(tier, 12) or not 1 <= count <= 7:
            raise ValueError(f"Недопустимый вариант Affinities {i}")
        seen.add((tier, n))
        tag = tags.text(types.get(kind, 0, "Q"))
        counter = stats.text(types.get(kind, 16, "Q"))
        selector = stats.text(selectors.get(tier, 0, "Q"))
        if counter != f"number_of_equipped_items_with_{tag}_mods" or selectors.get(tier, 16) != tier:
            raise ValueError(f"Изменилась схема AffinityTypes или AffinityStats в строке {i}")
        bonuses = []
        for j in range(count):
            key = stats.text(rows.get(i, 44 + 16*j, "Q"))
            bonuses.append(dict(stat=key, value=rows.get(i, 156 + 4*j, "i")))
        yield dict(name=rows.text(i, 20), tier=tier+1, index=n, tag=tag, counter=counter,
                   selector=selector, bonuses=bonuses)
    if sum(tiers.get(i, 12) for i in range(tiers.count)) != len(seen):
        raise ValueError("Не все варианты AffinityTiers найдены")


def mod_tags(table, allowed):
    mods, tags, stats = table("mods", 693), table("tags", 44), table("stats", 106)
    primary = defaultdict(Counter)
    single = defaultdict(Counter)
    for i in range(mods.count):
        key = mods.get(i, 30, "Q")
        if key >= stats.count:
            continue
        labels = allowed.intersection(tags.text(j) for j in mods.array(i, 523))
        if not labels:
            continue
        # Для одиночного свойства сведения надёжнее, чем для части составного мода.
        name = stats.text(key)
        group = tuple(sorted(labels))
        primary[name][group] += 1
        if mods.get(i, 46, "Q") >= stats.count:
            single[name][group] += 1
    # При импорте текста без ID берём наиболее частый набор меток для этого параметра.
    return {key: (single[key] or counts).most_common(1)[0][0] for key, counts in primary.items()}


def template(text):
    text = FIELD.sub("#", text.lower().replace("ё", "е"))
    return " ".join(re.sub(r"[+−-]?(?:\d+(?:[.,]\d+)?|#)", "#", text).split())


def property_templates(source, labels):
    candidates = defaultdict(set)
    for group in re.split(r"(?m)^description\b", source):
        parts = re.split(r'\blang "([^"]+)"', group)
        header = parts[0].strip().split("\n", 1)[0].split()
        if len(header) < 2 or not header[0].isdigit():
            continue
        keys = header[1:]
        matched = {tag for key in keys for tag in labels.get(key, ())}
        if not matched:
            continue
        ru = dict(zip(parts[1::2], parts[2::2])).get("Russian", "")
        for block in (parts[0], ru):
            for text in formats(block).values():
                line = template(text)
                if line and "\\n" not in line and len(line) <= 240:
                    candidates[line].add(tuple(sorted(matched)))
    # Без ID модификатора из одинаковых строк можно вывести лишь общие метки.
    for line, variants in candidates.items():
        common = set.intersection(*(set(tags) for tags in variants))
        if common:
            yield line, sorted(common)


def build(folder):
    def table(name, width):
        return Table(read(folder, name + ".datc64"), width)
    rows = list(affinity_rows(table))
    tags = mod_tags(table, {r["tag"] for r in rows})
    source = read(folder, "stat_descriptions.csd").decode("utf-16")
    return dict(build=BUILD, variants=rows, properties=dict(property_templates(source, tags)))
