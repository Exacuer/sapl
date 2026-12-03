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
			"width": 150,
		},
		{
			"label": _("Asset Type (Owned / Client / Rental)"),
			"fieldname": "asset_type",
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"label": _("Model & Serial Number"),
			"fieldname": "model_and_serial_number",
			"fieldtype": "Data",
			"width": 240,
		},
		{
			"label": _("Current Assigned Employee"),
			"fieldname": "current_assigned_employee",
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
			"label": _("Asset Status (Active / Repair / Spare / Scrapped)"),
			"fieldname": "asset_status",
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"label": _("Purchase Date"),
			"fieldname": "purchase_date",
			"fieldtype": "Date",
			"width": 120,
		},
		{
			"label": _("Warranty Expiry Date"),
			"fieldname": "warranty_expiry_date",
			"fieldtype": "Date",
			"width": 140,
		},
		{
			"label": _("MS Office License Key"),
			"fieldname": "ms_office_license_key",
			"fieldtype": "Data",
			"width": 180,
		},
		{
			"label": _("Installed Software"),
			"fieldname": "installed_software",
			"fieldtype": "Data",
			"width": 220,
		},
		{
			"label": _("Purchase Bill Attachment"),
			"fieldname": "purchase_bill_attachment",
			"fieldtype": "Data",
			"width": 200,
		},
		{
			"label": _("Last Transfer Date"),
			"fieldname": "last_transfer_date",
			"fieldtype": "Date",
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


def get_data(filters):
	filters = filters or {}

	# 1. Fetch Software Records Map
	softwares = frappe.db.sql("""
		SELECT parent, software_name, pass_key, license_no
		FROM `tabSoftware`
		ORDER BY idx ASC
	""", as_dict=True)

	software_map = {}
	for s in softwares:
		if s.parent not in software_map:
			software_map[s.parent] = {"items": [], "ms_office_key": None}
		name = s.software_name or ""
		key = s.license_no or s.pass_key or ""
		display = f"{name} ({key})" if (name and key) else (name or key)
		if display:
			software_map[s.parent]["items"].append(display)

		if any(k in name.lower() for k in ["office", "ms office", "microsoft", "msoffice"]) and key:
			software_map[s.parent]["ms_office_key"] = key
		elif not software_map[s.parent]["ms_office_key"] and key:
			software_map[s.parent]["ms_office_key"] = key

	# 2. Fetch Last Movement Transfer Date Map
	transfers = frappe.db.sql("""
		SELECT ami.asset, MAX(DATE(am.transaction_date)) AS last_transfer_date
		FROM `tabAsset Movement Item` ami
		INNER JOIN `tabAsset Movement` am ON am.name = ami.parent
		WHERE am.docstatus = 1
		GROUP BY ami.asset
	""", as_dict=True)
	transfer_map = {t.asset: t.last_transfer_date for t in transfers}

	# 3. Fetch File Attachments Map
	files = frappe.db.sql("""
		SELECT attached_to_name, file_name, file_url
		FROM `tabFile`
		WHERE attached_to_doctype = 'Asset'
	""", as_dict=True)
	file_map = {}
	for f in files:
		if f.attached_to_name not in file_map:
			file_map[f.attached_to_name] = f.file_url or f.file_name

	# 4. Fetch Assets
	conditions = []
	values = {}
	if filters.get("company"):
		conditions.append("a.company = %(company)s")
		values["company"] = filters.get("company")
	if filters.get("asset"):
		conditions.append("a.name = %(asset)s")
		values["asset"] = filters.get("asset")
	if filters.get("asset_category"):
		conditions.append("a.asset_category = %(asset_category)s")
		values["asset_category"] = filters.get("asset_category")

	cond_str = (" AND " + " AND ".join(conditions)) if conditions else ""

	assets = frappe.db.sql(f"""
		SELECT
			a.name AS asset_id,
			a.asset_name,
			a.item_code,
			a.item_name,
			a.asset_category,
			a.asset_owner,
			a.supplier,
			a.customer,
			a.custom_barcode,
			a.custom_operating_systems_name,
			a.custom_is_spare_asset,
			a.custom_warranty_end_date_,
			a.insurance_end_date,
			a.purchase_date,
			a.available_for_use_date,
			a.purchase_invoice,
			a.purchase_receipt,
			a.status,
			a.custodian,
			a.department,
			a.company,
			a.creation,
			emp.employee_name AS custodian_name,
			emp.department AS custodian_dept
		FROM `tabAsset` a
		LEFT JOIN `tabEmployee` emp ON emp.name = a.custodian
		WHERE 1=1 {cond_str}
		ORDER BY a.creation DESC
	""", values, as_dict=True)

	records = []
	for a in assets:
		# Determine Asset Type
		cat = (a.asset_category or "").strip()
		if cat == "Client Laptop" or a.customer or a.asset_owner == "Customer":
			atype = "Client"
		elif cat == "Rented laptops" or a.supplier or a.asset_owner == "Supplier":
			atype = "Rental"
		elif cat == "AWS Servers":
			atype = "AWS Server"
		elif cat == "Laptop" or "Laptop" in cat:
			atype = "Owned"
		else:
			atype = "Owned"

		# Determine Model & Serial Number
		model = a.item_name or a.asset_name or a.item_code or "-"
		barcode = clean_barcode(a.custom_barcode)
		if barcode and barcode != model:
			model_serial = f"{model} | Serial: {barcode}"
		else:
			model_serial = model

		# Current Assigned Employee
		if a.custodian:
			emp_str = f"{a.custodian_name} ({a.custodian})" if a.custodian_name else a.custodian
			dept_str = a.custodian_dept or a.department or "-"
		else:
			emp_str = "-"
			dept_str = a.department or "-"

		# Asset Status (Active / Repair / Spare / Scrapped)
		st = a.status or ""
		if st in ("Scrapped", "Sold", "Disposed"):
			astatus = "Scrapped"
		elif st in ("Out of Order", "In Maintenance"):
			astatus = "Repair"
		elif a.custom_is_spare_asset or not a.custodian:
			astatus = "Spare"
		elif a.custodian:
			astatus = "Active"
		else:
			astatus = "Active"

		# Purchase Date
		pdate = a.purchase_date or a.available_for_use_date or (a.creation.date() if a.creation else None)

		# Warranty Expiry Date
		wdate = a.custom_warranty_end_date_ or a.insurance_end_date or None

		# MS Office License Key & Installed Software
		soft_info = software_map.get(a.asset_id, {"items": [], "ms_office_key": None})
		installed_list = list(soft_info["items"])
		if a.custom_operating_systems_name:
			installed_list.insert(0, f"OS: {a.custom_operating_systems_name}")

		installed_str = ", ".join(installed_list) if installed_list else "-"
		ms_key = soft_info.get("ms_office_key") or "-"

		# Purchase Bill Attachment
		bill_attachment = file_map.get(a.asset_id) or a.purchase_invoice or a.purchase_receipt or "-"

		# Last Transfer Date
		last_transfer = transfer_map.get(a.asset_id)

		records.append({
			"asset_id": a.asset_id,
			"asset_type": atype,
			"model_and_serial_number": model_serial,
			"current_assigned_employee": emp_str,
			"employee_id": a.custodian,
			"department": dept_str,
			"asset_status": astatus,
			"purchase_date": pdate,
			"warranty_expiry_date": wdate,
			"ms_office_license_key": ms_key,
			"installed_software": installed_str,
			"purchase_bill_attachment": bill_attachment,
			"last_transfer_date": last_transfer,
			"category": cat,
		})

	# 5. Apply Filters
	filtered_data = []
	for r in records:
		if filters.get("asset_type"):
			ftype = filters.get("asset_type")
			if ftype == "All other registered assets":
				if r["asset_type"] in ("Client", "Rental", "AWS Server") or r["category"] == "Laptop":
					continue
			elif r["asset_type"] != ftype:
				continue

		if filters.get("department") and r["department"] != filters.get("department"):
			continue
		if filters.get("asset_status") and r["asset_status"] != filters.get("asset_status"):
			continue
		if filters.get("employee") and r.get("employee_id") != filters.get("employee") and filters.get("employee") not in str(r.get("current_assigned_employee")):
			continue

		filtered_data.append({
			"asset_id": r["asset_id"],
			"asset_type": r["asset_type"],
			"model_and_serial_number": r["model_and_serial_number"],
			"current_assigned_employee": r["current_assigned_employee"],
			"department": r["department"],
			"asset_status": r["asset_status"],
			"purchase_date": r["purchase_date"],
			"warranty_expiry_date": r["warranty_expiry_date"],
			"ms_office_license_key": r["ms_office_license_key"],
			"installed_software": r["installed_software"],
			"purchase_bill_attachment": r["purchase_bill_attachment"],
			"last_transfer_date": r["last_transfer_date"],
		})

	return filtered_data