"""Redesign of ERPNext's standard 'Assets' workspace: KPIs, lifecycle shortcuts, charts, links.

Saving a standard public workspace in developer mode exports it into ERPNext's files, so the
layout and its rows are written to the database directly. Everything here is idempotent.
"""

import json

import frappe

WORKSPACE = "Assets"
OLD_CUSTOM_WORKSPACE = "Asset Management"
ACTIVE = ["not in", ["Sold", "Scrapped", "Capitalized", "Decapitalized"]]


def f(doctype, field, op, value):
	return [doctype, field, op, value, False]


NUMBER_CARDS = (
	# label, doctype, filters, color
	("Active Assets", "Asset", [f("Asset", "docstatus", "=", 1), f("Asset", "status", *ACTIVE)], "#2490EF"),
	("Assigned to Employees", "Asset",
	 [f("Asset", "docstatus", "=", 1), f("Asset", "status", *ACTIVE), f("Asset", "custodian", "is", "set")], "#29CD42"),
	("Spare Assets", "Asset",
	 [f("Asset", "docstatus", "=", 1), f("Asset", "status", *ACTIVE), f("Asset", "custom_is_spare_asset", "=", 1)], "#11A3B5"),
	("Out of Order", "Asset", [f("Asset", "docstatus", "=", 1), f("Asset", "status", "=", "Out of Order")], "#E24C4C"),
	("Repairs Awaiting Approval", "Asset Repair",
	 [f("Asset Repair", "docstatus", "=", 0), f("Asset Repair", "workflow_state", "=", "Reported")], "#ECAD4B"),
	("Open Repairs", "Asset Repair",
	 [f("Asset Repair", "docstatus", "=", 0),
	  f("Asset Repair", "workflow_state", "in", ["Reported", "Approved", "Sent to Vendor", "Under Repair"])], "#FF8C47"),
	("Open Asset Requests", "Asset Request",
	 [f("Asset Request", "docstatus", "=", 0),
	  f("Asset Request", "workflow_state", "in", ["Requested", "Approved", "Ordered"])], "#7575FF"),
	("Open Disposal Requests", "Asset Disposal Request",
	 [f("Asset Disposal Request", "docstatus", "=", 0),
	  f("Asset Disposal Request", "workflow_state", "in", ["Requested", "Approved"])], "#7C7C7C"),
)

CHARTS = (
	# name, doctype, group by, type, filters
	("Assets by Category", "Asset", "asset_category", "Bar", [f("Asset", "docstatus", "=", 1), f("Asset", "status", *ACTIVE)]),
	("Assets by Status", "Asset", "status", "Donut", [f("Asset", "docstatus", "=", 1)]),
	("Assets by Location", "Asset", "location", "Bar", [f("Asset", "docstatus", "=", 1), f("Asset", "status", *ACTIVE), f("Asset", "location", "is", "set")]),
	("Repairs by Stage", "Asset Repair", "workflow_state", "Donut", [f("Asset Repair", "docstatus", "<", 2)]),
)

LIFECYCLE_SHORTCUTS = (
	# label, type, link_to / url, color, stats filter, format
	("Asset Request", "DocType", "Asset Request", "Blue",
	 {"docstatus": 0, "workflow_state": ["in", ["Requested", "Approved", "Ordered"]]}, "{} Open"),
	("Asset Repair", "DocType", "Asset Repair", "Orange",
	 {"docstatus": 0, "workflow_state": ["in", ["Reported", "Approved", "Sent to Vendor", "Under Repair"]]}, "{} Open"),
	("Asset Disposal Request", "DocType", "Asset Disposal Request", "Red",
	 {"docstatus": 0, "workflow_state": ["in", ["Requested", "Approved"]]}, "{} Open"),
	("Asset Movement", "DocType", "Asset Movement", "Cyan", {"docstatus": 0}, "{} Draft"),
	("Asset History", "Page", "asset-history", "Green", None, None),
	("Asset Dashboard", "Dashboard", "Asset", "Pink", None, None),
)

QUICK_SHORTCUTS = (
	("Asset", "DocType", "Asset", "Grey", None, None),
	("Asset Category", "DocType", "Asset Category", "Grey", None, None),
	("Fixed Asset Items", "DocType", "Item", "Grey", {"is_fixed_asset": 1, "disabled": 0}, "{} Items"),
	("Fixed Asset Register", "Report", "Fixed Asset Register", "Grey", None, None),
)

