import json

import frappe
from frappe.utils.fixtures import sync_fixtures

from sapl.utils_asset import clean_barcode


def execute():
	# Custom fields are synced after patches; create them now so the columns exist
	sync_fixtures("sapl")

	# Plain-text barcode on every Asset
	for name, barcode in frappe.get_all("Asset", fields=["name", "custom_barcode"], as_list=True):
		frappe.db.set_value(
			"Asset", name, "custom_barcode_no", clean_barcode(barcode) or None, update_modified=False
		)

	# Barcode(s) on Asset Movements
	frappe.db.sql(
		"""
		UPDATE `tabAsset Movement` am
		SET am.custom_barcode_no = (
			SELECT LEFT(GROUP_CONCAT(DISTINCT a.custom_barcode_no ORDER BY ami.idx SEPARATOR ', '), 140)
			FROM `tabAsset Movement Item` ami
			JOIN `tabAsset` a ON a.name = ami.asset
			WHERE ami.parent = am.name
		)
		"""
	)

	# Barcode on Asset Repairs
	frappe.db.sql(
		"""
		UPDATE `tabAsset Repair` ar
		JOIN `tabAsset` a ON a.name = ar.asset
		SET ar.custom_barcode_no = a.custom_barcode_no
		"""
	)

	# The Asset list uses saved List View Settings, so add the column there too
	if frappe.db.exists("List View Settings", "Asset"):
		settings = frappe.get_doc("List View Settings", "Asset")
		fields = json.loads(settings.fields or "[]")
		if fields and not any(f.get("fieldname") == "custom_barcode_no" for f in fields):
			fields.append({"fieldname": "custom_barcode_no", "label": "Barcode No"})
			settings.fields = json.dumps(fields)
			settings.total_fields = max(int(settings.total_fields or 0), len(fields))
			settings.save(ignore_permissions=True)
