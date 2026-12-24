"""Form layout helpers for customised standard doctypes."""

import json

import frappe


def move_fields(doctype, moves):
	"""Place each field right after another one. The form follows the doctype's
	field_order property setter when there is one (Customize Form saves it), and the
	custom field's insert_after otherwise, so both are updated."""
	frappe.clear_cache(doctype=doctype)
	# The current form order, complete (a saved field_order can miss fields added later)
	order = [df.fieldname for df in frappe.get_meta(doctype).fields]
	moves = [(f, after) for f, after in moves if f in order and after in order]

	setter = frappe.db.get_value("Property Setter", {"doc_type": doctype, "property": "field_order"})
	if setter:
		for fieldname, after in moves:
			order.remove(fieldname)
			order.insert(order.index(after) + 1, fieldname)
		frappe.db.set_value("Property Setter", setter, "value", json.dumps(order))

	for fieldname, after in moves:
		custom_field = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": fieldname})
		if custom_field:
			frappe.db.set_value("Custom Field", custom_field, "insert_after", after)
