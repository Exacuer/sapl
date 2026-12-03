# Copyright (c) 2026, parag and contributors
"""Asset Disposal Requests: what was scrapped, sold or donated, at what book value and sale amount."""

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	data = get_data(filters)
	return get_columns(), data, None, None, get_summary(data)


def get_columns():
	return [
		{"label": _("Disposal Request"), "fieldname": "name", "fieldtype": "Link", "options": "Asset Disposal Request", "width": 160},
		{"label": _("Request Date"), "fieldname": "request_date", "fieldtype": "Date", "width": 110},
		{"label": _("Asset"), "fieldname": "asset", "fieldtype": "Link", "options": "Asset", "width": 150},
		{"label": _("Asset Name"), "fieldname": "asset_name", "fieldtype": "Data", "width": 160},
		{"label": _("Asset Category"), "fieldname": "asset_category", "fieldtype": "Link", "options": "Asset Category", "width": 140},
		{"label": _("Custodian"), "fieldname": "custodian_name", "fieldtype": "Data", "width": 160},
		{"label": _("Disposal Type"), "fieldname": "disposal_type", "fieldtype": "Data", "width": 100},
		{"label": _("Reason"), "fieldname": "reason", "fieldtype": "Data", "width": 150},
		{"label": _("Status"), "fieldname": "workflow_state", "fieldtype": "Data", "width": 100},
		{"label": _("Book Value"), "fieldname": "book_value", "fieldtype": "Currency", "width": 120},
		{"label": _("Sale Amount"), "fieldname": "sale_amount", "fieldtype": "Currency", "width": 120},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 140},
		{"label": _("Disposal Date"), "fieldname": "disposal_date", "fieldtype": "Date", "width": 110},
		{"label": _("Sales Invoice"), "fieldname": "sales_invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 150},
		{"label": _("Scrap Journal Entry"), "fieldname": "journal_entry", "fieldtype": "Link", "options": "Journal Entry", "width": 150},
	]


def get_data(filters):
	conditions = {"docstatus": ["<", 2]}
	for field in ("company", "disposal_type", "reason", "asset_category", "workflow_state"):
		if filters.get(field):
			conditions[field] = filters.get(field)
	if filters.get("from_date") and filters.get("to_date"):
		conditions["request_date"] = ["between", [filters.from_date, filters.to_date]]
	return frappe.get_list(
		"Asset Disposal Request",
		filters=conditions,
		fields=[
			"name", "request_date", "asset", "asset_name", "asset_category", "custodian_name", "disposal_type",
			"reason", "workflow_state", "book_value", "sale_amount", "customer", "disposal_date", "sales_invoice",
			"journal_entry",
		],
		order_by="request_date desc, name desc",
	)


def get_summary(rows):
	disposed = [r for r in rows if r.workflow_state == "Disposed"]
	return [
		{"label": _("Requests"), "value": len(rows), "indicator": "Blue", "datatype": "Int"},
		{"label": _("Pending"), "value": sum(r.workflow_state in ("Requested", "Approved") for r in rows), "indicator": "Orange", "datatype": "Int"},
		{"label": _("Disposed"), "value": len(disposed), "indicator": "Green", "datatype": "Int"},
		{"label": _("Book Value Disposed"), "value": sum(r.book_value or 0 for r in disposed), "indicator": "Red", "datatype": "Currency"},
		{"label": _("Sale Proceeds"), "value": sum(r.sale_amount or 0 for r in disposed if r.disposal_type == "Sell"), "indicator": "Green", "datatype": "Currency"},
	]
