import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.utils.fixtures import sync_fixtures

from sapl.doc_events.asset_movement import set_asset_spare_status


def execute():
	# Custom fields are synced after patches; create them now so the columns exist
	sync_fixtures("sapl")
	frappe.reload_doc("sapl_hr", "doctype", "return_reason")

	# Employee Exit returns put the asset back in the spare pool
	if frappe.db.exists("Return Reason", "Employee Exit"):
		frappe.db.set_value("Return Reason", "Employee Exit", "mark_as_spare", 1)

	# Show the item name as the first (title) column of the Asset Movement list
	make_property_setter(
		"Asset Movement", None, "title_field", "custom_item_name", "Data", for_doctype=True
	)

	# Backfill item names on existing movements
	frappe.db.sql(
		"""
		UPDATE `tabAsset Movement` am
		SET am.custom_item_name = (
			SELECT LEFT(GROUP_CONCAT(DISTINCT COALESCE(NULLIF(a.item_name, ''), ami.asset_name)
				ORDER BY ami.idx SEPARATOR ', '), 140)
			FROM `tabAsset Movement Item` ami
			LEFT JOIN `tabAsset` a ON a.name = ami.asset
			WHERE ami.parent = am.name
		)
		"""
	)

	# Recompute the Spare flag for every asset from its movement history
	for asset in frappe.get_all("Asset", pluck="name"):
		set_asset_spare_status(asset)
