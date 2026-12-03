import frappe
from frappe import _

from erpnext.assets.doctype.asset_movement.asset_movement import AssetMovement

RETURN_TO_COMPANY = "Return to Company"


class CustomAssetMovement(AssetMovement):
	def validate_asset(self, d):
		if self.purpose == RETURN_TO_COMPANY:
			status = frappe.db.get_value("Asset", d.asset, "status")
			if status in ("Draft", "Scrapped", "Sold"):
				frappe.throw(_("{0} asset cannot be returned to company").format(status))

		super().validate_asset(d)

	def validate_movement(self, d):
		if self.purpose == RETURN_TO_COMPANY:
			self.validate_return_to_company(d)
			return

		super().validate_movement(d)

	def validate_return_to_company(self, d):
		"""Employee hands the asset back to the company.

		The asset may stay at the same location; the custodian is cleared
		on submit because no To Employee is set.
		"""
		current_location, current_custodian = frappe.db.get_value(
			"Asset", d.asset, ["location", "custodian"]
		)

		if d.source_location:
			if current_location != d.source_location:
				frappe.throw(
					_("Asset {0} does not belong to the location {1}").format(d.asset, d.source_location)
				)
		else:
			d.source_location = current_location

		if not d.target_location:
			d.target_location = current_location

		if d.from_employee:
			if current_custodian != d.from_employee:
				frappe.throw(
					_("Asset {0} does not belong to the custodian {1}").format(d.asset, d.from_employee)
				)
		else:
			d.from_employee = current_custodian

		d.to_employee = None
