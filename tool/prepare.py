"""Локальная подготовка данных. Входные архивы открываются только для чтения."""
import argparse
import gzip
import hashlib
import json
import shutil
import sys
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

import client_art
import client_catalog
import client_meta
import client_resistances
import client_resources
import client_text
import native_tree

ROOT = Path(__file__).resolve().parents[1]
PORTRAIT = "art/2dart/baseclassillustrations/warbringerascendancy.dds"
INDEX = "c64db2d2c98d8fa6e4353eace74dce3afe68dbdeeb15bd34f46f28cbe70c8ec0"
PREVIOUS = "b52be9c4f17e4114064255ef1b8c58292e9db0e395d95af235a8d3fef0d44642"


def read_json(path):
    return json.loads(path.read_bytes())


def table_hashes():
    hashes = dict(client_resources.SHA256)
    for file in ("client", "art", "text"):
        for name, value in read_json(ROOT / "tool" / f"{file}.sha256.json").items():
            if hashes.setdefault(name, value) != value:
                raise ValueError(f"Разные контрольные суммы {name}")
    del hashes["ggg.json"]
    return hashes


def table_path(name):
    if name == "character.ot":
        return "metadata/characters/character.ot"
    if name.endswith(".csd"):
        return "data/statdescriptions/" + name
    return "data/balance/" + name.replace("ru-", "russian/")


def unpack(bundles, folder, requested):
    command = ["node", ROOT / "tool/bundles.mjs", bundles, folder]
    return json.loads(subprocess.check_output(command, input=json.dumps(requested).encode()))


def scan(bundles, folder):
    expected = table_hashes()
    expected["war.dds"] = "ca8e56d7c139de021a9962819318cbe7e2f77a3d8d01ed4811ac3c05bee4c3d7"
    paths = {name: table_path(name) for name in expected}
    paths["war.dds"] = PORTRAIT
    result = unpack(bundles, folder, paths)
    actual = result["files"]
    changed = {n: {"expected": v, "actual": actual.get(n)}
               for n, v in expected.items() if actual.get(n) != v}
    if result["index"] != INDEX:
        changed["_.index.bin"] = {"expected": INDEX, "actual": result["index"]}
    return {"index": result["index"], "checked": len(expected), "changed": changed}


def encode(data, *, ascii_only=False, indent=None):
    text = json.dumps(data, sort_keys=True, ensure_ascii=ascii_only, indent=indent,
                      separators=None if indent else (",", ":"))
    return text.encode("utf-8")


def tree_bytes(source, version):
    digest = native_tree.SHA256 if version == "1.0.0" else PREVIOUS
    if hashlib.sha256(source).hexdigest() != digest:
        raise ValueError(f"Не совпала контрольная сумма дерева GGG {version}")
    raw = encode(native_tree.build(json.loads(source), version))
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
    if images["index"] != INDEX:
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
        (engine / key / "client.json").write_bytes(raw + b"\n")


def prepare(args, folder):
    target = folder / "data"
    engine = target / "engine"
    ui = target / "ui"
    native = engine / "native"
    native.mkdir(parents=True)
    ui.mkdir()
    shutil.copyfile(args.tree, ui / "ggg-tree.zip")
    with ZipFile(ui / "ggg-tree.zip") as export:
        ggg = export.read("poe2-skilltree-export-1.0.0/data.json")
    (native / "tree.json.gz").write_bytes(tree_bytes(ggg, "1.0.0"))
    previous = native / "previous.json.gz"
    if args.previous:
        previous.write_bytes(tree_bytes(args.previous.read_bytes(), "0.5.5"))
    else:
        shutil.copyfile(ROOT / "data/engine/native/previous.json.gz", previous)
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
    parser.add_argument("--previous", type=Path, help="Официальный data.json GGG 0.5.5")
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
            prepare(args, folder)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError, subprocess.CalledProcessError) as error:
        print(f"Не удалось подготовить данные. {error}", file=sys.stderr)
        raise SystemExit(1) from error
