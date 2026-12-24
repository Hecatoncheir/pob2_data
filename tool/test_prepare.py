"""Проверки без установки игры, распаковщика и сторонних библиотек Python."""
import gzip
import json
import unittest
from zipfile import ZipFile

import prepare


class PreparationTests(unittest.TestCase):
    def test_runic_ward(self):
        path = prepare.ROOT / "data/engine/clientmeta/client.json"
        items = json.loads(path.read_bytes())["items"]
        ward = {item["id"]: item["runicWard"] for item in items if "runicWard" in item}
        self.assertEqual(len(ward), 726)
        self.assertEqual(ward["Metadata/Items/Armours/Boots/FourBootsDex4VerisiumUnique1"], 33)

    def test_tables(self):
        tables = prepare.PINS["files"]
        self.assertEqual(len(tables), 52)
        for table in ("affinities", "affinitytypes", "affinitytiers", "affinitystats", "tags"):
            self.assertIn(table + ".datc64", tables)
        name = "ru-passiveskills.datc64"
        self.assertIn(name, tables)
        self.assertEqual(prepare.table_path(name), "data/balance/russian/passiveskills.datc64")

    def test_version(self):
        release = json.loads((prepare.ROOT / "release.json").read_bytes())
        pins = prepare.PINS
        self.assertEqual(release["version"], {
            "tree": pins["tree"]["version"], "client": pins["client"], "league": pins["league"]
        })
        self.assertEqual(release["previousTree"], pins["previous"]["version"])
        self.assertEqual(release["sha256"]["ui/ggg-tree.zip"], pins["tree"]["archiveSHA256"])
        self.assertEqual(release["sha256"]["ui/client-data.json"], pins["catalogSHA256"])

    def test_actions(self):
        data = json.loads((prepare.ROOT / "data/engine/clientmeta/actions.json").read_bytes())
        self.assertEqual(data["build"], prepare.PINS["client"])
        chains = data["actions"]
        self.assertEqual(len(chains), 1494)
        key = "Metadata/Items/Gems/SkillGem"
        trap, = chains[key + "ConcussiveTrap"]
        self.assertEqual(trap["root"]["cooldown"]["20"], [3, 6000])
        hit, = trap["linked"]
        self.assertIn("Hit", hit["tags"])
        self.assertEqual([x["damage"]["20"] for x in hit["parts"]], [25400, 121700, 29000])
        freezing, = chains[key + "FreezingTrap"]
        self.assertEqual(len(freezing["linked"]), 2)
        self.assertEqual(freezing["linked"][0]["quality"]["freezing_trap_number_of_secondary_explosions"], 100)

    def test_patch_101(self):
        actions = json.loads((prepare.ROOT / "data/engine/clientmeta/actions.json").read_bytes())["actions"]
        gems = "Metadata/Items/Gems/"
        residue = actions["Metadata/Items/Gem/SupportGemToxicResidue"][0]["root"]["parts"][0]
        self.assertEqual(residue["stats"]["support_toxic_residue_poison_effect_+%_final"], 15)
        scatter = actions[gems + "SupportGemScatteredFragments"][0]["root"]["parts"][0]
        self.assertEqual(scatter["stats"]["skill_fragment_max_firing_distance_override"], 90)
        multi = actions[gems + "SupportGemMultitrap"][0]["root"]["parts"][0]
        self.assertEqual(multi["stats"]["base_added_cooldown_count"], -1)
        graph = prepare.ROOT / "data/engine/native"
        current = json.loads(gzip.decompress((graph / "tree.json.gz").read_bytes()))["nodes"]
        previous = json.loads(gzip.decompress((graph / "previous.json.gz").read_bytes()))["nodes"]
        self.assertEqual(len(current), 4804)
        self.assertEqual(previous.keys() - current.keys(), {"18849"})
        self.assertEqual(len(current.keys() - previous.keys()), 17)
        self.assertEqual(len(current["39640"]["lines"]), 2)
        self.assertEqual(current["57253"]["parent"], 16433)

    def test_hazard_rules(self):
        data = json.loads((prepare.ROOT / "data/engine/clientmeta/actions.json").read_bytes())
        rules = data["hazards"]
        self.assertEqual(rules["sight"], [20, 20, 30])
        self.assertEqual(rules["additionalUses"], [1, 2])
        self.assertEqual(rules["impalePct"], 30)
        gem, = data["actions"]["Metadata/Items/Gem/SkillGemHeartOfIce"]
        part, = gem["root"]["parts"]
        self.assertNotIn("damage", part)
        self.assertEqual(part["values"]["13"]["enemies_in_presence_freeze_threshold_+%_final"], -16)

    def test_combat_events(self):
        data = json.loads((prepare.ROOT / "data/engine/clientmeta/actions.json").read_bytes())
        rules = data["hazards"]
        self.assertEqual(rules["primedFreeze"], [40, 50, 60, 70])
        self.assertEqual(rules["armourBreakSeconds"], 15)
        self.assertEqual((rules["normalBreakMultiplier"], rules["magicBreakMultiplier"]), (3, 2))
        self.assertEqual(rules["brokenArmourPct"], 25)
        self.assertEqual(rules["sunderedArmourPct"], 25)
        self.assertEqual(rules["dazeSeconds"], 8)
        parts = {p["id"]: p for chains in data["actions"].values()
                 for chain in chains for p in chain["root"].get("parts", [])}
        self.assertEqual(parts["ArcticArmourPlayer"]["values"]["1"]["base_active_skill_buff_stack_gain_frequency_ms"], 1250)
        self.assertEqual(parts["TornadoPlayer"]["values"]["10"]["active_skill_base_elemental_damage_to_deal_per_minute"], 3683)
        self.assertEqual(parts["EssenceDrainDotPlayer"]["values"]["10"]["base_decay_to_inflict_per_minute"], 2539)

    def test_encounter_references(self):
        data = json.loads((prepare.ROOT / "data/engine/clientmeta/encounters.json").read_bytes())
        curves = data["referenceCurves"]
        self.assertEqual([curves[key][81] for key in ("20", "48", "52")],
                         [32956, 71303, 236905])
        self.assertEqual(set(data["bossThresholdPct"].values()), {0})
        self.assertEqual(len(data["bossThresholdPct"]), 90)
        self.assertEqual(data["electrocution"]["ElectrocuteDamageScale"], 1.7)

    def test_character_rates(self):
        template = ("character_inherent_mana_regeneration_rate_per_minute_% = 240\n"
                    "energy_shield_recharge_rate_per_minute_% = 750\n"
                    "accuracy_rating_per_level = 6\n")
        keywords = ("+6 to [Accuracy|Accuracy Rating] per 1 Dexterity. "
                    "Lost [EnergyShield|Energy Shield] will start Recharging at a rate of "
                    "12.5% per second after a base delay of 4 seconds.")
        rates = prepare.client_meta.character_rates
        actual = rates(template, keywords)
        meta = prepare.ROOT / "data/engine/clientmeta/client.json"
        self.assertEqual(actual, json.loads(meta.read_bytes())["characterRates"])
        self.assertEqual(actual, dict(accuracyPerDexterity=6, accuracyPerLevel=6, manaPerMinutePct=240,
                                      shieldPerMinutePct=750, shieldDelaySeconds=4))
        with self.assertRaises(ValueError):
            rates(template, keywords.replace("12.5%", "15%"))
        with self.assertRaises(ValueError):
            rates(template, keywords.replace("Dexterity", "Strength"))
        with self.assertRaises(ValueError):
            rates(template.replace("accuracy_rating_per_level", "other"), keywords)

    def test_offence(self):
        meta = prepare.ROOT / "data/engine/clientmeta/client.json"
        data = json.loads(meta.read_bytes())
        self.assertEqual(data["ailments"], dict(bleedPct=30, bleedSeconds=8, movingBonus=100,
                         poisonPct=20, poisonSeconds=4, ignitePct=20, igniteSeconds=5,
                         freezeSeconds=4, flammabilitySeconds=8, flammabilityStep=5, shockPct=20, shockSeconds=8, shockStep=4,
                         witherPct=5, witherLimit=10))
        self.assertEqual(sum("quality" in x for x in data["offence"].values()), 22)
        arc = data["offence"]["Metadata/Items/Gems/SkillGemArc"]
        self.assertEqual(arc, dict(quality=dict(chains=100), shockMagnitude=50))
        self.assertEqual(sum(bool(x.get("effects")) for x in data["supports"].values()), 73)
        with self.assertRaises(ValueError):
            prepare.client_meta.ailment_rules("")

    def test_rotation(self):
        data = json.loads((prepare.ROOT / "data/engine/clientmeta/client.json").read_bytes())
        self.assertEqual(len(data["minions"]), 6)
        self.assertEqual(len(data["triggers"]), 7)
        zombie = data["minions"]["Metadata/Items/Gems/SkillGemRaiseZombie"]
        self.assertEqual((zombie["attackMS"], zombie["damagePct"], zombie["castMS"]), (1250, 75, 600))
        self.assertEqual(data["summonRules"]["levels"]["10"], 20)
        self.assertEqual(data["summonRules"]["damage"][19], 50.39)
        self.assertEqual(data["combatRatings"]["monsterPhysicalCap"], 75)
        self.assertEqual(data["combatRatings"]["monsterCritBonus"], 30)
        wall = data["ongoing"]["Metadata/Items/Gems/SkillGemFlameWall"]
        self.assertEqual((wall["durations"]["10"], wall["values"]["10"]), (5400, 819))
        crit = data["triggers"]["Metadata/Items/Gems/SkillGemCastOnCritical"]
        self.assertEqual((crit["msPerEnergy"], crit["critical"], crit["damage"], crit["gain"]["10"]),
                         (10, 1, -20, 27))

    def test_recovery(self):
        data = json.loads((prepare.ROOT / "data/engine/clientmeta/client.json").read_bytes())
        rules = data["recoveryRules"]
        self.assertEqual((rules["chargeLimit"], rules["chargeSeconds"], rules["leechCap"]), (3, 15, 40000))
        self.assertEqual(rules["estimatedResistance"][89], 9645)
        self.assertEqual(len(data["attacks"]), 13)
        self.assertEqual(len(data["chargeSkills"]), 7)
        cry = data["chargeSkills"]["Metadata/Items/Gems/SkillGemSeismicCry"]
        self.assertEqual((cry["castMS"], cry["damage"]["10"]), (800, [51, 77]))
        arrow = data["minions"]["Metadata/Items/Gems/SkillGemSkeletalSniper"]["special"]
        self.assertEqual((arrow["hit"], arrow["cloud"], arrow["explosion"]), (8000, 22000, 63000))
        self.assertEqual((arrow["mana"]["10"], arrow["cooldownMS"]), (29, 4000))
        thief = data["supports"]["Metadata/Items/Gems/SupportGemLifeThiefThree"]
        self.assertEqual(thief["effects"], {"lifeLeechPerMyriad": 1600, "retainLifeLeech": 1})

    def test_shields(self):
        meta = prepare.ROOT / "data/engine/clientmeta/client.json"
        data = json.loads(meta.read_bytes())
        self.assertEqual(data["hitDefence"], dict(blockLimit=50, chaosShieldCost=2))
        shields = {item["id"]: item["block"] for item in data["items"] if "block" in item}
        self.assertEqual(len(shields), 203)
        self.assertTrue(all("/Shields/" in key for key in shields))
        self.assertEqual(shields["Metadata/Items/Armours/Shields/FourShieldStr1"], 26)
        with self.assertRaises(ValueError):
            prepare.client_meta.hit_defence("object_inherent_base_maximum_block_%_from_ot = 50", "")

    def test_combat_ratings(self):
        meta = prepare.ROOT / "data/engine/clientmeta/client.json"
        rule = json.loads(meta.read_bytes())["combatRatings"]
        rows = rule.pop("monsters")
        self.assertEqual(rule, dict(evadeCap=95, physicalCap=90, monsterPhysicalCap=75, monsterCritBonus=30, deflectedPct=40,
                                    blindPct=20, nearMetres=2, farMetres=9, penaltyPct=90))
        self.assertEqual(len(rows), 100)
        self.assertEqual(rows[23], [193, 176])
        self.assertEqual(rows[89], [1093, 2821])

        class Monsters:
            count = len(rows)

            def text(self, row):
                return str(row + 1)

            def get(self, row, offset):
                return rows[row][{12: 0, 16: 1}[offset]]

        constants = dict(MonsterEvasionBase=18, MonsterEvasionIncremental=6,
                         MonsterEvasionImprovement=0.75, MonsterAccuracyBase=28,
                         MonsterAccuracyIncremental=280, MonsterAccuracyImprovement=2.6)
        derive = prepare.client_meta.monster_ratings
        self.assertEqual(derive(Monsters(), constants), rows)
        rows[89][0] += 1
        with self.assertRaisesRegex(ValueError, "уровня 90"):
            derive(Monsters(), constants)

    def test_current_tree(self):
        data = prepare.ROOT / "data"
        with ZipFile(data / "ui/ggg-tree.zip") as archive:
            source = archive.read(f"poe2-skilltree-export-{prepare.TREE['version']}/data.json")
        flags = {"34567": "ChayulaAlternateSkin", "60251": "ChayulaAlternateSkin",
                 "30100": "AscendancyHuntress3HiddenNotableUnlocked",
                 "38813": "AscendancyHuntress3HiddenNotableUnlocked"}
        graph = prepare.native_tree.build(json.loads(source), flags=flags)
        actual = prepare.encode(graph)
        with self.assertRaisesRegex(ValueError, "условия открытия"):
            prepare.tree_bytes(source, prepare.TREE)
        expected = (data / "engine/native/tree.json.gz").read_bytes()
        # Версии zlib могут давать разные байты при одном и том же графе.
        self.assertEqual(actual, gzip.decompress(expected))
        with self.assertRaises(ValueError):
            prepare.tree_bytes(source + b" ", prepare.TREE)

    def test_hidden_passives(self):
        class Skills:
            def index(self):
                return {"test": 0}

            def get(self, row, offset, fmt):
                return {48: 17, 359: 1, 439: 0}[offset]

        class Quests:
            count = 1

            def text(self, row):
                return "Unlock"

        flags = prepare.native_tree.quest_flags
        self.assertEqual(flags({"17": {"id": "test"}}, Skills(), Quests()), {"17": "Unlock"})
        with self.assertRaisesRegex(ValueError, "расходятся"):
            flags({"18": {"id": "test"}}, Skills(), Quests())

    def test_art(self):
        with ZipFile(prepare.ROOT / "data/ui/client-art.zip") as archive:
            names = json.loads(archive.read("index.json"))
            self.assertEqual(len(names), prepare.PINS["art"]["keys"])
            self.assertEqual(len(set(names.values())), prepare.PINS["art"]["images"])
            self.assertEqual(set(names.values()) | {"index.json"}, set(archive.namelist()))
            self.assertIsNone(archive.testzip())


if __name__ == "__main__":
    unittest.main()


class ActionProfileTests(unittest.TestCase):
    def test_scales_and_roles(self):
        actions = json.loads((prepare.ROOT / "data/engine/clientmeta/actions.json").read_bytes())["actions"]
        rows = [c["root"] for gem in actions.values() for c in gem]
        self.assertTrue(all(r["kind"] and r["id"] for r in rows))
        leap, = actions["Metadata/Items/Gems/SkillGemLeapSlam"]
        self.assertEqual(leap["categories"], [6])
        self.assertEqual(leap["root"]["kind"], "attack")
        self.assertGreater(leap["root"]["parts"][0]["damage"]["10"], 0)
        nova, = actions["Metadata/Items/Gems/SkillGemIceNova"]
        self.assertEqual(nova["root"]["kind"], "spell")
        self.assertEqual(nova["root"]["parts"][0]["base"]["1"]["spell_minimum_base_cold_damage"], 6)
