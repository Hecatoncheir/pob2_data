"""Собирает штрафы, пределы и строки предметов из снимка клиента Steam 27353744."""
import re

from client_catalog import Table
from client_resources import read
from native_tree import plain

NAMES = ("Fire", "Cold", "Lightning", "Chaos")


def penalties(root):
    table = Table(read(root, "resistancepenaltyperarealevel.datc64"), 8)
    levels = [table.get(i, 0) for i in range(table.count)]
    if levels != list(range(1, 101)):
        raise ValueError("Ожидались уровни областей от 1 до 100")
    return [table.get(i, 4, "i") for i in range(table.count)]


def properties(root):
    stats = {
        "base_resist_all_elements_%": [name+"Resist" for name in NAMES[:3]],
        "resist_all_%": [name+"Resist" for name in NAMES],
        "additional_maximum_all_elemental_resistances_%": [name+"ResistMax" for name in NAMES[:3]],
        "additional_maximum_all_resistances_%": [name+"ResistMax" for name in NAMES],
    }
    for i, name in enumerate(NAMES):
        key = name.lower()+"_damage_resistance_%"
        stats["base_"+key] = [name+"Resist"]
        stats["base_maximum_"+key] = [name+"ResistMax"]
        for other in NAMES[:i]:
            stats[other.lower()+"_and_"+key] = [other+"Resist", name+"Resist"]
    text = read(root, "stat_descriptions.csd").decode("utf-16").replace("\r\n", "\n")
    result = {}
    for block in text.split("description\n"):
        key = block.partition("\n")[0].strip().removeprefix("1 ")
        if key not in stats:
            continue
        for language in (block, block.split('lang "Russian"', 1)[1]):
            line = re.search(r'# "\{0:\+d\}(% [^"]+)"', language.split('lang "', 1)[0])
            result[plain(line[1]).lower()] = stats[key]
    if len(result) != len(stats)*2:
        raise ValueError("Не все строки сопротивлений найдены")
    return result


def build(root):
    template = read(root, "character.ot").decode("utf-16")
    keywords = read(root, "keywordpopups.datc64").decode("utf-16le", errors="ignore")
    base = int(re.search(r"\bbase_maximum_all_resistances_% = (\d+)", template)[1])
    limit = int(re.search(r"Maximum resistances cannot be raised above (\d+)%", keywords)[1])
    return dict(build="27353744", base=base, limit=limit,
                penalties=penalties(root), properties=properties(root))
