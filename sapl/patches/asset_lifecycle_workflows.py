"""Asset Request (purchase) and Asset Disposal Request (scrap) workflows + desk shortcuts."""

import frappe
from frappe.utils.fixtures import sync_fixtures

from sapl.utils.workflow import APPROVERS, OPERATORS, build_workflow


def execute():
	frappe.reload_doc("sapl_hr", "doctype", "asset_request")
	frappe.reload_doc("sapl_hr", "doctype", "asset_disposal_request")
	sync_fixtures("sapl")

	build_asset_request_workflow()

	build_workflow(
		"Asset Disposal Workflow",
		"Asset Disposal Request",
		states=(
			("Requested", "0", "Infra Team"),
			("Approved", "0", "Infra Team"),
			("Rejected", "0", "HR Manager"),
			("Disposed", "1", "Infra Team"),
		),
		transitions=(
			("Requested", "Approve", "Approved", APPROVERS, 0),
			("Requested", "Reject", "Rejected", APPROVERS, 0),
			("Rejected", "Reopen", "Requested", APPROVERS, 1),
			("Approved", "Mark Disposed", "Disposed", OPERATORS, 1),
		),
	)

	add_workspace_shortcuts()


def build_asset_request_workflow():
	"""No purchase step: once approved, the asset is created from the request (or a
	spare is picked) and the request is marked Received. "Ordered" stays only so
	requests already in it can still be completed."""
	build_workflow(
		"Asset Request Workflow",
		"Asset Request",
		states=(
			("Requested", "0", "Infra Team"),
			("Approved", "0", "Infra Team"),
			("Rejected", "0", "HR Manager"),
			("Ordered", "0", "Infra Team"),
			("Received", "1", "Infra Team"),
			("Cancelled", "2", "HR Manager"),
		),
		transitions=(
			("Requested", "Approve", "Approved", APPROVERS, 0),
			("Requested", "Reject", "Rejected", APPROVERS, 0),
			("Rejected", "Reopen", "Requested", APPROVERS, 1),
			("Approved", "Mark Received", "Received", OPERATORS, 1),
			("Ordered", "Mark Received", "Received", OPERATORS, 1),
			("Received", "Cancel", "Cancelled", APPROVERS, 1),
		),
	)


SHORTCUTS = (
	("Asset History", "asset-history", "Green", "Page"),
	("Asset Request", "Asset Request", "Blue", "DocType"),
	("Asset Repair", "Asset Repair", "Orange", "DocType"),
	("Asset Disposal Request", "Asset Disposal Request", "Red", "DocType"),
)


def add_workspace_shortcuts():
	"""Asset Request / Repair / Disposal shortcuts on the ERPNext Assets workspace."""
	if not frappe.db.exists("Workspace", "Assets"):
		return
	ws = frappe.get_doc("Workspace", "Assets")
	existing = {s.link_to for s in ws.shortcuts}
	added = False
	for label, link_to, color, link_type in SHORTCUTS:
		if link_to in existing:
			continue
		ws.append("shortcuts", {"type": link_type, "link_to": link_to, "label": label, "color": color})
		added = True
	if added:
		import json

		content = json.loads(ws.content or "[]")
		for label, *_ in reversed(SHORTCUTS):
			if not any(b.get("type") == "shortcut" and b.get("data", {}).get("shortcut_name") == label for b in content):
				content.insert(
					0,
					{
						"id": frappe.generate_hash(length=10),
						"type": "shortcut",
						"data": {"shortcut_name": label, "col": 4},
					},
				)
		ws.content = json.dumps(content)
		ws.save(ignore_permissions=True)
