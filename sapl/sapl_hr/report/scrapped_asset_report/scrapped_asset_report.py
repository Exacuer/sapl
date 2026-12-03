# Copyright (c) 2026, parag and contributors
# For license information, please see license.txt

import re
import frappe
from frappe import _

from sapl.utils_asset import add_barcode_column


def execute(filters=None):
	columns = get_columns()
	data = get_data(filters)
	return add_barcode_column(columns, data, after="item_name")


def get_columns():
	return [
		{
			"label": _("Asset ID"),
			"fieldname": "asset_id",
			"fieldtype": "Link",
			"options": "Asset",
			"width": 160,
		},
		{
			"label": _("Item Code"),
			"fieldname": "item_code",
			"fieldtype": "Link",
			"options": "Item",
			"width": 150,
		},
		{
			"label": _("Item Name"),
			"fieldname": "item_name",
			"fieldtype": "Data",
			"width": 180,
		},
		{
			"label": _("Asset / System Details"),
			"fieldname": "asset_details",
			"fieldtype": "Data",
			"width": 260,
		},
		{
			"label": _("Last Assigned Employee"),
			"fieldname": "last_assigned_employee",
			"fieldtype": "Data",
			"width": 200,
		},
		{
			"label": _("Scrap Date"),
			"fieldname": "scrap_date",
			"fieldtype": "Date",
			"width": 120,
		},
		{
			"label": _("Scrap Reason"),
			"fieldname": "scrap_reason",
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"label": _("Authorised By"),
			"fieldname": "authorised_by",
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"label": _("Disposal Method"),
			"fieldname": "disposal_method",
			"fieldtype": "Data",
			"width": 160,
		},
	]


def clean_barcode(val):
	if not val:
		return ""
	val_str = str(val).strip()
	match = re.search(r'data-barcode-value=["\']([^"\']+)["\']', val_str)
	if match:
		return match.group(1).strip()
	text_match = re.search(r"<text[^>]*>([^<]+)</text>", val_str)
	if text_match:
		return text_match.group(1).strip()
	clean = re.sub(r"<[^>]+>", "", val_str).strip()
	return clean if clean else val_str


def format_asset_details(asset_name, item_name, item_code, barcode, os_name):
	details = []
	name_parts = []
	if asset_name:
		name_parts.append(asset_name)
	if item_name and item_name != asset_name:
		name_parts.append(f"Model: {item_name}")
	elif item_code and item_code != asset_name:
		name_parts.append(f"Item: {item_code}")

	if name_parts:
		details.append(" - ".join(name_parts))

	barcode_val = clean_barcode(barcode)
	if barcode_val:
		details.append(f"Barcode/Serial: {barcode_val}")

	if os_name:
		details.append(f"OS: {os_name}")

	return " | ".join(details) if details else (asset_name or item_code or "-")


