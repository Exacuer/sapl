# Copyright (c) 2026, parag and contributors
"""Laptops the company does not own: rented from a vendor, or provided by a client.

An asset counts as Rented when its category name mentions "rent" or its Asset Owner is a
Supplier, and as Client when its category name mentions "client" or its owner is a Customer.
"""

import frappe
from frappe import _
from frappe.utils import date_diff, today

DISPOSED = ("Sold", "Scrapped", "Capitalized", "Decapitalized")
OPTIONAL_FIELDS = ("custom_employee_name", "custom_barcode_no", "custom_operating_systems_name", "custom_ram",
				   "custom_storage_capacity")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	data = get_data(filters)
	return get_columns(), data, None, None, get_summary(data)


def get_columns():
	return [
		{"label": _("Asset"), "fieldname": "name", "fieldtype": "Link", "options": "Asset", "width": 150},
		{"label": _("Asset Name"), "fieldname": "asset_name", "fieldtype": "Data", "width": 150},
		{"label": _("Type"), "fieldname": "laptop_type", "fieldtype": "Data", "width": 80},
		{"label": _("Asset Category"), "fieldname": "asset_category", "fieldtype": "Link", "options": "Asset Category", "width": 130},
		{"label": _("Serial / Barcode No"), "fieldname": "custom_barcode_no", "fieldtype": "Data", "width": 140},
		{"label": _("Rented From / Client"), "fieldname": "owned_by", "fieldtype": "Data", "width": 160},
		{"label": _("Custodian"), "fieldname": "custodian", "fieldtype": "Link", "options": "Employee", "width": 110},
		{"label": _("Employee Name"), "fieldname": "custom_employee_name", "fieldtype": "Data", "width": 170},
		{"label": _("Department"), "fieldname": "department", "fieldtype": "Link", "options": "Department", "width": 160},
		{"label": _("Location"), "fieldname": "location", "fieldtype": "Link", "options": "Location", "width": 100},
		{"label": _("System Name"), "fieldname": "custom_operating_systems_name", "fieldtype": "Data", "width": 140},
		{"label": _("RAM"), "fieldname": "custom_ram", "fieldtype": "Data", "width": 80},
		{"label": _("Storage"), "fieldname": "custom_storage_capacity", "fieldtype": "Data", "width": 90},
		{"label": _("In Use Since"), "fieldname": "available_for_use_date", "fieldtype": "Date", "width": 110},
		{"label": _("Days in Use"), "fieldname": "days_in_use", "fieldtype": "Int", "width": 90},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 130},
	]


def laptop_type(asset):
	category = (asset.asset_category or "").lower()
	if "client" in category or asset.asset_owner == "Customer":
		return "Client"
	if "rent" in category or asset.asset_owner == "Supplier":
		return "Rented"
	return None


def get_data(filters):
	categories = [
		c for c in frappe.get_all("Asset Category", pluck="name") if "rent" in c.lower() or "client" in c.lower()
	]
	conditions = {"docstatus": 1}
	if not filters.get("include_disposed"):
		conditions["status"] = ["not in", DISPOSED]
	for field in ("company", "custodian", "department", "location"):
		if filters.get(field):
			conditions[field] = filters.get(field)

	meta = frappe.get_meta("Asset")
	fields = ["name", "asset_name", "asset_category", "asset_owner", "supplier", "customer", "custodian", "department",
			  "location", "available_for_use_date", "status"]
	fields += [f for f in OPTIONAL_FIELDS if meta.has_field(f)]

	or_conditions = [["asset_owner", "in", ["Supplier", "Customer"]]]
	if categories:
		or_conditions.append(["asset_category", "in", categories])

	rows = []
	for a in frappe.get_list("Asset", filters=conditions, or_filters=or_conditions, fields=fields, order_by="asset_category, name"):
		a.laptop_type = laptop_type(a)
		if not a.laptop_type or (filters.get("laptop_type") and a.laptop_type != filters.laptop_type):
			continue
		a.laptop_type = _(a.laptop_type)
		a.owned_by = a.supplier if a.laptop_type == _("Rented") else a.customer
		a.days_in_use = date_diff(today(), a.available_for_use_date) if a.available_for_use_date else None
		rows.append(a)
	return rows


def get_summary(rows):
	return [
		{"label": _("Total"), "value": len(rows), "indicator": "Blue", "datatype": "Int"},
		{"label": _("Rented"), "value": sum(r.laptop_type == _("Rented") for r in rows), "indicator": "Orange", "datatype": "Int"},
		{"label": _("Client"), "value": sum(r.laptop_type == _("Client") for r in rows), "indicator": "Purple", "datatype": "Int"},
		{"label": _("With Employees"), "value": sum(bool(r.custodian) for r in rows), "indicator": "Green", "datatype": "Int"},
		{"label": _("Unassigned"), "value": sum(not r.custodian for r in rows), "indicator": "Red", "datatype": "Int"},
	]
