import frappe

from sapl.doc_events.asset_movement import set_asset_spare_status


def execute():
	"""Scrapped / sold assets kept the Spare flag; recompute it for every flagged asset."""
	for asset in frappe.get_all("Asset", filters={"custom_is_spare_asset": 1, "docstatus": 1}, pluck="name"):
		set_asset_spare_status(asset)