def get_data(filters):
	filters = filters or {}

	asset_cond = ""
	asset_values = {}
	if filters.get("company"):
		asset_cond += " AND a.company = %(company)s"
		asset_values["company"] = filters.get("company")
	if filters.get("asset"):
		asset_cond += " AND a.name = %(asset)s"
		asset_values["asset"] = filters.get("asset")

	query = f"""
		SELECT
			a.name AS asset_id,
			a.asset_name,
			a.item_code,
			a.item_name,
			a.custom_barcode,
			a.custom_operating_systems_name,
			a.status,
			a.disposal_date,
			a.journal_entry_for_scrap,
			a.custodian,
			a.department,
			a.company,
			a.modified,
			a.modified_by,
			a.owner,
			emp.employee_name AS custodian_name,
			emp.department AS custodian_dept,
			COALESCE(u.full_name, a.modified_by, a.owner) AS authorised_by
		FROM `tabAsset` a
		LEFT JOIN `tabEmployee` emp ON emp.name = a.custodian
		LEFT JOIN `tabUser` u ON u.name = COALESCE(a.modified_by, a.owner)
		WHERE (
			a.status IN ('Scrapped', 'Sold', 'Out of Order', 'Disposed')
			OR a.disposal_date IS NOT NULL
			OR a.journal_entry_for_scrap IS NOT NULL
		) {asset_cond}
		ORDER BY a.modified DESC
	"""

	assets = frappe.db.sql(query, asset_values, as_dict=True)

	records = []
	for a in assets:
		asset_details = format_asset_details(
			a.asset_name,
			a.item_name,
			a.item_code,
			a.custom_barcode,
			a.custom_operating_systems_name
		)

		# Find last assigned employee
		emp_name = "-"
		emp_id = a.custodian
		dept = a.custodian_dept or a.department or "-"
		if a.custodian:
			emp_name = f"{a.custodian_name} ({a.custodian})" if a.custodian_name else a.custodian
		else:
			# Query last movement
			last_mov = frappe.db.sql("""
				SELECT ami.to_employee, emp.employee_name, emp.department
				FROM `tabAsset Movement Item` ami
				INNER JOIN `tabAsset Movement` am ON am.name = ami.parent
				LEFT JOIN `tabEmployee` emp ON emp.name = ami.to_employee
				WHERE ami.asset = %s AND am.docstatus = 1 AND ami.to_employee IS NOT NULL
				ORDER BY am.transaction_date DESC LIMIT 1
			""", (a.asset_id,), as_dict=True)
			if last_mov:
				emp_id = last_mov[0].to_employee
				emp_name = f"{last_mov[0].employee_name} ({last_mov[0].to_employee})" if last_mov[0].employee_name else last_mov[0].to_employee
				dept = last_mov[0].department or dept

		# Scrap Date
		scrap_dt = a.disposal_date or (a.modified.date() if a.modified else None)

		# Determine Scrap Reason & Disposal Method
		if a.status == "Sold":
			reason = "Sold"
			method = "Sold"
		elif a.status == "Out of Order":
			reason = "Irreparable"
			method = "Other"
		elif a.status == "Scrapped":
			# Use the Return Reason from the return-to-company movement, if any
			return_reason = frappe.db.sql("""
				SELECT am.custom_return_reason
				FROM `tabAsset Movement Item` ami
				INNER JOIN `tabAsset Movement` am ON am.name = ami.parent
				WHERE ami.asset = %s AND am.docstatus = 1 AND am.custom_is_return = 1
				ORDER BY am.transaction_date DESC LIMIT 1
			""", (a.asset_id,))
			reason = (return_reason and return_reason[0][0]) or "End-of-Life"
			method = "Destroyed"
		else:
			reason = "Obsolete"
			method = "Recycled"

		records.append({
			"asset_id": a.asset_id,
			"item_code": a.item_code,
			"item_name": a.item_name,
			"asset_details": asset_details,
			"last_assigned_employee": emp_name,
			"employee_id": emp_id,
			"department": dept,
			"scrap_date": scrap_dt,
			"scrap_reason": reason,
			"authorised_by": a.authorised_by or "-",
			"disposal_method": method,
		})

	# Apply Filters
	filtered_data = []
	for rec in records:
		if filters.get("from_date") and rec["scrap_date"] and str(rec["scrap_date"]) < str(filters.get("from_date")):
			continue
		if filters.get("to_date") and rec["scrap_date"] and str(rec["scrap_date"]) > str(filters.get("to_date")):
			continue
		if filters.get("scrap_reason") and rec["scrap_reason"] != filters.get("scrap_reason"):
			continue
		if filters.get("disposal_method") and rec["disposal_method"] != filters.get("disposal_method"):
			continue
		if filters.get("department") and rec["department"] != filters.get("department"):
			continue
		if filters.get("employee") and rec.get("employee_id") != filters.get("employee") and filters.get("employee") not in str(rec.get("last_assigned_employee")):
			continue

		filtered_data.append({
			"asset_id": rec["asset_id"],
			"item_code": rec["item_code"],
			"item_name": rec["item_name"],
			"asset_details": rec["asset_details"],
			"last_assigned_employee": rec["last_assigned_employee"],
			"scrap_date": rec["scrap_date"],
			"scrap_reason": rec["scrap_reason"],
			"authorised_by": rec["authorised_by"],
			"disposal_method": rec["disposal_method"],
		})

	return filtered_data