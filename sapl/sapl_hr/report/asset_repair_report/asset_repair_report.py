# Copyright (c) 2026, parag and contributors
# For license information, please see license.txt

import re
import frappe
from frappe import _

from sapl.utils_asset import add_barcode_column


def execute(filters=None):
	columns = get_columns()
	data = get_data(filters)
	return add_barcode_column(columns, data)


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
			"label": _("Asset / System Details"),
			"fieldname": "asset_details",
			"fieldtype": "Data",
			"width": 260,
		},
		{
			"label": _("Employee Name"),
			"fieldname": "employee_name",
			"fieldtype": "Data",
			"width": 180,
		},
		{
			"label": _("Department"),
			"fieldname": "department",
			"fieldtype": "Link",
			"options": "Department",
			"width": 160,
		},
		{
			"label": _("Issue Description"),
			"fieldname": "issue_description",
			"fieldtype": "Data",
			"width": 260,
		},
		{
			"label": _("Sent for Repair Date"),
			"fieldname": "sent_for_repair_date",
			"fieldtype": "Date",
			"width": 140,
		},
		{
			"label": _("Actual Return Date"),
			"fieldname": "actual_return_date",
			"fieldtype": "Date",
			"width": 140,
		},
		{
			"label": _("Repair Status"),
			"fieldname": "repair_status",
			"fieldtype": "Data",
			"width": 130,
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
	records = []

	# 1. Fetch Assets Map
	asset_cond = ""
	asset_values = {}
	if filters.get("company"):
		asset_cond += " AND a.company = %(company)s"
		asset_values["company"] = filters.get("company")
	if filters.get("asset"):
		asset_cond += " AND a.name = %(asset)s"
		asset_values["asset"] = filters.get("asset")

	assets = frappe.db.sql(f"""
		SELECT
			a.name AS asset_id,
			a.asset_name,
			a.item_code,
			a.item_name,
			a.custom_barcode,
			a.custom_operating_systems_name,
			a.custodian,
			a.department,
			a.company,
			emp.employee_name AS custodian_name,
			emp.department AS custodian_dept
		FROM `tabAsset` a
		LEFT JOIN `tabEmployee` emp ON emp.name = a.custodian
		WHERE 1=1 {asset_cond}
	""", asset_values, as_dict=True)

	asset_map = {}
	for a in assets:
		details_str = format_asset_details(
			a.asset_name,
			a.item_name,
			a.item_code,
			a.custom_barcode,
			a.custom_operating_systems_name
		)
		asset_map[a.asset_id] = {
			"details": details_str,
			"custodian": a.custodian,
			"custodian_name": a.custodian_name,
			"department": a.custodian_dept or a.department,
			"company": a.company,
		}

	# 2. Query Asset Repair DocType
	repair_conditions = []
	repair_values = {}
	if filters.get("company"):
		repair_conditions.append("ar.company = %(company)s")
		repair_values["company"] = filters.get("company")
	if filters.get("asset"):
		repair_conditions.append("ar.asset = %(asset)s")
		repair_values["asset"] = filters.get("asset")

	rep_cond_str = (" AND " + " AND ".join(repair_conditions)) if repair_conditions else ""

	repairs = frappe.db.sql(f"""
		SELECT
			ar.name,
			ar.asset AS asset_id,
			ar.company,
			ar.repair_status,
			ar.description,
			ar.actions_performed,
			DATE(COALESCE(ar.failure_date, ar.creation)) AS sent_date,
			DATE(ar.completion_date) AS return_date,
			ar.docstatus
		FROM `tabAsset Repair` ar
		WHERE ar.docstatus < 2 {rep_cond_str}
		ORDER BY ar.creation DESC
	""", repair_values, as_dict=True)

	tracked_keys = set()

	for r in repairs:
		if r.asset_id not in asset_map:
			continue

		asset_info = asset_map[r.asset_id]

		# Format issue description
		desc_parts = []
		if r.description:
			desc_parts.append(r.description)
		if r.actions_performed:
			desc_parts.append(f"Action: {r.actions_performed}")
		issue_desc = " | ".join(desc_parts) if desc_parts else "Under Repair"

		emp_name = f"{asset_info['custodian_name']} ({asset_info['custodian']})" if asset_info.get("custodian_name") else (asset_info.get("custodian") or "-")
		dept = asset_info.get("department") or "-"

		# Normalize repair status
		status = r.repair_status or "Pending"
		if status == "Cancelled":
			status = "Irreparable"

		sent_dt = r.sent_date
		ret_dt = r.return_date if status == "Completed" else None

		records.append({
			"asset_id": r.asset_id,
			"asset_details": asset_info["details"],
			"employee_name": emp_name,
			"employee_id": asset_info.get("custodian"),
			"department": dept,
			"issue_description": issue_desc,
			"sent_for_repair_date": sent_dt,
			"actual_return_date": ret_dt,
			"repair_status": status,
			"company": r.company,
		})
		tracked_keys.add((r.asset_id, str(sent_dt)))

	# 3. Also include Asset Movement entries with reason = 'Repair' if any
	mov_conditions = []
	mov_values = {}
	if filters.get("company"):
		mov_conditions.append("am.company = %(company)s")
		mov_values["company"] = filters.get("company")
	if filters.get("asset"):
		mov_conditions.append("ami.asset = %(asset)s")
		mov_values["asset"] = filters.get("asset")

	mov_cond_str = (" AND " + " AND ".join(mov_conditions)) if mov_conditions else ""

	mov_repairs = frappe.db.sql(f"""
		SELECT
			ami.asset AS asset_id,
			ami.from_employee,
			emp_from.employee_name AS from_emp_name,
			emp_from.department AS from_dept,
			am.custom_return_reason,
			am.custom_return_details,
			DATE(am.transaction_date) AS sent_date,
			am.company
		FROM `tabAsset Movement Item` ami
		INNER JOIN `tabAsset Movement` am ON am.name = ami.parent
		LEFT JOIN `tabEmployee` emp_from ON emp_from.name = ami.from_employee
		WHERE am.docstatus = 1 AND (am.custom_return_reason LIKE '%%Repair%%' OR am.custom_return_details LIKE '%%Repair%%') {mov_cond_str}
	""", mov_values, as_dict=True)

	for m in mov_repairs:
		if m.asset_id not in asset_map:
			continue
		key = (m.asset_id, str(m.sent_date))
		if key in tracked_keys:
			continue

		asset_info = asset_map[m.asset_id]
		emp_name = f"{m.from_emp_name} ({m.from_employee})" if m.from_emp_name else (m.from_employee or "-")
		dept = m.from_dept or asset_info.get("department") or "-"
		desc = m.custom_return_details if m.custom_return_details else "Sent for repair via movement"

		records.append({
			"asset_id": m.asset_id,
			"asset_details": asset_info["details"],
			"employee_name": emp_name,
			"employee_id": m.from_employee,
			"department": dept,
			"issue_description": desc,
			"sent_for_repair_date": m.sent_date,
			"actual_return_date": None,
			"repair_status": "Completed",
			"company": m.company,
		})

	# 4. Apply Filters
	filtered_data = []
	for rec in records:
		if filters.get("from_date") and rec["sent_for_repair_date"] and str(rec["sent_for_repair_date"]) < str(filters.get("from_date")):
			continue
		if filters.get("to_date") and rec["sent_for_repair_date"] and str(rec["sent_for_repair_date"]) > str(filters.get("to_date")):
			continue
		if filters.get("repair_status") and rec["repair_status"] != filters.get("repair_status"):
			continue
		if filters.get("department") and rec["department"] != filters.get("department"):
			continue
		if filters.get("employee") and rec.get("employee_id") != filters.get("employee") and filters.get("employee") not in str(rec.get("employee_name")):
			continue

		filtered_data.append({
			"asset_id": rec["asset_id"],
			"asset_details": rec["asset_details"],
			"employee_name": rec["employee_name"],
			"department": rec["department"],
			"issue_description": rec["issue_description"],
			"sent_for_repair_date": rec["sent_for_repair_date"],
			"actual_return_date": rec["actual_return_date"],
			"repair_status": rec["repair_status"],
		})

	# Sort by sent_for_repair_date DESC
	filtered_data.sort(key=lambda x: str(x["sent_for_repair_date"] or ""), reverse=True)

	return filtered_data