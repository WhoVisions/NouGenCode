import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import source_copy as sc


def collection():
    return {
        "name": "Main", "current_scene": "Hold",
        "canvas": {"width": 1920, "height": 1080},
        "scenes": {
            "Hold": {"name": "Hold",
                     "filters": [{"name": "Grade", "type": "color"}],
                     "items": [
                         {"source": "Cam", "transform": {"pos": [0, 0]}},
                         {"source": "Nested"},
                         {"source": "Grp"}]},
            "Nested": {"name": "Nested",
                       "items": [{"source": "Logo"}]},
        },
        "sources": {
            "Cam": {"name": "Cam", "type": "camera", "settings": {},
                    "filters": [{"name": "Blur", "type": "blur",
                                 "settings": {"amount": 4}}]},
            "Logo": {"name": "Logo", "type": "image",
                     "settings": {"file": r"C:\Users\Test\Pictures\Exeldro.jpg"}},
            "Grp": {"name": "Grp", "type": "group",
                    "items": [{"source": "Cam"}]},
        },
        "scripts": {"lower.py": {"settings": {"text": "hi"}}},
    }


class CopyTests(unittest.TestCase):
    def test_scene_closure_includes_nested_group_sources(self):
        env = sc.copy_scene(collection(), "Hold")
        self.assertEqual(env["kind"], "scene")
        self.assertEqual(env["dependencies"],
                         ["Cam", "Grp", "Logo", "Nested"])
        self.assertEqual(set(env["dependency_payloads"]),
                         {"Cam", "Grp", "Logo", "Nested"})
        self.assertEqual(env["dependency_payloads"]["Nested"]["kind"], "scene")
        self.assertEqual(env["payload"]["canvas"]["width"], 1920)
        self.assertEqual(env["payload"]["filters"][0]["name"], "Grade")

    def test_scene_scripts_opt_in(self):
        self.assertNotIn("scripts", sc.copy_scene(collection(), "Hold"))
        env = sc.copy_scene(collection(), "Hold", include_scripts=True)
        self.assertIn("lower.py", env["scripts"])

    def test_missing_scene_refused(self):
        with self.assertRaises(sc.SourceCopyError):
            sc.copy_scene(collection(), "Nope")

    def test_nested_cycle_refused(self):
        c = collection()
        c["scenes"]["Nested"]["items"].append({"source": "Hold"})
        with self.assertRaises(sc.SourceCopyError):
            sc.copy_scene(c, "Hold")

    def test_source_copy_carries_filters_and_placements(self):
        env = sc.copy_source(collection(), "Cam")
        self.assertEqual(env["payload"]["filters"][0]["name"], "Blur")
        self.assertEqual(env["placements"][0]["scene"], "Hold")
        self.assertEqual(env["placements"][0]["item"]["transform"],
                         {"pos": [0, 0]})

    def test_group_source_dependencies(self):
        env = sc.copy_source(collection(), "Grp")
        self.assertEqual(env["dependencies"], ["Cam"])

    def test_filter_copy_from_source_and_scene(self):
        self.assertEqual(
            sc.copy_filter(collection(), "Cam", "Blur")["owner"], "Cam")
        env = sc.copy_filter(collection(), "Hold", "Grade")
        self.assertEqual(env["kind"], "filter")

    def test_filter_missing_refused(self):
        with self.assertRaises(sc.SourceCopyError):
            sc.copy_filter(collection(), "Cam", "Nope")

    def test_script_settings_copy(self):
        env = sc.copy_script_settings(collection(), "lower.py")
        self.assertEqual(env["payload"]["settings"]["text"], "hi")


class ClipboardFileTests(unittest.TestCase):
    def test_clipboard_round_trip_canonical(self):
        env = sc.copy_scene(collection(), "Hold")
        text = sc.to_clipboard_text(env)
        self.assertEqual(sc.from_clipboard_text(text), env)
        self.assertEqual(text, sc.to_clipboard_text(
            sc.from_clipboard_text(text)))  # deterministic bytes

    def test_clipboard_garbage_refused(self):
        with self.assertRaises(sc.SourceCopyError):
            sc.from_clipboard_text("not json")
        with self.assertRaises(sc.SourceCopyError):
            sc.from_clipboard_text('{"format": "other", "version": 1}')

    def test_clipboard_kind_mismatch_refused(self):
        text = sc.to_clipboard_text(sc.copy_source(collection(), "Cam"))
        with self.assertRaises(sc.SourceCopyError):
            sc.from_clipboard_text(text, expect_kind="scene")

    def test_save_load_json_preset(self):
        env = sc.copy_filter(collection(), "Cam", "Blur")
        with tempfile.TemporaryDirectory() as td:
            path = sc.save_json(env, Path(td) / "presets" / "blur.json")
            self.assertEqual(sc.load_json(path, expect_kind="filter"), env)


