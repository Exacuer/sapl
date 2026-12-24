import frappe
from frappe import _
from frappe.utils import getdate


ITEM_HARDWARE_FIELDS = (
	"custom_ram",
	"custom_storage_capacity",
	"custom_windows_license",
	"custom_other_hardware_specs",
)


def fill_from_item(doc, method=None):
	"""Copy hardware configuration and Purchase Date from the Item master into empty Asset fields.

	Runs server-side so Assets created from a Purchase Receipt, Data Import or the API get the
	values too, not only Assets created through the form.
	"""
	if not doc.item_code:
		return

	item = frappe.db.get_value(
		"Item", doc.item_code, ["custom_purchase_date", *ITEM_HARDWARE_FIELDS], as_dict=True
	)
	if not item:
		return

	if not doc.purchase_date and item.custom_purchase_date:
		doc.purchase_date = item.custom_purchase_date

	for fieldname in ITEM_HARDWARE_FIELDS:
		if not doc.get(fieldname) and item.get(fieldname):
			doc.set(fieldname, item.get(fieldname))


def default_purchase_date(doc, method=None):
	"""Data Import rows often lack Purchase Date (mandatory); fall back to Available For Use Date."""
	if not doc.purchase_date and doc.available_for_use_date:
		doc.purchase_date = doc.available_for_use_date


def validate_purchase_date(doc, method=None):
	"""Purchase Date is editable after submit; keep ERPNext's date ordering rule."""
	if not doc.purchase_date:
		frappe.throw(_("Purchase Date is mandatory"))

	if doc.available_for_use_date and getdate(doc.available_for_use_date) < getdate(doc.purchase_date):
		frappe.throw(_("Available-for-use Date should be after purchase date"))


def set_barcode_no(doc, method=None):
	"""Keep a plain-text copy of the Barcode for list views, filters and reports."""
	from sapl.utils.asset import clean_barcode

	doc.custom_barcode_no = clean_barcode(doc.get("custom_barcode")) or None


def link_asset_request(doc, method=None):
	"""Asset created from an Asset Request (Create > Asset): record it on the request."""
	if not doc.get("custom_asset_request"):
		return
	current = frappe.db.get_value("Asset Request", doc.custom_asset_request, "asset")
	if not current:
		frappe.db.set_value("Asset Request", doc.custom_asset_request, "asset", doc.name)


def sync_spare_flag(doc, method=None):
	"""Scrapping, selling or restoring an asset changes its status through `db_set`, which runs
	`on_change` but no movement hook, so recompute the Spare flag here."""
	if doc.docstatus != 1:
		return
	disposed = doc.status in ("Scrapped", "Sold")
	if (disposed and doc.custom_is_spare_asset) or doc.has_value_changed("status"):
		from sapl.doc_events.asset_movement import set_asset_spare_status

		set_asset_spare_status(doc.name)
