"""Добавляет в локальный каталог описания умений и русский словарь клиента."""
import hashlib
import json
import re
from collections import defaultdict

from client_catalog import ROOT, Table, gems, items, sources
from native_tree import build, plain

FIELD = re.compile(r"\{(\d+)(?::[^}]+)?\}")
NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?")


def read(directory, filename):
    data = (directory / filename).read_bytes()
    hashes = json.loads((ROOT / "text.sha256.json").read_text())
    if hashlib.sha256(data).hexdigest() != hashes[filename]:
        raise ValueError(f"Другая версия файла {filename}")
    return data


def descriptions(t, row, active, lang):
    text = t[lang + "gemeffects"].text(row, 32)
    if not text and active < t["activeskills"].count:
        text = t[lang + "activeskills"].text(active, 16)
    return plain(text.replace("\\n", "\n"))


def gem_text(t):
    skills = t["skillgems"]
    for i in range(skills.count):
        effect = skills.array(i, 140)[0]
        granted = t["gemeffects"].get(effect, 16, "Q")
        active = t["grantedeffects"].get(granted, 80, "Q")
        key = t["baseitemtypes"].text(skills.get(i, 0, "Q"))
        yield key, (descriptions(t, effect, active, ""), descriptions(t, effect, active, "ru-"))


def formats(block):
    rows = re.findall(r'^\s*([^"\n]+?)\s+"([^"\n]+)"', block, re.M)
    return {cond.strip(): plain(text) for cond, text in rows}


def templates(directory):
    for name in ("passive_skill_stat_descriptions.csd", "stat_descriptions.csd"):
        source = read(directory, name).decode("utf-16")
        for group in re.split(r"(?m)^description\b", source):
            parts = re.split(r'\blang "([^"]+)"', group)
            langs = dict(zip(parts[1::2], parts[2::2]))
            if "Russian" not in langs:
                continue
            russian = formats(langs["Russian"])
            for key, en in formats(parts[0]).items():
                if key in russian:
                    yield en, russian[key]


def substitute(source, english, russian):
    # Переносим только значения, уже вычисленные GGG. Литералы вроде 6 м должны совпасть.
    pattern = ("(" + NUMBER.pattern + ")").join(re.escape(s) for s in FIELD.split(english)[::2])
    match = re.fullmatch(pattern, source)
    if not match:
        return
    ids = FIELD.findall(english)
    if sorted(ids) != sorted(FIELD.findall(russian)):
        return
    values = dict(zip(ids, match.groups()))
    if len(ids) == len(values):
        return FIELD.sub(lambda m: values[m[1]], russian)


def stat_text(directory, graph):
    lookup = defaultdict(list)
    for en, ru in templates(directory):
        lookup[NUMBER.sub("#", FIELD.sub("#", en))].append((en, ru))
    nodes = list(graph["nodes"].values())
    for c in graph["classes"].values():
        nodes.extend(c["overrides"].values())
        for branch in c["branches"]:
            nodes.extend(branch.get("overrides", {}).values())
    lines = {line for node in nodes for line in node["lines"]}
    result = {}
    for line in sorted(lines):
        for en, ru in lookup[NUMBER.sub("#", line)]:
            translated = substitute(line, en, ru)
            if translated:
                result[line] = translated
                break
    print("Переведено уникальных строк дерева", len(result), "из", len(lines))
    return result


def ascendancies(tree, directory):
    en = Table(read(directory, "ascendancy.datc64"), 165)
    ru = Table(read(directory, "ru-ascendancy.datc64"), 165)
    index = ru.index()
    known = {a["id"] for c in tree["classes"] for a in c.get("ascendancies", []) if a.get("name")}
    for row in range(en.count):
        key = en.text(row)
        if key in known:
            for column in (44, 52):
                yield en.text(row, column), ru.text(index[key], column)


def translations(t, tree, directory):
    texts = stat_text(directory, build(tree))
    en, ru = t["passiveskills"], t["ru-passiveskills"]
    index = ru.index()
    for i in range(en.count):
        name = en.text(i, 50)
        if name and en.text(i) in index and "DNT" not in ru.text(index[en.text(i)], 50):
            texts.setdefault(name, ru.text(index[en.text(i)], 50))
    texts.update(ascendancies(tree, directory))
    return {k: v for k, v in texts.items() if v and k != v and "DNT" not in v and "DNT" not in k}


def prepare(archive, directory, output):
    tree, tables = sources(archive)
    for name, width in [("activeskills", 348), ("ru-activeskills", 348), ("ru-gemeffects", 146)]:
        tables[name] = Table(read(directory, name + ".datc64"), width)
    catalog = list(gems(tables))
    infos = dict(gem_text(tables))
    for gem in catalog:
        gem["description"], gem["descriptionRu"] = infos[gem["id"]]
    result = dict(build=27353744, gems=catalog, items=list(items(tables)),
                  texts=translations(tables, tree, directory))
    with output.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(result, out, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print("Камней с описанием", sum(bool(v["description"]) for v in catalog))
