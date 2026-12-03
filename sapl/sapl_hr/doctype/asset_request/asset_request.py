# Copyright (c) 2026, parag and contributors
# For license information, please see license.txt
"""Asset purchase / procurement request.

Workflow (sapl.patches.asset_lifecycle_workflows):
	Requested -> Approved | Rejected
	Approved  -> Ordered (purchase) | Received (fulfilled from spare stock)
	Ordered   -> Received (submits)
	Rejected  -> Requested (reopen)
	Received  -> Cancelled
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import today

from sapl.utils_workflow import (
	employee_user,
	is_it_user,
	notify,
	require,
	session_employee,
	users_with_role,
)

HARDWARE_FIELDS = ("ram", "storage_capacity", "windows_license", "other_hardware_specs")

MESSAGES = {
	"Approved": _("Your asset request {0} was approved"),
	"Rejected": _("Your asset request {0} was rejected"),
	"Ordered": _("The asset for your request {0} has been ordered"),
	"Received": _("The asset for your request {0} is ready: {1}"),
}


class AssetRequest(Document):
	def before_validate(self):
		if not self.requested_by:
			self.requested_by = session_employee()
		if self.requested_by and not self.employee_name:
			self.employee_name, self.department = frappe.db.get_value(
				"Employee", self.requested_by, ["employee_name", "department"]
			)
		if not self.company:
			self.company = frappe.defaults.get_user_default("Company") or frappe.db.get_value("Company", {})
		self.fill_configuration_from_item()

	def validate(self):
		self.validate_requester()
		self.validate_item()
		self.validate_state()

	def fill_configuration_from_item(self):
		if not self.item_code:
			return
		item = frappe.db.get_value(
			"Item", self.item_code, [f"custom_{f}" for f in HARDWARE_FIELDS], as_dict=True
		) or {}
		for field in HARDWARE_FIELDS:
			if not self.get(field) and item.get(f"custom_{field}"):
				self.set(field, item.get(f"custom_{field}"))

	def validate_requester(self):
		if is_it_user():
			return
		if self.requested_by != session_employee():
			frappe.throw(_("You can only raise asset requests for yourself."), frappe.PermissionError)

	def validate_item(self):
		if not self.item_code:
			return
		is_fixed_asset, category = frappe.db.get_value(
			"Item", self.item_code, ["is_fixed_asset", "asset_category"]
		)
		if not is_fixed_asset:
			frappe.throw(_("Item {0} is not a fixed-asset item").format(frappe.bold(self.item_code)))
		if category and category != self.asset_category:
			frappe.throw(
				_("Item {0} belongs to Asset Category {1}, not {2}").format(
					frappe.bold(self.item_code), frappe.bold(category), frappe.bold(self.asset_category)
				)
			)

	def validate_state(self):
		state = self.workflow_state
		if state == "Ordered":
			require(self, state, [] if self.preferred_vendor or self.purchase_order else [_("Vendor")])
		if state == "Received":
			missing = []
			if not self.item_code:
				missing.append(_("Item"))
			if not self.asset:
				missing.append(_("Asset Issued"))
			require(self, state, missing)
		if self.asset:
			asset_item, docstatus = frappe.db.get_value("Asset", self.asset, ["item_code", "docstatus"])
			if docstatus == 2:
				frappe.throw(_("Asset {0} is cancelled").format(self.asset))
			if self.item_code and asset_item != self.item_code:
				frappe.msgprint(
					_("Note: Asset {0} is item {1}, the request was for {2}").format(
						self.asset, asset_item, self.item_code
					),
					indicator="orange",
					alert=True,
				)

	def after_insert(self):
		notify(
			self,
			users_with_role("HR Manager"),
			_("New asset request {0} from {1} ({2}) needs approval").format(
				self.name, self.employee_name, self.asset_category
			),
		)

	def on_update(self):
		# Frappe v15 also runs on_update on submit, so this covers "Received"
		if not self.has_value_changed("workflow_state"):
			return
		template = MESSAGES.get(self.workflow_state)
		if template:
			notify(
				self,
				[self.owner, employee_user(self.requested_by)],
				template.format(self.name, self.asset_name or self.asset or ""),
			)


@frappe.whitelist()
def create_purchase_order(name):
	"""Draft Purchase Order for an approved request."""
	req = frappe.get_doc("Asset Request", name)
	req.check_permission("write")
	if req.workflow_state not in ("Approved", "Ordered"):
		frappe.throw(_("Approve the request before creating a Purchase Order."))
	if req.purchase_order and frappe.db.get_value("Purchase Order", req.purchase_order, "docstatus") != 2:
		return req.purchase_order
	missing = [label for field, label in (("item_code", _("Item")), ("preferred_vendor", _("Vendor"))) if not req.get(field)]
	require(req, _("Purchase Order"), missing)

	po = frappe.new_doc("Purchase Order")
	po.company = req.company
	po.supplier = req.preferred_vendor
	po.transaction_date = today()
	po.schedule_date = req.required_by or today()
	rate = (req.estimated_cost or 0) / (req.qty or 1)
	po.append(
		"items",
		{
			"item_code": req.item_code,
			"qty": req.qty or 1,
			"rate": rate,
			"schedule_date": req.required_by or today(),
		},
	)
	po.insert()  # respects the user's Purchase Order permissions

	req.db_set("purchase_order", po.name)
	return po.name


@frappe.whitelist()
def issue_asset(name):
	"""Draft Asset Movement that issues the request's asset to the employee."""
	req = frappe.get_doc("Asset Request", name)
	req.check_permission("write")
	if not req.asset:
		frappe.throw(_("Set the Asset Issued first."))
	if req.asset_movement and frappe.db.get_value("Asset Movement", req.asset_movement, "docstatus") != 2:
		return req.asset_movement

	asset = frappe.db.get_value("Asset", req.asset, ["location", "custodian", "company"], as_dict=True)
	if asset.custodian == req.requested_by:
		frappe.throw(_("Asset {0} is already issued to {1}").format(req.asset, req.employee_name))

	movement = frappe.new_doc("Asset Movement")
	movement.company = asset.company
	movement.purpose = "Issue"
	movement.transaction_date = frappe.utils.now_datetime()
	movement.append(
		"assets",
		{
			"asset": req.asset,
			"source_location": asset.location,
			"target_location": asset.location,
			"from_employee": asset.custodian,
			"to_employee": req.requested_by,
		},
	)
	movement.insert()
	req.db_set("asset_movement", movement.name)
	return movement.name
