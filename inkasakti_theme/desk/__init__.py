"""Inkasakti figures and shortcuts on the standard module workspaces (Leaves, Selling, Stock, ...).

The figures are standard Number Cards of this app (inkasakti_theme/number_card), the shortcuts are Workspace Shortcut
rows, so Frappe draws, counts and permission-checks them itself. workspaces.json says which go on which workspace.

ERPNext and HRMS rewrite their own workspaces on migrate when their files change, so this runs after every migrate
and adds back what is missing. It writes the rows straight to the database: saving a standard workspace through the
document would export it into the other app's folder in developer mode.
"""

import json
from pathlib import Path

import frappe

DATA = Path(__file__).with_name("workspaces.json")
PREFIX = "ik-"  # id of every content block this module adds


def plan(content, number_cards, shortcuts, have_cards, have_shortcuts):
	"""New content blocks and the child rows still missing. Our old blocks are replaced, everything else is kept.

	number_cards: [(card name, label)]. A content block finds its row by label, as Frappe's workspace blocks do."""
	kept = [b for b in content if not str(b.get("id", "")).startswith(PREFIX)]
	blocks = [{"id": f"{PREFIX}n{i}", "type": "number_card", "data": {"number_card_name": label, "col": 3}} for i, (_, label) in enumerate(number_cards)]
	blocks += [{"id": f"{PREFIX}s{i}", "type": "shortcut", "data": {"shortcut_name": s["label"], "col": 3}} for i, s in enumerate(shortcuts)]
	if blocks:
		blocks.append({"id": f"{PREFIX}spacer", "type": "spacer", "data": {"col": 12}})
	new_cards = [(name, label) for name, label in number_cards if name not in have_cards]
	new_shortcuts = [s for s in shortcuts if s["label"] not in have_shortcuts]
	return blocks + kept, new_cards, new_shortcuts


def _add_rows(workspace, field, doctype, rows, start):
	for i, row in enumerate(rows, start):
		frappe.get_doc({"doctype": doctype, "parent": workspace, "parenttype": "Workspace", "parentfield": field, "idx": i, **row}).db_insert()


def _apply(workspace, add):
	ws = frappe.get_doc("Workspace", workspace)
	cards = [(name, frappe.db.get_value("Number Card", name, "label") or name) for name in add["number_cards"] if frappe.db.exists("Number Card", name)]
	content = json.loads(ws.content or "[]")
	have_cards = {r.number_card_name for r in ws.number_cards}
	have_shortcuts = {r.label for r in ws.shortcuts}
	blocks, new_cards, new_shortcuts = plan(content, cards, add["shortcuts"], have_cards, have_shortcuts)
	_add_rows(workspace, "number_cards", "Workspace Number Card", [{"number_card_name": n, "label": label} for n, label in new_cards], len(ws.number_cards) + 1)
	_add_rows(workspace, "shortcuts", "Workspace Shortcut", [dict(s, color="Grey") for s in new_shortcuts], len(ws.shortcuts) + 1)
	frappe.db.set_value("Workspace", workspace, "content", json.dumps(blocks), update_modified=False)


def apply():
	"""after_migrate: never stops a migrate; a workspace that fails is logged and skipped."""
	for workspace, add in json.loads(DATA.read_text(encoding="utf-8")).items():
		if not frappe.db.exists("Workspace", workspace):
			continue
		try:
			_apply(workspace, add)
		except Exception:
			frappe.log_error(title=f"inkasakti_theme: workspace {workspace}")
	frappe.clear_cache()