LINK_CARDS = (
	("Asset Lifecycle", [
		("Asset Request", "DocType", "Asset Request"),
		("Asset Repair", "DocType", "Asset Repair"),
		("Asset Disposal Request", "DocType", "Asset Disposal Request"),
		("Asset Movement", "DocType", "Asset Movement"),
		("Asset History", "Page", "asset-history"),
		("Asset Lifecycle Template", "DocType", "Asset Lifecycle Template"),
	]),
	("Assets", [
		("Asset", "DocType", "Asset"),
		("Asset Category", "DocType", "Asset Category"),
		("Location", "DocType", "Location"),
		("Item", "DocType", "Item"),
		("Return Reason", "DocType", "Return Reason"),
	]),
	("Maintenance", [
		("Asset Maintenance Team", "DocType", "Asset Maintenance Team"),
		("Asset Maintenance", "DocType", "Asset Maintenance"),
		("Asset Maintenance Log", "DocType", "Asset Maintenance Log"),
		("Asset Value Adjustment", "DocType", "Asset Value Adjustment"),
		("Asset Capitalization", "DocType", "Asset Capitalization"),
	]),
	("Reports", [
		("Fixed Asset Register", "Report", "Fixed Asset Register"),
		("Asset Ledger Report", "Report", "Asset Ledger Report"),
		("Rented and Client Laptop Report", "Report", "Rented and Client Laptop Report"),
		("Consolidated Asset Master Report", "Report", "Consolidated Asset Master Report"),
		("Asset Depreciation Ledger", "Report", "Asset Depreciation Ledger"),
		("Asset Depreciations and Balances", "Report", "Asset Depreciations and Balances"),
		("Asset Request Report", "Report", "Asset Request Report"),
		("Asset Transfer Report", "Report", "Asset Transfer Report"),
		("Asset Repair Report", "Report", "Asset Repair Report"),
		("Asset Maintenance", "Report", "Asset Maintenance"),
		("Asset Disposal Report", "Report", "Asset Disposal Report"),
		("Scrapped Asset Report", "Report", "Scrapped Asset Report"),
		("Asset Activity", "DocType", "Asset Activity"),
		("IT Renewal Report", "Report", "IT Renewal Report"),
		("AWS Server Inventory Report", "Report", "AWS Server Inventory Report"),
		("Software Installation Report", "Report", "Software Installation Report"),
	]),
	("IT Inventory", [
		("SAPL AWS Server Inventory", "DocType", "SAPL AWS Server Inventory"),
		("SSL", "DocType", "SSL"),
		("Domain management", "DocType", "Domain management"),
		("Asset Software", "DocType", "Asset Software"),
		("Installed Software", "DocType", "Installed Software"),
	]),
)


def execute():
	for label, doctype, filters, color in NUMBER_CARDS:
		make_number_card(label, doctype, filters, color)
	for name, doctype, group_by, chart_type, filters in CHARTS:
		make_chart(name, doctype, group_by, chart_type, filters)
	make_workspace()


def make_number_card(label, doctype, filters, color):
	card = frappe.get_doc("Number Card", label) if frappe.db.exists("Number Card", label) else frappe.new_doc("Number Card")
	card.update(
		{
			"label": label,
			"type": "Document Type",
			"function": "Count",
			"document_type": doctype,
			"filters_json": json.dumps(filters),
			"is_public": 1,
			"is_standard": 0,
			"module": "Sapl Hr",
			"color": color,
			"show_percentage_stats": 0,
		}
	)
	card.save(ignore_permissions=True)


def make_chart(name, doctype, group_by, chart_type, filters):
	chart = frappe.get_doc("Dashboard Chart", name) if frappe.db.exists("Dashboard Chart", name) else frappe.new_doc("Dashboard Chart")
	chart.update(
		{
			"chart_name": name,
			"chart_type": "Group By",
			"document_type": doctype,
			"group_by_type": "Count",
			"group_by_based_on": group_by,
			"number_of_groups": 10,
			"type": chart_type,
			"filters_json": json.dumps(filters),
			"is_public": 1,
			"is_standard": 0,
			"module": "Sapl Hr",
			"timeseries": 0,
		}
	)
	chart.save(ignore_permissions=True)


