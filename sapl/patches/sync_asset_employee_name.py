import frappe
from frappe.utils.fixtures import sync_fixtures


def execute():
	# Fixtures are synced only after patches, so the column may not exist yet on migrate
	if not frappe.db.has_column("Asset", "custom_employee_name"):
		sync_fixtures("sapl")

	# Employee name was only updated for "Transfer and Issue" movements
	frappe.db.sql(
		"""
		UPDATE `tabAsset` a
		LEFT JOIN `tabEmployee` e ON e.name = a.custodian
		SET a.custom_employee_name = e.employee_name
		WHERE IFNULL(a.custom_employee_name, '') != IFNULL(e.employee_name, '')
		"""
	)
