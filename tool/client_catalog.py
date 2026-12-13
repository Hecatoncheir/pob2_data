"""Подготовить локальный пакет из зафиксированного снимка GGG и таблиц Steam."""
import hashlib
import json
import struct
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
# Размеры строк и расположение полей проверялись только для сборки 27353744.
WIDTH = {
    "passiveskills": 500, "ru-passiveskills": 500, "stats": 106,
    "baseitemtypes": 365, "ru-baseitemtypes": 365,
    "skillgems": 250, "gemeffects": 146, "grantedeffects": 298,
    "grantedeffectstatsets": 125, "grantedeffectstatsetsperlevel": 180,
    "armourtypes": 40, "attributerequirements": 28,
}


class Table:
    def __init__(self, data, width):
        self.width = width
        self.count = struct.unpack_from("<I", data)[0]
        end = 4 + width * self.count
        self.rows = memoryview(data)[4:end]
        self.extra = data[end:]
        if self.extra[:8] != b"\xbb" * 8:
            raise ValueError("Граница строк таблицы не совпала")

    def get(self, row, offset, fmt="I"):
        if not (0 <= row < self.count and 0 <= offset <= self.width - struct.calcsize(fmt)):
            raise ValueError(f"Недоступное поле {row}/{offset}")
        return struct.unpack_from("<" + fmt, self.rows, row * self.width + offset)[0]

    def text(self, row, offset=0):
        pos = self.get(row, offset, "Q")
        stop = self.extra.index(b"\0" * 4, pos)
        # Конец строки должен приходиться на границу кодовой единицы UTF-16.
        stop += (stop - pos) % 2
        return self.extra[pos:stop].decode("utf-16le")

    def array(self, row, offset, *, numbers=False):
        count = self.get(row, offset, "Q")
        start = self.get(row, offset + 8, "Q")
        fmt, step = ("<i", 4) if numbers else ("<Q", 16)
        if count and start + step * count > len(self.extra):
            raise ValueError("Массив выходит за границу таблицы")
        return [struct.unpack_from(fmt, self.extra, start + step * i)[0] for i in range(count)]

    def index(self):
        rows = {self.text(i): i for i in range(self.count)}
        if len(rows) != self.count:
            raise ValueError("Повторяется идентификатор строки")
        return rows

    def referencing(self, key):
        return [i for i in range(self.count) if self.get(i, 0, "Q") == key]


def checked(name, data):
    expected = json.loads((ROOT / "client.sha256.json").read_text())
    if hashlib.sha256(data).hexdigest() != expected[name]:
        raise ValueError(f"Неизвестная версия входных данных {name}")
    return data


def sources(path):
    with ZipFile(path) as archive:
        def read(name):
            return checked(name, archive.read(name))

        tree = json.loads(read("ggg.json"))
        tables = {name: Table(read(name + ".datc64"), size) for name, size in WIDTH.items()}
    return tree, tables


def gems(t):
    base, ru = t["baseitemtypes"], t["ru-baseitemtypes"]
    tr = ru.index()
    gems = t["skillgems"]
    effects = t["grantedeffects"]
    per = t["grantedeffectstatsetsperlevel"]
    levels = {}
    for i in range(per.count):
        levels.setdefault(per.get(i, 0, "Q"), []).append(i)
    for i in range(gems.count):
        index = gems.get(i, 0, "Q")
        key = base.text(index)
        links = gems.array(i, 140)
        if not links or not base.text(index, 32):
            continue
        effect = t["gemeffects"].get(links[0], 16, "Q")
        if effect >= effects.count:
            continue
        group = effects.get(effect, 169, "Q")
        rows = levels.get(group, [])
        if not rows:
            continue
        cast_speed = 0
        if key.endswith('/SupportGemArcaneTempo'):
            stat_set = t['grantedeffectstatsets']
            stats = dict(zip((t['stats'].text(ref) for ref in stat_set.array(group, 40)),
                             stat_set.array(group, 56, numbers=True), strict=True))
            cast_speed = stats['base_cast_speed_+%']
        damage = {}
        for row in rows:
            stats = dict(zip((t["stats"].text(ref) for ref in per.array(row, 92)),
                             per.array(row, 28, numbers=True)))
            for kind in ("cold", "fire", "lightning", "chaos", "physical"):
                low, high = (stats.get(f"spell_{side}_base_{kind}_damage")
                             for side in ("minimum", "maximum"))
                if low is not None and high is not None:
                    damage[per.get(row, 16)] = [kind, low, high]
                    break
        yield dict(id=key, name=base.text(index, 32), ru=ru.text(tr[key], 32),
                   support="SupportGem" in key, levels=sorted({per.get(r, 16) for r in rows}),
                   damage=damage, castSpeed=cast_speed)


def items(t, *, include_id=False):
    base, ru = t["baseitemtypes"], t["ru-baseitemtypes"]
    tr = ru.index()
    armour = t["armourtypes"]
    defence = {armour.get(i, 0, "Q"): [armour.get(i, off) for off in (16, 20, 24)]
               for i in range(armour.count)}
    slots = {"Helmets": ["Helmet"], "BodyArmours": ["Body Armour"], "Boots": ["Boots"],
             "Gloves": ["Gloves"], "Shields": ["Weapon 2"], "Focii": ["Weapon 2"],
             "Jewels": ["Jewel"], "Rings": ["Ring 1", "Ring 2"], "Amulets": ["Amulet"], "Belts": ["Belt"],
             "Quivers": ["Weapon 2"], "OneHandWeapons": ["Weapon 1", "Weapon 2"],
             "TwoHandWeapons": ["Weapon 1"]}
    for index in range(base.count):
        key = base.text(index)
        where = next((slots[p] for p in key.split("/") if p in slots), None)
        if where and base.text(index, 32):
            yield dict(name=base.text(index, 32), ru=ru.text(tr[key], 32),
                       slots=where, defence=defence.get(index, [0, 0, 0]),
                       **({"id": key} if include_id else {}))
