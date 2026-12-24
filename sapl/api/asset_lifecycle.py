import frappe


@frappe.whitelist()
def get_lifecycle(asset):
	"""Linked documents for the lifecycle panel on the Asset form."""
	frappe.has_permission("Asset", "read", asset, throw=True)
	doc = frappe.db.get_value("Asset", asset, ["custodian", "custom_asset_request"], as_dict=True)

	request_name = doc.custom_asset_request or frappe.db.get_value(
		"Asset Request", {"asset": asset, "docstatus": ["<", 2]}, order_by="creation desc"
	)
	request = (
		frappe.db.get_value("Asset Request", request_name, ["name", "workflow_state"], as_dict=True)
		if request_name
		else None
	)

	issued_on = None
	if doc.custodian:
		issued_on = frappe.db.sql(
			"""
			SELECT am.transaction_date FROM `tabAsset Movement Item` ami
			JOIN `tabAsset Movement` am ON am.name = ami.parent
			WHERE ami.asset = %s AND ami.to_employee = %s AND am.docstatus = 1
			ORDER BY am.transaction_date DESC LIMIT 1
			""",
			(asset, doc.custodian),
		)
		issued_on = issued_on[0][0] if issued_on else None

	repairs_done = frappe.db.count("Asset Repair", {"asset": asset, "docstatus": 1})
	open_repair = frappe.db.get_value(
		"Asset Repair",
		{"asset": asset, "docstatus": 0, "workflow_state": ["!=", "Rejected"]},
		["name", "workflow_state"],
		as_dict=True,
	)
	disposal = frappe.db.get_value(
		"Asset Disposal Request",
		{"asset": asset, "docstatus": ["<", 2], "workflow_state": ["!=", "Rejected"]},
		["name", "workflow_state"],
		as_dict=True,
		order_by="creation desc",
	)
	movements = frappe.db.count(
		"Asset Movement Item", {"asset": asset, "docstatus": 1, "parenttype": "Asset Movement"}
	)
	from sapl.assets.lifecycle_checklist import get_progress

	for doctype, row in (("Asset Request", request), ("Asset Repair", open_repair), ("Asset Disposal Request", disposal)):
		if row:
			done, total = get_progress(doctype, row.name)
			row.checklist = f"{done}/{total}" if total else None

	return {
		"movements": movements,
		"request": request,
		"issued_on": issued_on,
		"repairs": {"total": repairs_done, "open": open_repair},
		"disposal": disposal,
	}
