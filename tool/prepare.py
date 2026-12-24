"""Локальная подготовка данных. Входные архивы открываются только для чтения."""
import argparse
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from zipfile import ZipFile

import client_art
import client_affinities
import client_catalog
import client_actions
import client_encounters
import client_meta
import client_resistances
import client_resources
import client_text
import native_tree

from pins import PINS, ROOT, TREE, PREVIOUS


def table_path(name):
    if name == "monster.ot":
        return "metadata/monsters/monster.ot"
    if name == "character.ot":
        return "metadata/characters/character.ot"
    if name.endswith(".csd"):
        return "data/statdescriptions/" + name
    return "data/balance/" + name.replace("ru-", "russian/")


def unpack(bundles, folder, requested):
    command = ["node", ROOT / "tool/bundles.mjs", bundles, folder]
    return json.loads(subprocess.check_output(command, input=json.dumps(requested).encode()))


def scan(bundles, folder):
    expected = dict(PINS["files"])
    expected["war.dds"] = PINS["portrait"]["sha256"]
    paths = {name: table_path(name) for name in expected}
    paths["war.dds"] = PINS["portrait"]["path"]
    result = unpack(bundles, folder, paths)
    actual = result["files"]
    changed = {n: {"expected": v, "actual": actual.get(n)}
               for n, v in expected.items() if actual.get(n) != v}
    if result["index"] != PINS["indexSHA256"]:
        changed["_.index.bin"] = {"expected": PINS["indexSHA256"], "actual": result["index"]}
    return {"index": result["index"], "checked": len(expected), "changed": changed}


def encode(data, *, ascii_only=False, indent=None):
    text = json.dumps(data, sort_keys=True, ensure_ascii=ascii_only, indent=indent,
                      separators=None if indent else (",", ":"))
    return text.encode("utf-8")


def copy_tree(source, target):
    """GGG может обновить дерево до появления тега с номером версии."""
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest == TREE["archiveSHA256"]:
        shutil.copyfile(source, target)
        return
    if digest != TREE.get("originalSHA256"):
        raise ValueError("Изменился архив дерева GGG")
    prefix = f"poe2-skilltree-export-{TREE['commit']}/"
    root = f"poe2-skilltree-export-{TREE['version']}/"
    with ZipFile(source) as archive, ZipFile(target, "x") as output:
        for entry in archive.infolist():
            if not entry.filename.startswith(prefix):
                raise ValueError("Неверная корневая папка экспорта GGG")
            body = archive.read(entry)
            entry.filename = root + entry.filename.removeprefix(prefix)
            output.writestr(entry, body)
    if hashlib.sha256(target.read_bytes()).hexdigest() != TREE["archiveSHA256"]:
        raise ValueError("Изменилось содержимое комплекта дерева GGG")


def tree_bytes(source, tree, *, tables=None):
    version, digest = tree["version"], tree["dataSHA256"]
    if hashlib.sha256(source).hexdigest() != digest:
        raise ValueError(f"Не совпала контрольная сумма дерева GGG {version}")
    export = json.loads(source)
    flags = native_tree.quest_flags(export["nodes"], *tables) if tables else {}
    if tree == TREE and not flags:
        raise ValueError("Для текущего дерева нужны условия открытия из таблиц клиента")
    raw = encode(native_tree.build(export, version, flags=flags))
    return gzip.compress(raw, compresslevel=9, mtime=0)


def source_zip(folder, ggg):
    path = folder / "source.zip"
    with ZipFile(path, "x") as archive:
        archive.writestr("ggg.json", ggg)
        for key in client_catalog.WIDTH:
            name = key + ".datc64"
            archive.write(folder / name, name)
    return path


def textures(archive, folder):
    _, tables = client_catalog.sources(archive)
    tables.update(client_art.read_tables(folder))
    paths = {p for _, p in client_art.item_art(tables)}
    for available in (None, set()):
        paths.update(p for _, p in client_art.gem_art(tables, available))
    return {p: p for p in paths if p.startswith("art/") and p.endswith(".dds")}