def _shortcut_rows(shortcuts):
	rows = []
	for label, link_type, target, color, stats, fmt in shortcuts:
		row = {"label": label, "type": link_type, "color": color}
		if link_type == "URL":
			row["url"] = target
		else:
			row["link_to"] = target
		if stats:
			row["stats_filter"] = json.dumps(stats)
			row["format"] = fmt
		rows.append(row)
	return rows


def make_workspace():
	if not frappe.db.exists("Workspace", WORKSPACE):
		return
	ws = frappe.get_doc("Workspace", WORKSPACE)
	ws.number_cards = []
	ws.charts = []
	ws.shortcuts = []
	ws.links = []

	for label, *_ in NUMBER_CARDS:
		ws.append("number_cards", {"number_card_name": label, "label": label})
	# No charts on the workspace; they live on the Asset dashboard
	charts = []
	for name in charts:
		ws.append("charts", {"chart_name": name, "label": name})
	for row in _shortcut_rows(LIFECYCLE_SHORTCUTS + QUICK_SHORTCUTS):
		ws.append("shortcuts", row)
	for card, links in LINK_CARDS:
		links = [l for l in links if l[1] not in ("DocType", "Report") or frappe.db.exists(l[1], l[2])]
		ws.append("links", {"type": "Card Break", "label": card, "link_count": len(links)})
		for label, link_type, target in links:
			ws.append(
				"links",
				{
					"type": "Link",
					"label": label,
					"link_type": link_type,
					"link_to": target,
					"is_query_report": 1 if link_type == "Report" and frappe.db.get_value("Report", target, "report_type") != "Report Builder" else 0,
				},
			)

	def block(type_, **data):
		return {"id": frappe.generate_hash(length=10), "type": type_, "data": data}

	def header(text):
		return block("header", text=f'<span class="h4"><b>{text}</b></span>', col=12)

	content = [header("Overview")]
	content += [block("number_card", number_card_name=label, col=3) for label, *_ in NUMBER_CARDS]
	content += [block("spacer", col=12), header("Asset Lifecycle")]
	content += [block("shortcut", shortcut_name=s[0], col=4) for s in LIFECYCLE_SHORTCUTS]
	content += [block("spacer", col=12), header("Quick Access")]
	content += [block("shortcut", shortcut_name=s[0], col=3) for s in QUICK_SHORTCUTS]
	content += [block("spacer", col=12), header("Masters &amp; Reports")]
	content += [block("card", card_name=card, col=4) for card, _ in LINK_CARDS]
	ws.content = json.dumps(content)

	write_to_db(ws)
	remove_old_custom_workspace()
	frappe.cache.delete_key("bootinfo")
	frappe.clear_cache()


TABLES = {
	"number_cards": "Workspace Number Card",
	"charts": "Workspace Chart",
	"shortcuts": "Workspace Shortcut",
	"links": "Workspace Link",
}


def write_to_db(ws):
	"""Persist rows + layout without Workspace.save() (which would export into ERPNext's files)."""
	for field, child_doctype in TABLES.items():
		frappe.db.delete(child_doctype, {"parent": ws.name, "parenttype": "Workspace", "parentfield": field})
		for idx, row in enumerate(ws.get(field), 1):
			row.update({"parent": ws.name, "parenttype": "Workspace", "parentfield": field, "idx": idx, "name": None})
			row.db_insert()
	# Newer modified than ERPNext's JSON, so a normal migrate keeps this layout
	frappe.db.set_value("Workspace", ws.name, {"content": ws.content, "is_hidden": 0})


def remove_old_custom_workspace():
	"""The earlier separate 'Asset Management' workspace is replaced by the redesigned 'Assets'."""
	if not frappe.db.exists("Workspace", OLD_CUSTOM_WORKSPACE):
		return
	for child_doctype in TABLES.values():
		frappe.db.delete(child_doctype, {"parent": OLD_CUSTOM_WORKSPACE, "parenttype": "Workspace"})
	frappe.db.delete("Workspace", {"name": OLD_CUSTOM_WORKSPACE})
