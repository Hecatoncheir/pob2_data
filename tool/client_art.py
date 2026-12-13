"""Сопоставить предметы и камни с DDS из отдельного снимка клиента 27353744."""
import hashlib
import json
import shutil

from client_catalog import ROOT, Table, gems, items, sources

WIDTH = {
    "activeskills": 348, "itemvisualidentity": 1033, "supportgems": 94,
    "uniquestashlayout": 83, "words": 64, "ru-words": 64,
}


def read_tables(directory):
    hashes = json.loads((ROOT / "art.sha256.json").read_text())
    for name, width in WIDTH.items():
        filename = name + ".datc64"
        data = (directory / filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != hashes[filename]:
            raise ValueError(f"Неизвестная версия таблицы {filename}")
        yield name, Table(data, width)


def inventory_image(t, index):
    visual = t["baseitemtypes"].get(index, 124, "Q")
    return t["itemvisualidentity"].text(visual, 8).lower()


def skill_image(t, row, supports):
    if row in supports:
        return supports[row]
    effect = t["skillgems"].array(row, 140)[0]
    granted = t["gemeffects"].get(effect, 16, "Q")
    active = t["grantedeffects"].get(granted, 80, "Q")
    if active >= t["activeskills"].count:
        return ""
    return t["activeskills"].text(active, 40).lower()


def gem_art(t, files):
    skills, support = t["skillgems"], t["supportgems"]
    supports = {support.get(i, 0, "Q"): support.text(i, 20).lower() for i in range(support.count)}
    known = {gem["id"] for gem in gems(t)}
    for row in range(skills.count):
        index = skills.get(row, 0, "Q")
        key = t["baseitemtypes"].text(index)
        if key in known:
            image = skill_image(t, row, supports)
            stone = inventory_image(t, index)
            yield "gem/" + key, image if files is None or image in files else stone
            yield "inventory/" + key, stone


def item_art(t):
    base, ru = t["baseitemtypes"], t["ru-baseitemtypes"]
    russian = ru.index()
    known = {item["name"] for item in items(t)}
    for i in range(base.count):
        name, key = base.text(i, 32), base.text(i)
        if name not in known and "/Flasks/" not in key:
            continue
        path = inventory_image(t, i)
        yield "item/" + name, path
        yield "item/" + ru.text(russian[key], 32), path
    layout = t["uniquestashlayout"]
    for row in range(layout.count):
        word = layout.get(row, 0, "Q")
        visual = layout.get(row, 16, "Q")
        path = t["itemvisualidentity"].text(visual, 8).lower()
        yield "unique/" + t["words"].text(word, 4), path
        yield "unique/" + t["ru-words"].text(word, 48), path


def prepare(source, directory, output):
    _, tables = sources(source)
    tables.update(read_tables(directory))
    files = {path.relative_to(directory).as_posix().lower(): path
             for path in (directory / "art").rglob("*") if path.suffix.lower() == ".dds"}
    images = {}
    for key, path in (*gem_art(tables, files), *item_art(tables)):
        if path in files and not key.endswith("/"):
            images.setdefault(key, path)
    paths = sorted(set(images.values()))
    if len(paths) != 3111 or len(images) != 7732:
        raise ValueError(f"Неполный снимок. Файлов {len(paths)}, имён {len(images)}")
    output.mkdir()
    names = {path: f"{i}.dds" for i, path in enumerate(paths)}
    for path, name in names.items():
        shutil.copyfile(files[path], output / name)
    manifest = {key: names[path] for key, path in images.items()}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    print("Текстур", len(paths), "имён", len(images))
