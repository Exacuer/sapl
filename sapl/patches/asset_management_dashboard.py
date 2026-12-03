"""Redesign ERPNext's standard 'Asset' dashboard (/app/dashboard-view/Asset).

ERPNext refuses to save a standard Dashboard with custom cards/charts, and in developer mode
saving it would export into ERPNext's files. So the card/chart rows are written to the
database directly; ERPNext's JSON files are never touched.
"""

import json

import frappe

from sapl.patches import asset_management_workspace as ws_patch

DASHBOARD = "Asset"
OLD_CUSTOM_DASHBOARD = "Asset Management"

CUSTOM_CARDS = (
	("Warranty Expiring (60 days)", "sapl.api.asset_cards.warranty_expiring", "#ECAD4B"),
	("Replacement Due (5+ years)", "sapl.api.asset_cards.replacement_due", "#E24C4C"),
)

TIMESERIES_CHARTS = (
	# name, doctype, date field, type, filters, color
	("Asset Movements per Month", "Asset Movement", "transaction_date", "Bar",
	 [["Asset Movement", "docstatus", "=", 1, False]], "#2490EF"),
	("Assets Issued per Month", "Asset Movement", "transaction_date", "Bar",
	 [["Asset Movement", "docstatus", "=", 1, False],
	  ["Asset Movement", "purpose", "in", ["Issue", "Transfer and Issue"], False]], "#29CD42"),
	("Assets Returned per Month", "Asset Movement", "transaction_date", "Bar",
	 [["Asset Movement", "docstatus", "=", 1, False],
	  ["Asset Movement", "purpose", "=", "Return to Company", False]], "#FF8C47"),
	("Repairs Reported per Month", "Asset Repair", "failure_date", "Line",
	 [["Asset Repair", "docstatus", "<", 2, False]], "#E24C4C"),
)

GROUP_CHARTS = (
	("Asset Requests by Stage", "Asset Request", "workflow_state", "Donut", [["Asset Request", "docstatus", "<", 2, False]]),
	("Movements by Type", "Asset Movement", "purpose", "Donut", [["Asset Movement", "docstatus", "=", 1, False]]),
	("Return Reasons", "Asset Movement", "custom_return_reason", "Bar",
	 [["Asset Movement", "docstatus", "=", 1, False], ["Asset Movement", "purpose", "=", "Return to Company", False],
	  ["Asset Movement", "custom_return_reason", "is", "set", False]]),
	("Assets by Department", "Asset", "department", "Bar",
	 [["Asset", "docstatus", "=", 1, False], ["Asset", "status", "not in", ["Sold", "Scrapped", "Capitalized", "Decapitalized"], False],
	  ["Asset", "department", "is", "set", False]]),
)

MOVEMENT_CARDS = (
	("Movements This Month", [["Asset Movement", "docstatus", "=", 1, False],
	                          ["Asset Movement", "transaction_date", "Timespan", "this month", False]], "#2490EF"),
	("Issued This Month", [["Asset Movement", "docstatus", "=", 1, False],
	                       ["Asset Movement", "purpose", "in", ["Issue", "Transfer and Issue"], False],
	                       ["Asset Movement", "transaction_date", "Timespan", "this month", False]], "#29CD42"),
	("Returned This Month", [["Asset Movement", "docstatus", "=", 1, False],
	                         ["Asset Movement", "purpose", "=", "Return to Company", False],
	                         ["Asset Movement", "transaction_date", "Timespan", "this month", False]], "#FF8C47"),
)

