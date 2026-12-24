# Copyright (c) 2026, parag and contributors
# For license information, please see license.txt

import re
import frappe

from frappe import _

from sapl.utils.compat import asset_cost_field
from sapl.utils.asset import add_barcode_column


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
			"label": _("Event Type"),
			"fieldname": "event_type",
			"fieldtype": "Data",
			"width": 130,
		},
		{
			"label": _("Event Date"),
			"fieldname": "event_date",
			"fieldtype": "Date",
			"width": 120,
		},
		{
			"label": _("Employee Name"),
			"fieldname": "employee_name",
			"fieldtype": "Data",
			"width": 200,
		},
		{
			"label": _("Department"),
			"fieldname": "department",
			"fieldtype": "Link",
			"options": "Department",
			"width": 160,
		},
		{
			"label": _("Remarks / Notes"),
			"fieldname": "remarks",
			"fieldtype": "Data",
			"width": 320,
		},
		{
			"label": _("Performed By"),
			"fieldname": "performed_by",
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
	events = []

	# Build base asset filter condition
	asset_cond = ""
	asset_values = {}
	if filters.get("company"):
		asset_cond += " AND a.company = %(company)s"
		asset_values["company"] = filters.get("company")
	if filters.get("asset"):
		asset_cond += " AND a.name = %(asset)s"
		asset_values["asset"] = filters.get("asset")

	# 1. Fetch Assets Map
	assets = frappe.db.sql(f"""
		SELECT
			a.name AS asset_id,
			a.asset_name,
			a.item_code,
			a.item_name,
			a.custom_barcode,
			a.custom_operating_systems_name,
			a.purchase_date,
			a.available_for_use_date,
			a.creation,
			a.disposal_date,
			a.status,
			a.journal_entry_for_scrap,
			a.supplier,
			a.`{asset_cost_field()}` AS gross_purchase_amount,
			a.company,
			a.department,
			a.owner,
			a.modified,
			u.full_name AS creator_name
		FROM `tabAsset` a
		LEFT JOIN `tabUser` u ON u.name = a.owner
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
			"doc": a
		}

	# 2. Purchased / Inception Events
	if not filters.get("event_type") or filters.get("event_type") == "Purchased":
		for a in assets:
			purchase_dt = a.purchase_date or a.available_for_use_date or (a.creation.date() if a.creation else None)
			if purchase_dt:
				notes = []
				notes.append("Asset Procured & Registered")
				if a.supplier:
					notes.append(f"Supplier: {a.supplier}")
				if a.gross_purchase_amount:
					notes.append(f"Amount: {a.gross_purchase_amount}")

				events.append({
					"asset_id": a.asset_id,
					"asset_details": asset_map[a.asset_id]["details"],
					"event_type": "Purchased",
					"event_date": purchase_dt,
					"employee_name": "-",
					"department": a.department or "-",
					"remarks": " | ".join(notes),
					"performed_by": a.creator_name or a.owner or "-",
					"company": a.company,
					"employee_id": None,
				})

	# 3. Movement Events (Assigned / Transferred / Returned)
	mov_conditions = []
	mov_values = {}
	if filters.get("company"):
		mov_conditions.append("am.company = %(company)s")
		mov_values["company"] = filters.get("company")
	if filters.get("asset"):
		mov_conditions.append("ami.asset = %(asset)s")
		mov_values["asset"] = filters.get("asset")

	mov_cond_str = (" AND " + " AND ".join(mov_conditions)) if mov_conditions else ""

	movements = frappe.db.sql(f"""
		SELECT
			ami.asset AS asset_id,
			ami.from_employee,
			emp_from.employee_name AS from_emp_name,
			emp_from.department AS from_department,
			ami.to_employee,
			emp_to.employee_name AS to_emp_name,
			emp_to.department AS to_department,
			ami.source_location,
			ami.target_location,
			am.purpose,
			am.custom_return_reason,
			am.custom_return_details,
			DATE(am.transaction_date) AS event_date,
			am.company,
			am.owner,
			am.modified_by,
			COALESCE(u.full_name, am.modified_by, am.owner) AS performed_by
		FROM `tabAsset Movement Item` ami
		INNER JOIN `tabAsset Movement` am ON am.name = ami.parent
		LEFT JOIN `tabEmployee` emp_from ON emp_from.name = ami.from_employee
		LEFT JOIN `tabEmployee` emp_to ON emp_to.name = ami.to_employee
		LEFT JOIN `tabUser` u ON u.name = COALESCE(am.modified_by, am.owner)
		WHERE am.docstatus = 1 {mov_cond_str}
		ORDER BY am.transaction_date ASC, ami.idx ASC
	""", mov_values, as_dict=True)

	for m in movements:
		if m.asset_id not in asset_map:
			continue

		details = asset_map[m.asset_id]["details"]

		# Determine event type
		if m.purpose == "Receipt" or (m.from_employee and not m.to_employee):
			ev_type = "Returned"
			emp_str = f"{m.from_emp_name} ({m.from_employee})" if m.from_emp_name else (m.from_employee or "-")
			dept_str = m.from_department or "-"
			emp_id = m.from_employee
			rem = "Asset Returned"
			if m.custom_return_reason:
				rem += f" | Reason: {m.custom_return_reason}"
			if m.custom_return_details:
				rem += f" ({m.custom_return_details})"
			if m.target_location:
				rem += f" | To Location: {m.target_location}"

		elif m.purpose in ("Transfer", "Transfer and Issue") or (m.from_employee and m.to_employee):
			ev_type = "Transferred"
			emp_str = f"{m.to_emp_name} ({m.to_employee})" if m.to_emp_name else (m.to_employee or "-")
			dept_str = m.to_department or "-"
			emp_id = m.to_employee
			from_str = f"{m.from_emp_name} ({m.from_employee})" if m.from_emp_name else (m.from_employee or "Stock")
			to_str = f"{m.to_emp_name} ({m.to_employee})" if m.to_emp_name else (m.to_employee or "Stock")
			rem = f"Transferred from {from_str} to {to_str}"
			if m.custom_return_reason:
				rem += f" | Reason: {m.custom_return_reason}"
			if m.custom_return_details:
				rem += f" ({m.custom_return_details})"
			if m.target_location:
				rem += f" | Location: {m.target_location}"

		else:
			ev_type = "Assigned"
			emp_str = f"{m.to_emp_name} ({m.to_employee})" if m.to_emp_name else (m.to_employee or "-")
			dept_str = m.to_department or "-"
			emp_id = m.to_employee
			rem = f"Issued to {emp_str}"
			if m.target_location:
				rem += f" at {m.target_location}"
			if m.custom_return_details:
				rem += f" ({m.custom_return_details})"

		events.append({
			"asset_id": m.asset_id,
			"asset_details": details,
			"event_type": ev_type,
			"event_date": m.event_date,
			"employee_name": emp_str,
			"department": dept_str,
			"remarks": rem,
			"performed_by": m.performed_by or "-",
			"company": m.company,
			"employee_id": emp_id,
		})

	# 4. Repair Events
	rep_conditions = []
	rep_values = {}
	if filters.get("company"):
		rep_conditions.append("ar.company = %(company)s")
		rep_values["company"] = filters.get("company")
	if filters.get("asset"):
		rep_conditions.append("ar.asset = %(asset)s")
		rep_values["asset"] = filters.get("asset")

	rep_cond_str = (" AND " + " AND ".join(rep_conditions)) if rep_conditions else ""

	repairs = frappe.db.sql(f"""
		SELECT
			ar.asset AS asset_id,
			ar.repair_status,
			ar.description,
			ar.actions_performed,
			ar.total_repair_cost,
			COALESCE(DATE(ar.completion_date), DATE(ar.failure_date), DATE(ar.creation)) AS event_date,
			ar.company,
			COALESCE(u.full_name, ar.modified_by, ar.owner) AS performed_by
		FROM `tabAsset Repair` ar
		LEFT JOIN `tabUser` u ON u.name = COALESCE(ar.modified_by, ar.owner)
		WHERE ar.docstatus = 1 {rep_cond_str}
		ORDER BY ar.creation ASC
	""", rep_values, as_dict=True)

	for r in repairs:
		if r.asset_id not in asset_map:
			continue

		details = asset_map[r.asset_id]["details"]
		notes = [f"Repair Status: {r.repair_status or 'Completed'}"]
		if r.description:
			notes.append(f"Issue: {r.description}")
		if r.actions_performed:
			notes.append(f"Action: {r.actions_performed}")
		if r.total_repair_cost:
			notes.append(f"Cost: {r.total_repair_cost}")

		events.append({
			"asset_id": r.asset_id,
			"asset_details": details,
			"event_type": "Repaired",
			"event_date": r.event_date,
			"employee_name": "-",
			"department": asset_map[r.asset_id]["doc"].department or "-",
			"remarks": " | ".join(notes),
			"performed_by": r.performed_by or "-",
			"company": r.company,
			"employee_id": None,
		})

	# 5. Scrapped / Decommissioned Events
	for a in assets:
		if a.status in ("Scrapped", "Sold", "Out of Order", "Disposed") or a.disposal_date or a.journal_entry_for_scrap:
			disposal_dt = a.disposal_date or (a.modified.date() if a.modified else None)
			if disposal_dt:
				scrap_notes = [f"Status: {a.status}"]
				if a.journal_entry_for_scrap:
					scrap_notes.append(f"Scrap JV: {a.journal_entry_for_scrap}")

				events.append({
					"asset_id": a.asset_id,
					"asset_details": asset_map[a.asset_id]["details"],
					"event_type": "Scrapped",
					"event_date": disposal_dt,
					"employee_name": "-",
					"department": a.department or "-",
					"remarks": " | ".join(scrap_notes),
					"performed_by": a.creator_name or a.owner or "-",
					"company": a.company,
					"employee_id": None,
				})

	# 6. Apply Filters (Date Range, Event Type, Employee, Department)
	filtered_events = []
	for ev in events:
		if filters.get("from_date") and str(ev["event_date"]) < str(filters.get("from_date")):
			continue
		if filters.get("to_date") and str(ev["event_date"]) > str(filters.get("to_date")):
			continue
		if filters.get("event_type") and ev["event_type"] != filters.get("event_type"):
			continue
		if filters.get("employee") and ev.get("employee_id") != filters.get("employee") and filters.get("employee") not in str(ev.get("employee_name")):
			continue
		if filters.get("department") and ev.get("department") != filters.get("department"):
			continue

		filtered_events.append({
			"asset_id": ev["asset_id"],
			"asset_details": ev["asset_details"],
			"event_type": ev["event_type"],
			"event_date": ev["event_date"],
			"employee_name": ev["employee_name"],
			"department": ev["department"],
			"remarks": ev["remarks"],
			"performed_by": ev["performed_by"],
		})

	# Sort chronologically by event_date descending, then asset_id
	filtered_events.sort(key=lambda x: (str(x["event_date"]), str(x["asset_id"])), reverse=True)

	return filtered_events