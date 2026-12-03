import frappe
from frappe import _
from frappe.utils import now_datetime

from sapl.doc_events.asset_repair import OPEN_STATES

# Roles that can report a repair for any asset (everyone else only for assets they hold)
IT_ROLES = {"System Manager", "HR Manager", "Infra Team"}


def _is_it_user():
	return bool(IT_ROLES & set(frappe.get_roles()))


def _session_employee():
	return frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, "name")


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def asset_query(doctype, txt, searchfield, start, page_len, filters):
	"""Assets the current user may report a repair for."""
	conditions = {"docstatus": 1, "status": ["not in", ("Scrapped", "Sold")]}
	if not _is_it_user():
		employee = _session_employee()
		if not employee:
			return []
		conditions["custodian"] = employee

	or_filters = None
	if txt:
		or_filters = {
			"name": ["like", f"%{txt}%"],
			"asset_name": ["like", f"%{txt}%"],
			"custom_barcode_no": ["like", f"%{txt}%"],
		}

	return frappe.get_all(
		"Asset",
		filters=conditions,
		or_filters=or_filters,
		fields=["name", "asset_name", "custom_barcode_no"],
		start=start,
		page_length=page_len,
		order_by="asset_name",
		as_list=True,
		ignore_permissions=True,
	)


@frappe.whitelist()
def report_repair(asset, description, repair_type=None, priority="Medium"):
	"""Create an Asset Repair in the 'Reported' state.

	Employees can report only assets assigned to them; IT / HR can report any asset.
	"""
	asset_doc = frappe.db.get_value(
		"Asset", asset, ["name", "company", "custodian", "docstatus", "status"], as_dict=True
	)
	if not asset_doc or asset_doc.docstatus != 1:
		frappe.throw(_("Asset {0} not found or not submitted").format(asset))

	if not _is_it_user() and asset_doc.custodian != _session_employee():
		frappe.throw(_("You can only report repairs for assets assigned to you."), frappe.PermissionError)

	repair = frappe.new_doc("Asset Repair")
	repair.update(
		{
			"asset": asset,
			"company": asset_doc.company,
			"failure_date": now_datetime(),
			"description": description,
			"custom_repair_type": repair_type,
			"custom_priority": priority or "Medium",
			"custom_reported_by": _session_employee(),
		}
	)
	# Employees only have read access to their own repairs; the checks above guard who can create
	repair.insert(ignore_permissions=True)
	return repair.name


@frappe.whitelist()
def get_open_repair(asset):
	frappe.has_permission("Asset", "read", asset, throw=True)
	return frappe.db.get_value(
		"Asset Repair",
		{"asset": asset, "docstatus": 0, "workflow_state": ["in", OPEN_STATES]},
		["name", "workflow_state", "failure_date", "custom_vendor", "custom_expected_return_date"],
		as_dict=True,
	)
