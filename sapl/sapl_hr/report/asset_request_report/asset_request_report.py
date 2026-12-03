# Copyright (c) 2026, parag and contributors
"""Asset Requests with their stage, purchase order, issued asset and days open."""

import frappe
from frappe import _
from frappe.utils import date_diff, today

CLOSED = ("Received", "Rejected", "Cancelled")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	data = get_data(filters)
	return get_columns(), data, None, None, get_summary(data)


def get_columns():
	return [
		{"label": _("Request"), "fieldname": "name", "fieldtype": "Link", "options": "Asset Request", "width": 160},
		{"label": _("Request Date"), "fieldname": "request_date", "fieldtype": "Date", "width": 110},
		{"label": _("Employee"), "fieldname": "requested_by", "fieldtype": "Link", "options": "Employee", "width": 110},
		{"label": _("Employee Name"), "fieldname": "employee_name", "fieldtype": "Data", "width": 170},
		{"label": _("Department"), "fieldname": "department", "fieldtype": "Link", "options": "Department", "width": 160},
		{"label": _("Request Type"), "fieldname": "request_type", "fieldtype": "Data", "width": 110},
		{"label": _("Asset Category"), "fieldname": "asset_category", "fieldtype": "Link", "options": "Asset Category", "width": 140},
		{"label": _("Item"), "fieldname": "item_name", "fieldtype": "Data", "width": 160},
		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Int", "width": 60},
		{"label": _("Priority"), "fieldname": "priority", "fieldtype": "Data", "width": 90},
		{"label": _("Required By"), "fieldname": "required_by", "fieldtype": "Date", "width": 110},
		{"label": _("Status"), "fieldname": "workflow_state", "fieldtype": "Data", "width": 110},
		{"label": _("Estimated Cost"), "fieldname": "estimated_cost", "fieldtype": "Currency", "width": 120},
		{"label": _("Purchase Order"), "fieldname": "purchase_order", "fieldtype": "Link", "options": "Purchase Order", "width": 150},
		{"label": _("Asset Issued"), "fieldname": "asset", "fieldtype": "Link", "options": "Asset", "width": 150},
		{"label": _("Days Open"), "fieldname": "days_open", "fieldtype": "Int", "width": 90},
	]


def get_data(filters):
	conditions = {"docstatus": ["<", 2]}
	for field in ("company", "department", "requested_by", "request_type", "asset_category", "priority", "workflow_state"):
		if filters.get(field):
			conditions[field] = filters.get(field)
	if filters.get("from_date") and filters.get("to_date"):
		conditions["request_date"] = ["between", [filters.from_date, filters.to_date]]

	rows = frappe.get_list(
		"Asset Request",
		filters=conditions,
		fields=[
			"name", "request_date", "requested_by", "employee_name", "department", "request_type", "asset_category",
			"item_name", "item_code", "qty", "priority", "required_by", "workflow_state", "estimated_cost",
			"purchase_order", "asset",
		],
		order_by="request_date desc, name desc",
	)
	for r in rows:
		r.item_name = r.item_name or r.item_code
		r.days_open = None if r.workflow_state in CLOSED or not r.request_date else date_diff(today(), r.request_date)
	return rows


def get_summary(rows):
	def count(states):
		return sum(r.workflow_state in states for r in rows)

	return [
		{"label": _("Requests"), "value": len(rows), "indicator": "Blue", "datatype": "Int"},
		{"label": _("Awaiting Approval"), "value": count(("Requested",)), "indicator": "Orange", "datatype": "Int"},
		{"label": _("Approved / Ordered"), "value": count(("Approved", "Ordered")), "indicator": "Blue", "datatype": "Int"},
		{"label": _("Received"), "value": count(("Received",)), "indicator": "Green", "datatype": "Int"},
		{"label": _("Rejected"), "value": count(("Rejected",)), "indicator": "Red", "datatype": "Int"},
	]
