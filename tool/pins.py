"""Единая редакция входных данных всех генераторов."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = json.loads((ROOT / "sources.json").read_bytes())
BUILD = PINS["client"]
TREE = PINS["tree"]
PREVIOUS = PINS["previous"]


def checked(name, data):
    expected = TREE["dataSHA256"] if name == "ggg.json" else PINS["files"][name]
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Другая версия файла {name}")
    return data


def read(folder, name):
    return checked(name, (folder / name).read_bytes())
