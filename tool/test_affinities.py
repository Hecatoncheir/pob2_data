"""Проверки порядка бонусов и меток на закреплённых данных GGG."""
import json
import unittest
from collections import Counter

from pins import BUILD, ROOT
from client_affinities import template


class Affinities(unittest.TestCase):
    def test_levels(self):
        data = json.loads((ROOT / "data/engine/clientmeta/affinities.json").read_bytes())
        self.assertEqual(data["build"], BUILD)
        rows = data["variants"]
        self.assertEqual(Counter(a['tier'] for a in rows), {1: 19, 2: 59, 3: 19})
        self.assertEqual(len({(a['selector'], a['index']) for a in rows}), 97)
        self.assertEqual(len({a['tag'] for a in rows}), 19)
        for a in rows:
            self.assertEqual(len(a['bonuses']), 1 + 2*a['tier'])
            self.assertEqual(a['counter'], f"number_of_equipped_items_with_{a['tag']}_mods")
        self.assertEqual([x['value'] for x in rows[0]['bonuses']], [10, 12, 1])
        self.assertEqual(rows[83]['bonuses'][-1], dict(stat="minions_are_gigantic", value=1))
        lines = data['properties']
        self.assertEqual(lines[template('+32% to Fire Resistance')], ['fire', 'resistance'])
        self.assertEqual(lines[template('+20 к максимуму здоровья')], ['life'])
        self.assertEqual(lines[template('9% increased Cast Speed')], ['caster', 'speed'])
