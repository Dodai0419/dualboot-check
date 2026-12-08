import copy, json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import dualboot_check as dc  # noqa: E402


def load(name):
    with open(os.path.join(HERE, "examples", name), encoding="utf-8") as fh:
        return json.load(fh)


def levels(r):
    return {c["check"]: c["level"] for c in r["checks"]}


def cli(*args):
    return subprocess.run([sys.executable, os.path.join(HERE, "dualboot_check.py"), *args], capture_output=True, text=True)


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.desk = load("1-gaming-desktop.json")

    def test_gaming_desktop_is_ready_with_steps(self):
        r = dc.evaluate(self.desk)
        self.assertEqual(r["verdict"], "ready, with steps first")
        lv = levels(r)
        self.assertEqual(lv["BitLocker is on"], "warn")
        self.assertEqual(lv["Secure Boot is on"], "warn")
        self.assertEqual(lv["NVIDIA graphics"], "warn")
        fits = {p["name"] for p in r["systems"] if p["fits"]}
        self.assertIn("Ubuntu", fits)
        self.assertNotIn("Pop!_OS", fits)  # unsigned boot loader: needs Secure Boot off
        omarchy = next(p for p in r["systems"] if p["name"] == "Omarchy")
        self.assertEqual(omarchy["needs"], ["turn Secure Boot off", "refuses BitLocker"])
        self.assertEqual(r["boot_menu_key"], "F11")
        self.assertEqual(r["linux_room_gb"], int(640.2 - 8 - 1 - 6))

    def test_secure_boot_off_lets_pop_fit(self):
        self.desk["secure_boot"] = 0
        fits = {p["name"] for p in dc.evaluate(self.desk)["systems"] if p["fits"]}
        self.assertIn("Pop!_OS", fits)

    def test_hybrid_rst_laptop_needs_ahci_for_everything(self):
        r = dc.evaluate(load("2-hybrid-laptop.json"))
        lv = levels(r)
        self.assertEqual(lv["RAID or Intel RST mode"], "warn")
        self.assertEqual(lv["NVIDIA graphics (hybrid laptop)"], "warn")
        self.assertEqual(lv["On battery (41%)"], "warn")
        self.assertFalse(any(p["fits"] for p in r["systems"]))
        self.assertEqual(r["linux_room_gb"], int(188.4 - 1 - 6))  # admin: Windows' shrink limit wins

    def test_rst_found_by_controller_name_alone(self):
        f = copy.deepcopy(self.desk)
        f["controllers"] = ["Intel(R) Rapid Storage Technology"]
        self.assertIn("RAID or Intel RST mode", levels(dc.evaluate(f)))
        f["controllers"] = ["Standard NVM Express Controller", "Microsoft Storage Spaces Controller"]
        self.assertNotIn("RAID or Intel RST mode", levels(dc.evaluate(f)))

    def test_old_laptop_blocked_by_legacy_bios_and_mbr(self):
        r = dc.evaluate(load("3-old-laptop.json"))
        self.assertEqual(r["verdict"], "blocked")
        lv = levels(r)
        self.assertEqual(lv["Legacy BIOS firmware"], "block")
        self.assertEqual(lv["Windows disk is MBR"], "block")
        small = {p["name"] for p in r["systems"] if p["fits"]}
        self.assertEqual(small, set())  # blocked: nothing fits until the STOP items are fixed
        self.assertIn("wants 4 GB of memory", next(p for p in r["systems"] if p["name"] == "Ubuntu")["needs"])

    def test_arm_and_no_room_block(self):
        f = copy.deepcopy(self.desk)
        f["cpu_arch"] = 12
        f["c"]["free_gb"] = 30.0
        lv = levels(dc.evaluate(f))
        self.assertEqual(lv["ARM processor"], "block")
        self.assertEqual(lv["Room for Linux: about 15 GB"], "block")

    def test_bitlocker_converting_blocks(self):
        f = copy.deepcopy(self.desk)
        f["bitlocker"] = 3
        self.assertEqual(levels(dc.evaluate(f))["BitLocker is encrypting C:"], "block")

    def test_missing_facts_are_unknown_not_crashes(self):
        r = dc.evaluate({})
        self.assertIn("unknown", {c["level"] for c in r["checks"]})
        self.assertEqual(r["verdict"], "unclear")  # unknowns are shown, never guessed as fine

    def test_gpu_vendor(self):
        self.assertEqual(dc.gpu_vendor("PCI\\VEN_10DE&DEV_2786"), "NVIDIA")
        self.assertEqual(dc.gpu_vendor("PCI\\VEN_1002&DEV_73BF"), "AMD")
        self.assertEqual(dc.gpu_vendor("ROOT\\BasicDisplay\\0000"), "unknown")
        self.assertEqual(dc.gpu_vendor("PCI\\VEN_ZZZZ"), "unknown")
        self.assertEqual(dc.gpu_vendor(None), "unknown")


class CliTest(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(cli("--facts", os.path.join(HERE, "examples", "1-gaming-desktop.json")).returncode, 0)
        self.assertEqual(cli("--facts", os.path.join(HERE, "examples", "3-old-laptop.json")).returncode, 1)
        self.assertEqual(cli("--facts", os.path.join(HERE, "nope.json")).returncode, 2)
        bad = os.path.join(tempfile.mkdtemp(), "bad.json")
        with open(bad, "w") as fh:
            fh.write("[1, 2]")
        self.assertEqual(cli("--facts", bad).returncode, 2)
        with open(bad, "w") as fh:
            fh.write("{not json")
        self.assertEqual(cli("--facts", bad).returncode, 2)

    def test_json_output(self):
        r = cli("--facts", os.path.join(HERE, "examples", "2-hybrid-laptop.json"), "--json")
        self.assertEqual(json.loads(r.stdout)["boot_menu_key"], "F12")

    @unittest.skipUnless(os.name == "nt", "reads a live Windows PC")
    def test_live_probe_is_read_only_and_complete(self):
        facts = dc.collect()
        for key in ("firmware", "cpu_arch", "ram_gb", "disk", "c", "gpus", "admin"):
            self.assertIn(key, facts)
        self.assertIn(dc.evaluate(facts)["verdict"], ("ready", "ready, with steps first", "blocked", "unclear"))
        for verb in ("Set-", "Disable-", "Suspend-", "Remove-", "New-Partition", "Resize-", "manage-bde", "bcdedit", "shutdown"):
            self.assertNotIn(verb, dc.PROBE)


if __name__ == "__main__":
    unittest.main()
