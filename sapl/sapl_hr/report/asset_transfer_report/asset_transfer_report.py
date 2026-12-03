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
			"label": _("Previous Employee Name"),
			"fieldname": "from_employee_name",
			"fieldtype": "Data",
			"width": 180,
		},
		{
			"label": _("Previous Department"),
			"fieldname": "from_department",
			"fieldtype": "Link",
			"options": "Department",
			"width": 160,
		},
		{
			"label": _("Transferred To (Employee)"),
			"fieldname": "to_employee_name",
			"fieldtype": "Data",
			"width": 180,
		},
		{
			"label": _("New Department"),
			"fieldname": "to_department",
			"fieldtype": "Link",
			"options": "Department",
			"width": 160,
		},
		{
			"label": _("Transfer Reason"),
			"fieldname": "transfer_reason",
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"label": _("Transfer Date"),
			"fieldname": "transfer_date",
			"fieldtype": "Date",
			"width": 120,
		},
		{
			"label": _("Authorised By"),
			"fieldname": "authorised_by",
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


def get_data(filters):
	conditions, values = get_conditions(filters)

	query = f"""
		SELECT
			ami.asset AS asset_id,
			a.asset_name,
			a.item_code,
			a.item_name,
			a.custom_barcode,
			a.custom_operating_systems_name,
			ami.from_employee,
			emp_from.employee_name AS from_emp_name,
			emp_from.department AS from_department,
			ami.to_employee,
			emp_to.employee_name AS to_emp_name,
			emp_to.department AS to_department,
			am.purpose,
			am.custom_return_reason,
			am.custom_return_details,
			DATE(am.transaction_date) AS transfer_date,
			am.owner,
			am.modified_by,
			COALESCE(u.full_name, am.modified_by, am.owner) AS authorised_by
		FROM `tabAsset Movement Item` ami
		INNER JOIN `tabAsset Movement` am ON am.name = ami.parent
		LEFT JOIN `tabAsset` a ON a.name = ami.asset
		LEFT JOIN `tabEmployee` emp_from ON emp_from.name = ami.from_employee
		LEFT JOIN `tabEmployee` emp_to ON emp_to.name = ami.to_employee
		LEFT JOIN `tabUser` u ON u.name = COALESCE(am.modified_by, am.owner)
		WHERE am.docstatus = 1 {conditions}
		ORDER BY am.transaction_date DESC, ami.idx ASC
	"""

	records = frappe.db.sql(query, values, as_dict=True)

	data = []
	for r in records:
		# Format Asset / System Details
		details = []
		name_parts = []
		if r.asset_name:
			name_parts.append(r.asset_name)
		if r.item_name and r.item_name != r.asset_name:
			name_parts.append(f"Model: {r.item_name}")
		elif r.item_code and r.item_code != r.asset_name:
			name_parts.append(f"Item: {r.item_code}")

		if name_parts:
			details.append(" - ".join(name_parts))

		barcode_val = clean_barcode(r.custom_barcode)
		if barcode_val:
			details.append(f"Barcode/Serial: {barcode_val}")

		if r.custom_operating_systems_name:
			details.append(f"OS: {r.custom_operating_systems_name}")

		asset_details = " | ".join(details) if details else (r.asset_name or r.item_code or "-")

		# Format Previous Employee
		if r.from_employee:
			from_emp_str = f"{r.from_emp_name} ({r.from_employee})" if r.from_emp_name else r.from_employee
		else:
			from_emp_str = "-"

		# Format New Employee
		if r.to_employee:
			to_emp_str = f"{r.to_emp_name} ({r.to_employee})" if r.to_emp_name else r.to_employee
		else:
			to_emp_str = "-"

		# Format Transfer Reason
		if r.custom_return_reason:
			if r.custom_return_details:
				reason = f"{r.custom_return_reason} ({r.custom_return_details})"
			else:
				reason = r.custom_return_reason
		else:
			reason = r.purpose or "-"

		data.append({
			"asset_id": r.asset_id,
			"asset_details": asset_details,
			"from_employee_name": from_emp_str,
			"from_department": r.from_department or "-",
			"to_employee_name": to_emp_str,
			"to_department": r.to_department or "-",
			"transfer_reason": reason,
			"transfer_date": r.transfer_date,
			"authorised_by": r.authorised_by or "-",
		})

	return data


def get_conditions(filters):
	conditions = []
	values = {}

	if not filters:
		return "", values

	if filters.get("company"):
		conditions.append("am.company = %(company)s")
		values["company"] = filters.get("company")

	if filters.get("from_date"):
		conditions.append("DATE(am.transaction_date) >= %(from_date)s")
		values["from_date"] = filters.get("from_date")

	if filters.get("to_date"):
		conditions.append("DATE(am.transaction_date) <= %(to_date)s")
		values["to_date"] = filters.get("to_date")

	if filters.get("asset"):
		conditions.append("ami.asset = %(asset)s")
		values["asset"] = filters.get("asset")

	if filters.get("from_employee"):
		conditions.append("ami.from_employee = %(from_employee)s")
		values["from_employee"] = filters.get("from_employee")

	if filters.get("to_employee"):
		conditions.append("ami.to_employee = %(to_employee)s")
		values["to_employee"] = filters.get("to_employee")

	if filters.get("purpose"):
		conditions.append("am.purpose = %(purpose)s")
		values["purpose"] = filters.get("purpose")

	condition_str = (" AND " + " AND ".join(conditions)) if conditions else ""
	return condition_str, values