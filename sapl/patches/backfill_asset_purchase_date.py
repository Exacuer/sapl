import frappe


def execute():
	# Imported (existing) assets were created before Purchase Date became mandatory,
	# so they can't be updated from the form. Default it to the Available For Use Date.
	frappe.db.sql(
		"""
		update `tabAsset`
		set purchase_date = available_for_use_date
		where purchase_date is null and available_for_use_date is not null
		"""
	)
