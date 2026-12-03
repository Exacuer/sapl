"""Rebuild the Assets workspace so its Reports card lists every asset and IT inventory report."""

import frappe


def execute():
	for report in ("asset_request_report", "asset_disposal_report", "it_renewal_report",
				   "aws_server_inventory_report", "software_installation_report",
				   "rented_and_client_laptop_report"):
		frappe.reload_doc("sapl_hr", "report", report)

	from sapl.patches.asset_management_workspace import make_workspace

	make_workspace()