def prepare_art(bundles, folder, archive, ui):
    from PIL import Image

    images = unpack(bundles, folder, textures(archive, folder))
    if images["index"] != PINS["indexSHA256"]:
        raise ValueError("Индекс изменился во время подготовки")
    stage = folder / "stage"
    client_art.prepare(archive, folder, stage)
    subprocess.run(["go", "run", "./tool/artpack", stage / "manifest.json", ui / "client-art.zip"],
                   cwd=ROOT, check=True)
    with Image.open(folder / "war.dds") as im:
        if im.size != (1500, 1500):
            raise ValueError("Изменился формат портрета восхождения")
        im.save(ui / "warbringer.webp", lossless=True, exact=True)


def prepare_client(folder, archive, engine, ui):
    catalog = ui / "client-data.json"
    client_text.prepare(archive, folder, catalog)
    result = {
        "clientmeta": encode(client_meta.build(folder, catalog), ascii_only=True),
        "resource": encode(client_resources.build(folder)),
        "resistance": encode(client_resistances.build(folder), indent=2),
    }
    for key, raw in result.items():
        (engine / key).mkdir()
        # Отпечаток clientmeta вычисляется по компактному JSON без перевода строки.
        (engine / key / "client.json").write_bytes(raw if key == "clientmeta" else raw + b"\n")
    (engine / "clientmeta/actions.json").write_bytes(encode(client_actions.build(folder, catalog)) + b"\n")
    (engine / "clientmeta/affinities.json").write_bytes(encode(client_affinities.build(folder)) + b"\n")
    (engine / "clientmeta/encounters.json").write_bytes(encode(client_encounters.build(folder)) + b"\n")


def prepare(args, folder):
    target = folder / "data"
    engine = target / "engine"
    ui = target / "ui"
    native = engine / "native"
    native.mkdir(parents=True)
    ui.mkdir()
    copy_tree(args.tree, ui / "ggg-tree.zip")
    with ZipFile(ui / "ggg-tree.zip") as export:
        ggg = export.read(f"poe2-skilltree-export-{TREE['version']}/data.json")
    tables = (client_catalog.Table((folder / "passiveskills.datc64").read_bytes(), 500),
              client_catalog.Table((folder / "questflags.datc64").read_bytes(), 12))
    (native / "tree.json.gz").write_bytes(tree_bytes(ggg, TREE, tables=tables))
    previous = native / "previous.json.gz"
    if args.previous:
        previous.write_bytes(tree_bytes(args.previous.read_bytes(), PREVIOUS))
    else:
        shutil.copyfile(ROOT / "data/engine/native/previous.json.gz", previous)
    if json.loads(gzip.decompress(previous.read_bytes()))["version"] != PREVIOUS["version"]:
        raise ValueError("Обновите архивный граф или укажите --previous")
    archive = source_zip(folder, ggg)
    prepare_client(folder, archive, engine, ui)
    prepare_art(args.bundles, folder, archive, ui)
    if args.out.exists():
        raise FileExistsError(args.out)
    target.rename(args.out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["scan", "prepare"])
    parser.add_argument("--bundles", type=Path, required=True)
    parser.add_argument("--tree", type=Path, default=ROOT / "data/ui/ggg-tree.zip")
    parser.add_argument("--previous", type=Path, help="Официальный data.json прежнего дерева GGG")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    args.bundles = args.bundles.resolve(strict=True)
    parent = ROOT / ".work"
    if args.command == "prepare":
        if not args.out or args.out.exists() or args.out.is_symlink():
            parser.error("Нужна новая папка --out")
        args.out = args.out.resolve()
        parent = args.out.parent
    parent = parent.resolve()
    client = args.bundles.parent
    installed = any(client.glob("PathOfExile*.exe"))
    if parent.is_relative_to(args.bundles) or (installed and parent.is_relative_to(client)):
        parser.error("Выберите отдельное место вне папки клиента и его архивов")
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as temp:
        folder = Path(temp)
        report = scan(args.bundles, folder)
        print(json.dumps(report, indent=2), flush=True)
        if report["changed"]:
            raise SystemExit(4)
        if args.command == "prepare":
            with redirect_stdout(sys.stderr):
                prepare(args, folder)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError, subprocess.CalledProcessError) as error:
        print(f"Не удалось подготовить данные. {error}", file=sys.stderr)
        raise SystemExit(1) from error
