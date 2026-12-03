import frappe


def execute():
	# Employee name was only updated for "Transfer and Issue" movements
	frappe.db.sql(
		"""
		UPDATE `tabAsset` a
		LEFT JOIN `tabEmployee` e ON e.name = a.custodian
		SET a.custom_employee_name = e.employee_name
		WHERE IFNULL(a.custom_employee_name, '') != IFNULL(e.employee_name, '')
		"""
	)
