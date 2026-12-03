"""Default Asset Lifecycle Templates (one per process) and the workspace link.

The defaults only add process steps; the checks already built into each process
(vendor before ordering, data backup before sending to a vendor, disposal checklist, ...)
stay in code. Existing templates are never overwritten, so edits made by users survive.
"""

import frappe

# activity, stage, role, mandatory, due in days, attachment required, instructions
DEFAULT_TEMPLATES = {
	"Purchase - Standard": (
		"Purchase",
		[
			("Confirm need and budget with department head", "Requested", "HR Manager", 1, 1, 0,
			 "Check the request type, specification and estimated cost before approving."),
			("Check spare stock before buying", "Approved", "Infra Team", 1, 1, 0,
			 "If a spare asset fits, use Fulfil from Stock instead of ordering."),
			("Collect vendor quotation", "Approved", "Infra Team", 0, 2, 0,
			 "Attach the quotation on the request when ordering from a vendor."),
			("Follow up delivery with vendor", "Ordered", "Infra Team", 0, 5, 0, ""),
			("Tag barcode and record serial number", "Received", "Infra Team", 1, 1, 0, ""),
			("Install OS, software and licenses", "Received", "Infra Team", 1, 2, 0, ""),
			("Issue to employee and collect acknowledgement", "Received", "Infra Team", 1, 2, 0,
			 "Use Create > Issue to Employee so the Asset Movement is recorded."),
		],
	),
	"Repair - Standard": (
		"Repair",
		[
			("Diagnose the issue", "Reported", "Infra Team", 1, 1, 0,
			 "Record the fault and whether it is under warranty."),
			("Arrange a standby asset if the employee needs one", "Approved", "Infra Team", 0, 1, 0, ""),
			("Get vendor estimate and expected return date", "Sent to Vendor", "Infra Team", 1, 2, 0, ""),
			("Record work done and parts replaced", "Under Repair", "Infra Team", 0, 3, 0, ""),
			("Hand the asset back to the employee", "Repaired", "Infra Team", 1, 1, 0,
			 "Tick Returned to Employee on the repair and collect any standby asset."),
		],
	),
	"Disposal - Standard": (
		"Disposal",
		[
			("Verify book value and depreciation", "Requested", "Accounts User", 1, 2, 0, ""),
			("Confirm no open repair or pending warranty claim", "Requested", "Infra Team", 0, 1, 0, ""),
			("Get disposal certificate or buyer receipt", "Approved", "Infra Team", 0, 5, 0,
			 "Attach it on the disposal request (Disposal Certificate)."),
			("Update asset register and insurance", "Disposed", "Accounts User", 0, 3, 0, ""),
		],
	),
}


def execute():
	frappe.reload_doc("sapl_hr", "doctype", "asset_lifecycle_activity")
	frappe.reload_doc("sapl_hr", "doctype", "asset_lifecycle_template")

	for title, (process_type, activities) in DEFAULT_TEMPLATES.items():
		if frappe.db.exists("Asset Lifecycle Template", title):
			continue
		doc = frappe.new_doc("Asset Lifecycle Template")
		# No company: new_doc fills it from the user's default company, which would
		# hide the template from every other company's documents
		doc.update({"title": title, "process_type": process_type, "is_default": 1, "company": None})
		for name, stage, role, mandatory, due, attach, instructions in activities:
			if not frappe.db.exists("Role", role):
				role = "HR Manager"
			doc.append(
				"activities",
				{
					"activity_name": name,
					"stage": stage,
					"role": role,
					"mandatory": mandatory,
					"due_in_days": due,
					"attachment_required": attach,
					"description": instructions,
				},
			)
		doc.insert(ignore_permissions=True)

	from sapl.patches.asset_management_workspace import make_workspace

	make_workspace()