# Order on the dashboard
CARDS = [
	"Active Assets", "Assigned to Employees", "Spare Assets", "Out of Order",
	"Movements This Month", "Issued This Month", "Returned This Month", "Open Repairs",
	"Repairs Awaiting Approval", "Open Asset Requests", "Warranty Expiring (60 days)", "Replacement Due (5+ years)",
]
# Counts and movement only; the value (price) charts are left off this dashboard
CHARTS = [
	("Asset Movements per Month", "Full"),
	("Assets Issued per Month", "Half"),
	("Assets Returned per Month", "Half"),
	("Movements by Type", "Half"),
	("Return Reasons", "Half"),
	("Assets by Location", "Half"),
	("Assets by Department", "Half"),
	("Assets by Category", "Half"),
	("Assets by Status", "Half"),
	("Repairs Reported per Month", "Half"),
	("Repairs by Stage", "Half"),
	("Asset Requests by Stage", "Half"),
]


def execute():
	for label, method, color in CUSTOM_CARDS:
		card = frappe.get_doc("Number Card", label) if frappe.db.exists("Number Card", label) else frappe.new_doc("Number Card")
		card.update(
			{
				"label": label, "type": "Custom", "method": method, "document_type": "Asset",
				"is_public": 1, "is_standard": 0, "module": "Sapl Hr", "color": color,
				"show_percentage_stats": 0,
			}
		)
		card.save(ignore_permissions=True)

	for name, doctype, date_field, chart_type, filters, color in TIMESERIES_CHARTS:
		chart = frappe.get_doc("Dashboard Chart", name) if frappe.db.exists("Dashboard Chart", name) else frappe.new_doc("Dashboard Chart")
		chart.update(
			{
				"chart_name": name, "chart_type": "Count", "document_type": doctype,
				"based_on": date_field, "timeseries": 1, "timespan": "Last Year",
				"time_interval": "Monthly", "type": chart_type, "filters_json": json.dumps(filters),
				"is_public": 1, "is_standard": 0, "module": "Sapl Hr", "color": color,
			}
		)
		chart.save(ignore_permissions=True)

	for name, doctype, group_by, chart_type, filters in ws_patch.CHARTS + GROUP_CHARTS:
		ws_patch.make_chart(name, doctype, group_by, chart_type, filters)

	for label, filters, color in MOVEMENT_CARDS:
		ws_patch.make_number_card(label, "Asset Movement", filters, color)

	# Counts, not money: Frappe fills Dashboard Chart.currency with the company currency
	for name in frappe.get_all("Dashboard Chart", filters={"module": "Sapl Hr", "document_type": ["like", "Asset%"]}, pluck="name"):
		frappe.db.set_value("Dashboard Chart", name, "currency", None, update_modified=False)

	set_dashboard_rows()
	if frappe.db.exists("Dashboard", OLD_CUSTOM_DASHBOARD):
		frappe.delete_doc("Dashboard", OLD_CUSTOM_DASHBOARD, ignore_permissions=True, force=True)

	# Point the workspace's dashboard shortcut here and rebuild it
	ws_patch.make_workspace()


def set_dashboard_rows():
	if not frappe.db.exists("Dashboard", DASHBOARD):
		return
	frappe.db.delete("Number Card Link", {"parent": DASHBOARD, "parenttype": "Dashboard"})
	frappe.db.delete("Dashboard Chart Link", {"parent": DASHBOARD, "parenttype": "Dashboard"})

	def insert(doctype, idx, parentfield, **row):
		frappe.get_doc(
			{"doctype": doctype, "parent": DASHBOARD, "parenttype": "Dashboard", "parentfield": parentfield, "idx": idx, **row}
		).db_insert()

	cards = [c for c in CARDS if frappe.db.exists("Number Card", c)]
	for idx, card in enumerate(cards, 1):
		insert("Number Card Link", idx, "cards", card=card)
	charts = [(c, w) for c, w in CHARTS if frappe.db.exists("Dashboard Chart", c)]
	for idx, (chart, width) in enumerate(charts, 1):
		insert("Dashboard Chart Link", idx, "charts", chart=chart, width=width)

	# Newer than ERPNext's JSON, so a normal migrate does not re-sync the old layout over it
	frappe.db.set_value("Dashboard", DASHBOARD, "modified", frappe.utils.now(), update_modified=False)
	frappe.clear_cache(doctype="Dashboard")
