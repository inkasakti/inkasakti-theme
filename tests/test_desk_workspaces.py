import importlib
import json
import unittest

from tests import frappe_stub
from tests.helpers import APP, load_app_module
from tests.test_pos_payment_settings import Doc, setup as pos_setup

MODULE = APP / "inkasakti_theme"


def cards():
	return {json.loads(p.read_text(encoding="utf-8"))["name"]: json.loads(p.read_text(encoding="utf-8")) for p in (MODULE / "number_card").glob("*/*.json")}


class DataTest(unittest.TestCase):
	def test_inkasakti_theme_workspace(self):
		ws = json.loads((MODULE / "workspace/inkasakti_theme/inkasakti_theme.json").read_text(encoding="utf-8"))
		for key in ("name", "label", "title", "module"):
			self.assertEqual(ws[key], "Inkasakti Theme")
		self.assertEqual((ws["public"], ws["standard"], ws["icon"]), (1, 1, "setting-gear"))
		custom, pos, hr = "Produk Custom Setting", "Inkasakti POS Settings", "Inkasakti HR Settings"
		self.assertEqual([(s["label"], s.get("link_to") or s.get("url")) for s in ws["shortcuts"]], [
			(custom, "Inkasakti Custom Settings"), (pos, pos), (hr, hr), ("Open POS", "/posapp"),
			("Pengaturan Pesanan", "Inkasakti Pesanan Settings"), ("Buka Pesanan", "/pesanan"),
		])
		blocks = json.loads(ws["content"])
		self.assertEqual([b["data"]["shortcut_name"] for b in blocks if b["type"] == "shortcut"], [
			custom, pos, hr, "Open POS", "Pengaturan Pesanan", "Buka Pesanan"])
		cards = [r for r in ws["links"] if r["type"] == "Card Break"]
		self.assertEqual([(r["label"], r["link_count"]) for r in cards], [(custom, 8), ("Pengaturan Inkasakti Theme", 3), ("Pesanan & Borongan", 7)])
		self.assertEqual([b["data"]["card_name"] for b in blocks if b["type"] == "card"], [r["label"] for r in cards])
		self.assertEqual([r["type"] for r in ws["links"]], ["Card Break"] + ["Link"] * 8 + ["Card Break"] + ["Link"] * 3 + ["Card Break"] + ["Link"] * 7)
		self.assertEqual([r["link_to"] for r in ws["links"] if r.get("link_type") == "DocType"], [
			"Inkasakti Custom Settings", "Item", "Price List", "Item Price", "Item Attribute", "Item Group", "Quotation", "Sales Order", pos, hr, "Kasbon",
			*("Inkasakti " + name for name in ("Pesanan Settings", "Tukang", "Pesanan Produksi", "Laporan Produksi", "Penerimaan Hasil", "Rekap Upah", "Slip Upah")),
		])

	def test_custom_shortcut_label_preserves_existing_link(self):
		dt, label = "Inkasakti Custom Settings", "Produk Custom Setting"
		ws = Doc(shortcuts=[], content="[]")
		_, _, _, install, _ = pos_setup(workspace=ws)
		install.add_workspace_link(dt, "ik-custom-settings", label=label)
		self.assertEqual(ws.shortcuts[0].label, label)
		self.assertEqual(json.loads(ws.content)[0]["data"]["shortcut_name"], label)
		ws.shortcuts[0].label = dt
		install.add_workspace_link(dt, "ik-custom-settings", label=label)
		self.assertEqual([s.label for s in ws.shortcuts], [dt])
		self.assertEqual(ws.saves, 1)

	def test_number_cards_are_standard_counts(self):
		for name, c in cards().items():
			self.assertEqual((c["doctype"], c["is_standard"], c["module"], c["type"], c["function"]), ("Number Card", 1, "Inkasakti Theme", "Document Type", "Count"), name)
			for f in json.loads(c["filters_json"]):
				self.assertEqual(f[0], c["document_type"], name)

	def test_module_workspaces_use_known_cards(self):
		known = set(cards())
		for ws, add in json.loads((APP / "desk" / "workspaces.json").read_text(encoding="utf-8")).items():
			self.assertLessEqual(set(add["number_cards"]), known, ws)
			for s in add["shortcuts"]:
				self.assertIn(s["type"], ("DocType", "Report", "URL"), ws)
				self.assertTrue(s.get("link_to") or s.get("url"), ws)

	def test_inkasakti_workspace_blocks_match_rows(self):
		ws = json.loads((MODULE / "workspace" / "inkasakti" / "inkasakti.json").read_text(encoding="utf-8"))
		self.assertEqual((ws["name"], ws["module"], ws["public"], ws["standard"]), ("Inkasakti", "Inkasakti Theme", 1, 1))
		self.assertLessEqual({r["number_card_name"] for r in ws["number_cards"]}, set(cards()))
		labels = {"number_card": {r["label"] for r in ws["number_cards"]}, "shortcut": {r["label"] for r in ws["shortcuts"]},
			"card": {r["label"] for r in ws["links"] if r["type"] == "Card Break"}}
		key = {"number_card": "number_card_name", "shortcut": "shortcut_name", "card": "card_name"}
		for block in json.loads(ws["content"]):
			if block["type"] in key:
				self.assertIn(block["data"][key[block["type"]]], labels[block["type"]], block)
		# a Card Break counts the links under it
		links = ws["links"]
		for i, r in enumerate(links):
			if r["type"] == "Card Break":
				self.assertEqual(r["link_count"], len(links[i + 1:i + 1 + r["link_count"]]), r["label"])
				self.assertTrue(all(x["type"] == "Link" for x in links[i + 1:i + 1 + r["link_count"]]), r["label"])
		pos = [s for s in ws["shortcuts"] if s["type"] == "URL"]
		self.assertEqual([s["url"] for s in pos], ["/posapp"])
		self.assertIn("Kasbon", {r.get("link_to") for r in links})


class PlanTest(unittest.TestCase):
	def setUp(self):
		frappe_stub.install()
		load_app_module("brand")
		self.desk = importlib.import_module("inkasakti_theme.desk")

	def test_replaces_own_blocks_keeps_others_and_adds_missing_rows(self):
		content = [{"id": "ik-n0", "type": "number_card", "data": {"number_card_name": "Old"}}, {"id": "x", "type": "chart", "data": {}}]
		shortcuts = [{"label": "Apply leave", "type": "DocType", "link_to": "Leave Application"}]
		blocks, new_cards, new_shortcuts = self.desk.plan(content, [("IK - A", "A"), ("IK - B", "B")], shortcuts, {"IK - A"}, set())
		self.assertEqual([b["id"] for b in blocks], ["ik-n0", "ik-n1", "ik-s0", "ik-spacer", "x"])
		self.assertEqual(blocks[0]["data"]["number_card_name"], "A")  # blocks find rows by label
		self.assertEqual(new_cards, [("IK - B", "B")])
		self.assertEqual(new_shortcuts, shortcuts)
		again, cards2, shortcuts2 = self.desk.plan(blocks, [("IK - A", "A"), ("IK - B", "B")], shortcuts, {"IK - A", "IK - B"}, {"Apply leave"})
		self.assertEqual(again, blocks)  # running twice changes nothing
		self.assertEqual((cards2, shortcuts2), ([], []))

	def test_hook(self):
		from tests.helpers import load_hooks
		self.assertIn("inkasakti_theme.desk.apply", load_hooks().after_migrate)


if __name__ == "__main__":
	unittest.main()
