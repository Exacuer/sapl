# Copyright (c) 2026, parag and contributors
# For license information, please see license.txt
"""Asset scrap / disposal request.

Workflow (sapl.patches.asset_lifecycle_workflows):
	Requested -> Approved | Rejected
	Approved  -> Disposed (submits; Scrap / Donate scrap the Asset with a Journal Entry,
	             Sell needs a submitted Sales Invoice)
	Rejected  -> Requested (reopen)
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from sapl.utils.compat import sell_qty_kwarg
from sapl.utils.workflow import employee_user, notify, require, session_employee, users_with_role

OPEN_STATES = ("Requested", "Approved")
FINAL_ASSET_STATUSES = ("Scrapped", "Sold", "Capitalized", "Decapitalized")


class AssetDisposalRequest(Document):
	def before_validate(self):
		if not self.requested_by:
			self.requested_by = session_employee()

	def validate(self):
		self.validate_asset()
		self.validate_single_open_request()
		if self.disposal_type == "Sell" and not self.customer:
			frappe.throw(_("Buyer (Customer) is required to sell an asset"), frappe.MandatoryError)
		if self.workflow_state == "Disposed":
			self.validate_ready_to_dispose()

	def validate_asset(self):
		docstatus, status = frappe.db.get_value("Asset", self.asset, ["docstatus", "status"])
		if docstatus != 1:
			frappe.throw(_("Asset {0} must be submitted").format(self.asset))
		if status in FINAL_ASSET_STATUSES and self.docstatus == 0 and not self.sold_through_own_invoice(status):
			frappe.throw(_("Asset {0} is already {1}").format(frappe.bold(self.asset), status))

	def sold_through_own_invoice(self, status):
		"""Submitting this request's Sales Invoice marks the asset Sold before Mark Disposed."""
		return (
			status == "Sold"
			and self.disposal_type == "Sell"
			and self.sales_invoice
			and frappe.db.get_value("Sales Invoice", self.sales_invoice, "docstatus") == 1
		)

	def validate_single_open_request(self):
		if self.docstatus != 0 or (self.workflow_state or "Requested") not in OPEN_STATES:
			return
		existing = frappe.db.get_value(
			"Asset Disposal Request",
			{
				"asset": self.asset,
				"docstatus": 0,
				"workflow_state": ["in", OPEN_STATES],
				"name": ["!=", self.name],
			},
		)
		if existing:
			frappe.throw(
				_("Asset {0} already has an open disposal request: {1}").format(
					frappe.bold(self.asset), frappe.utils.get_link_to_form(self.doctype, existing)
				)
			)

	def validate_ready_to_dispose(self):
		lost = self.reason == "Lost or Stolen"
		missing = []
		if not lost:
			for field, label in (
				("asset_collected", _("Asset Collected from Employee")),
				("data_wiped", _("Data Wiped / Disk Destroyed")),
				("accessories_collected", _("Accessories Collected")),
			):
				if not self.get(field):
					missing.append(label)
		if not self.licenses_removed:
			missing.append(_("Licenses Removed / Reassigned"))
		if self.disposal_type == "Sell":
			if not self.sales_invoice or frappe.db.get_value("Sales Invoice", self.sales_invoice, "docstatus") != 1:
				missing.append(_("Submitted Sales Invoice (use Create Sales Invoice)"))
		open_repair = frappe.db.get_value(
			"Asset Repair", {"asset": self.asset, "docstatus": 0, "workflow_state": ["not in", ("Rejected",)]}
		)
		if open_repair:
			missing.append(_("Close or reject open Asset Repair {0}").format(open_repair))
		require(self, "Disposed", missing)

		if not self.disposal_date:
			self.disposal_date = today()
		if getdate(self.disposal_date) > getdate(today()):
			frappe.throw(_("Disposal Date cannot be in the future"))

	def on_submit(self):
		if self.disposal_type in ("Scrap", "Donate"):
			self.scrap()

	def scrap(self):
		from erpnext.assets.doctype.asset.depreciation import scrap_asset

		if frappe.db.get_value("Asset", self.asset, "status") != "Scrapped":
			scrap_asset(self.asset, self.disposal_date)
		self.db_set("journal_entry", frappe.db.get_value("Asset", self.asset, "journal_entry_for_scrap"))

	def after_insert(self):
		notify(
			self,
			users_with_role("HR Manager"),
			_("Disposal request {0} ({1}) for {2} needs approval").format(
				self.name, self.disposal_type, self.asset_name or self.asset
			),
		)

	def on_update(self):
		if not self.has_value_changed("workflow_state") or self.workflow_state not in ("Approved", "Rejected", "Disposed"):
			return
		notify(
			self,
			[self.owner, employee_user(self.requested_by)],
			_("Disposal request {0} for {1} is now {2}").format(
				self.name, self.asset_name or self.asset, self.workflow_state
			),
		)


@frappe.whitelist()
def create_sales_invoice(name):
	req = frappe.get_doc("Asset Disposal Request", name)
	req.check_permission("write")
	if req.disposal_type != "Sell" or req.workflow_state != "Approved":
		frappe.throw(_("A Sales Invoice is only needed for an approved Sell request."))
	if req.sales_invoice and frappe.db.get_value("Sales Invoice", req.sales_invoice, "docstatus") != 2:
		return req.sales_invoice
	require(req, _("Sales Invoice"), [] if req.customer else [_("Buyer (Customer)")])

	from erpnext.assets.doctype.asset.asset import make_sales_invoice

	item_code = frappe.db.get_value("Asset", req.asset, "item_code")
	si = make_sales_invoice(req.asset, item_code, req.company, **sell_qty_kwarg(make_sales_invoice))
	si.customer = req.customer
	if req.sale_amount:
		for row in si.items:
			row.rate = req.sale_amount
	si.insert()  # respects the user's Sales Invoice permissions
	req.db_set("sales_invoice", si.name)
	return si.name
