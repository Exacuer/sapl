import frappe


def execute():
	# core changes from Data to Int; keep the number from values like "4 vCPU"
	if not frappe.db.table_exists("SAPL AWS Server Inventory"):
		return

	frappe.db.sql(
		"""
		UPDATE `tabSAPL AWS Server Inventory`
		SET core = COALESCE(REGEXP_SUBSTR(core, '[0-9]+'), '0')
		WHERE core IS NULL OR core NOT REGEXP '^[0-9]+$'
		"""
	)