class TransformTests(unittest.TestCase):
    def test_transform_focus_gate(self):
        item = {"source": "Cam", "transform": {"pos": [1, 2], "rot": 5}}
        with self.assertRaises(sc.SourceCopyError):
            sc.copy_transform(item, focused=False)
        env = sc.copy_transform(item)
        with self.assertRaises(sc.SourceCopyError):
            sc.paste_transform({"source": "Logo"}, env, focused=False)

    def test_transform_paste_preserves_identity(self):
        env = sc.copy_transform(
            {"source": "Cam", "pos": [3, 4], "visible": True})
        out = sc.paste_transform({"source": "Logo", "keep": 1}, env)
        self.assertEqual(out["source"], "Logo")
        self.assertEqual(out["keep"], 1)
        self.assertEqual(out["pos"], [3, 4])
        self.assertTrue(out["visible"])


class PasteTests(unittest.TestCase):
    def test_paste_into_empty_collection_lands_whole(self):
        env = sc.copy_scene(collection(), "Hold")
        target = {"name": "Blank", "scenes": {}, "sources": {}}
        plan = sc.plan_paste(env, target)
        self.assertEqual(plan["renames"], {})
        landed = sc.apply_plan(target, plan)
        self.assertEqual(set(landed["scenes"]), {"Hold", "Nested"})
        self.assertEqual(set(landed["sources"]), {"Cam", "Grp", "Logo"})
        self.assertEqual(target["scenes"], {})  # input untouched

    def test_collision_rename_rewires_references(self):
        env = sc.copy_scene(collection(), "Hold")
        plan = sc.plan_paste(env, collection())  # everything collides
        self.assertEqual(plan["renames"]["Hold"], "Hold (1)")
        self.assertEqual(plan["renames"]["Cam"], "Cam (1)")
        hold = next(c for c in plan["creates"] if c["name"] == "Hold (1)")
        refs = [i["source"] for i in hold["payload"]["items"]]
        self.assertEqual(refs, ["Cam (1)", "Nested (1)", "Grp (1)"])
        grp = next(c for c in plan["creates"] if c["name"] == "Grp (1)")
        self.assertEqual(grp["payload"]["items"][0]["source"], "Cam (1)")

    def test_collision_rename_skips_taken_suffixes(self):
        target = collection()
        target["scenes"]["Hold (1)"] = {"name": "Hold (1)", "items": []}
        plan = sc.plan_paste(sc.copy_scene(collection(), "Hold"), target)
        self.assertEqual(plan["renames"]["Hold"], "Hold (2)")

    def test_collision_fail_names_collisions(self):
        with self.assertRaises(sc.SourceCopyError) as ctx:
            sc.plan_paste(sc.copy_scene(collection(), "Hold"),
                          collection(), collision="fail")
        self.assertIn("Hold", str(ctx.exception))

    def test_collision_reuse_keeps_existing(self):
        target = {"scenes": {}, "sources": {
            "Cam": {"name": "Cam", "type": "camera", "settings": {"mine": 1}}}}
        plan = sc.plan_paste(sc.copy_scene(collection(), "Hold"), target,
                             collision="reuse")
        self.assertEqual(plan["reuses"], ["Cam"])
        landed = sc.apply_plan(target, plan)
        self.assertEqual(landed["sources"]["Cam"]["settings"], {"mine": 1})
        self.assertIn("Hold", landed["scenes"])

    def test_collision_replace_overwrites(self):
        target = collection()
        target["sources"]["Cam"]["settings"] = {"stale": True}
        plan = sc.plan_paste(sc.copy_source(collection(), "Cam"), target,
                             collision="replace")
        self.assertEqual(plan["replaces"], ["Cam"])
        landed = sc.apply_plan(target, plan)
        self.assertNotIn("stale", landed["sources"]["Cam"]["settings"])

    def test_filter_paste_rename_and_attach(self):
        env = sc.copy_filter(collection(), "Cam", "Blur")
        plan = sc.plan_paste(env, collection(), target_owner="Cam")
        self.assertEqual(plan["attach_filter"]["filter"]["name"], "Blur (1)")
        landed = sc.apply_plan(collection(), plan)
        names = [f["name"] for f in landed["sources"]["Cam"]["filters"]]
        self.assertEqual(names, ["Blur", "Blur (1)"])

    def test_filter_paste_needs_owner(self):
        env = sc.copy_filter(collection(), "Cam", "Blur")
        with self.assertRaises(sc.SourceCopyError):
            sc.plan_paste(env, collection())

    def test_script_settings_paste_plan(self):
        env = sc.copy_script_settings(collection(), "lower.py")
        plan = sc.plan_paste(env, {"scenes": {}, "sources": {}})
        landed = sc.apply_plan({"scenes": {}, "sources": {}}, plan)
        self.assertEqual(landed["scripts"]["lower.py"]["settings"]["text"],
                         "hi")

    def test_missing_dependency_warns_not_invents(self):
        c = collection()
        del c["sources"]["Logo"]
        env = sc.copy_scene(c, "Hold")
        plan = sc.plan_paste(env, {"scenes": {}, "sources": {}})
        self.assertTrue(any("Logo" in w for w in plan["warnings"]))


