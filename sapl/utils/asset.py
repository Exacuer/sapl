import re

import frappe
from frappe import _


def clean_barcode(val):
	"""Plain barcode text from a Barcode field value (which may be stored as SVG)."""
	if not val:
		return ""
	val_str = str(val).strip()
	match = re.search(r'data-barcode-value=["\']([^"\']+)["\']', val_str)
	if match:
		return match.group(1).strip()
	text_match = re.search(r"<text[^>]*>([^<]+)</text>", val_str)
	if text_match:
		return text_match.group(1).strip()
	clean = re.sub(r"<[^>]+>", "", val_str).strip()
	return clean or val_str


def add_barcode_column(columns, data, asset_key="asset_id", after=None):
	"""Insert a Barcode No column (after `after`, else after the asset column) and fill it per row."""
	anchor = after or asset_key
	idx = next((i + 1 for i, c in enumerate(columns) if c.get("fieldname") == anchor), 1)
	columns.insert(idx, {"label": _("Barcode No"), "fieldname": "barcode_no", "fieldtype": "Data", "width": 150})

	assets = list({row.get(asset_key) for row in data if row.get(asset_key)})
	barcodes = dict(
		frappe.get_all("Asset", filters={"name": ["in", assets]}, fields=["name", "custom_barcode_no"], as_list=True)
	) if assets else {}
	for row in data:
		row["barcode_no"] = barcodes.get(row.get(asset_key)) or ""
	return columns, data
