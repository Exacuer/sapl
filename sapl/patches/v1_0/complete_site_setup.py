"""Finish the set-up on sites where it stopped half way.

`install-app` marks every patch as done before `after_install` runs, so when that hook
failed the site kept the app's code without its workflows, fields and data backfills.
`run_setup_patches` cannot tell such a site from a finished one by a single workflow.
"""

import frappe

from sapl.patches import backfill_asset_purchase_date, sync_asset_employee_name
from sapl.setup.install import run_setup_patches

WORKFLOWS = {
	"Asset Repair Workflow": "Asset Repair",
	"Asset Request Workflow": "Asset Request",
	"Asset Disposal Workflow": "Asset Disposal Request",
}
REQUIRED_FIELDS = ("Asset-custom_vendor_name", "Asset-custom_software_section")


def execute():
	# A Custom Field can exist without its column; saving the Workflow would not add it then
	for doctype in WORKFLOWS.values():
		frappe.db.updatedb(doctype)

	if not is_setup_complete():
		run_setup_patches()

	# Purchase Date is mandatory, so assets without one cannot be updated from the form
	backfill_asset_purchase_date.execute()
	sync_asset_employee_name.execute()


def is_setup_complete():
	return (
		all(frappe.db.exists("Workflow", name) for name in WORKFLOWS)
		and all(frappe.db.has_column(doctype, "workflow_state") for doctype in WORKFLOWS.values())
		and all(frappe.db.exists("Custom Field", name) for name in REQUIRED_FIELDS)
	)
