"""Asset Request without the ERPNext purchase module: no Purchase Order / Mark Ordered /
Fulfil from Stock; the purchase details are typed on the Asset itself."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from sapl.patches.asset_lifecycle_workflows import build_asset_request_workflow

# Typed purchase details on Asset, in the Purchase Details section
ASSET_PURCHASE_FIELDS = [
	{
		"fieldname": "custom_vendor_name",
		"label": "Vendor / Supplier Name",
		"fieldtype": "Data",
		"insert_after": "purchase_invoice_item",
	},
	{
		"fieldname": "custom_purchase_order_no",
		"label": "Purchase Order No.",
		"fieldtype": "Data",
		"insert_after": "custom_vendor_name",
	},
	{
		"fieldname": "custom_invoice_no",
		"label": "Invoice / Bill No.",
		"fieldtype": "Data",
		"insert_after": "custom_purchase_order_no",
	},
	{
		"fieldname": "custom_invoice_date",
		"label": "Invoice / Bill Date",
		"fieldtype": "Date",
		"insert_after": "custom_invoice_no",
	},
]


def execute():
	build_asset_request_workflow()
	create_custom_fields({"Asset": ASSET_PURCHASE_FIELDS}, update=True)
	# ERPNext's Purchase Receipt / Purchase Invoice links: shown only on assets that already have one
	for fieldname in ("purchase_receipt", "purchase_invoice"):
		make_property_setter(
			"Asset", fieldname, "depends_on", f"eval:doc.{fieldname}", "Data", validate_fields_for_doctype=False
		)
	frappe.clear_cache(doctype="Asset")