class PathRepairTests(unittest.TestCase):
    def test_candidates_match_donor_order(self):
        cands = sc.path_repair_candidates(
            r"C:\Users\Test\Pictures\Exeldro.jpg",
            r"C:\Users\Exeldro\Downloads")
        self.assertEqual(cands, [
            "C:/Users/Exeldro/Downloads/Exeldro.jpg",
            "C:/Users/Exeldro/Downloads/Pictures/Exeldro.jpg",
            "C:/Users/Exeldro/Downloads/Test/Pictures/Exeldro.jpg",
            "C:/Users/Exeldro/Downloads/Users/Test/Pictures/Exeldro.jpg",
        ])

    def test_repair_picks_first_existing(self):
        payload = {"settings": {"file": r"C:\Users\Test\Pictures\Exeldro.jpg"}}
        exists = {"C:/Users/Exeldro/Downloads/Pictures/Exeldro.jpg"}
        fixed, repairs, unresolved = sc.repair_paths(
            payload, r"C:\Users\Exeldro\Downloads", exists)
        self.assertEqual(fixed["settings"]["file"],
                         "C:/Users/Exeldro/Downloads/Pictures/Exeldro.jpg")
        self.assertEqual(unresolved, [])
        self.assertEqual(len(repairs), 1)

    def test_repair_keeps_existing_and_reports_unresolved(self):
        payload = {"a": {"file": "/here/logo.png"},
                   "b": {"file": "/gone/deep/logo.png"},
                   "note": "/gone/deep/logo.png"}
        fixed, repairs, unresolved = sc.repair_paths(
            payload, "/load", {"/here/logo.png"})
        self.assertEqual(fixed["a"]["file"], "/here/logo.png")
        self.assertEqual(fixed["b"]["file"], "/gone/deep/logo.png")
        self.assertEqual(unresolved, ["/gone/deep/logo.png"])
        self.assertEqual(fixed["note"], "/gone/deep/logo.png")  # untouched

    def test_paste_with_path_repair(self):
        env = sc.copy_scene(collection(), "Hold")
        exists = {"C:/Users/Exeldro/Downloads/Exeldro.jpg"}
        plan = sc.plan_paste(env, {"scenes": {}, "sources": {}},
                             load_dir=r"C:\Users\Exeldro\Downloads",
                             exists=exists)
        logo = next(c for c in plan["creates"] if c["name"] == "Logo")
        self.assertEqual(logo["payload"]["settings"]["file"],
                         "C:/Users/Exeldro/Downloads/Exeldro.jpg")
        self.assertTrue(any("path repaired" in w for w in plan["warnings"]))


class VendorDiagTests(unittest.TestCase):
    def test_vendor_reads_and_version(self):
        c = collection()
        self.assertEqual(sc.handle_vendor_request(c, "version")["version"], 1)
        self.assertEqual(
            sc.handle_vendor_request(c, "get_current_scene")["name"], "Hold")
        self.assertEqual(
            sc.handle_vendor_request(c, "get_source", {"name": "Cam"})["kind"],
            "source")

    def test_vendor_add_returns_plan(self):
        env = sc.copy_scene(collection(), "Hold")
        plan = sc.handle_vendor_request(
            {"scenes": {}, "sources": {}}, "add_scene", {"payload": env})
        self.assertTrue(plan["creates"])

    def test_vendor_unknown_refused(self):
        with self.assertRaises(sc.SourceCopyError):
            sc.handle_vendor_request(collection(), "delete_everything")

    def test_diagnostics_clean(self):
        self.assertEqual(sc.diagnostics(collection()), [])

    def test_diagnostics_flags(self):
        c = collection()
        c["sources"]["Hold"] = {"name": "Hold", "type": "image"}
        c["scenes"]["Nested"]["items"].append({"source": "Ghost"})
        c["sources"]["Cam"]["filters"].append({"name": "Blur"})
        problems = sc.diagnostics(c)
        self.assertTrue(any("both a scene and a source" in p for p in problems))
        self.assertTrue(any("missing 'Ghost'" in p for p in problems))
        self.assertTrue(any("duplicate filter" in p for p in problems))

    def test_unique_name(self):
        self.assertEqual(sc.unique_name("A", set()), "A")
        self.assertEqual(sc.unique_name("A", {"A", "A (1)"}), "A (2)")


if __name__ == "__main__":
    unittest.main()
