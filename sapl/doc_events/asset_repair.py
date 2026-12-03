"""Asset Repair workflow rules.

Workflow (created by patch sapl.patches.asset_repair_workflow):
	Reported -> Approved | Rejected
	Approved -> Sent to Vendor | Under Repair (in-house)
	Sent to Vendor | Under Repair -> Repaired (submits the document)
	Repaired -> Cancelled
	Rejected -> Reported (reopen)
"""

import frappe
from frappe import _
from frappe.utils import getdate, now_datetime, today

from erpnext.assets.doctype.asset_repair.asset_repair import get_downtime

OPEN_STATES = ("Reported", "Approved", "Sent to Vendor", "Under Repair")
APPROVER_ROLE = "HR Manager"

# Who hears about each state change (besides the approvers on "Reported")
REPORTER_MESSAGES = {
	"Approved": _("Your repair request {0} for {1} was approved"),
	"Rejected": _("Your repair request {0} for {1} was rejected"),
	"Sent to Vendor": _("{1} has been sent to the vendor for repair ({0})"),
	"Repaired": _("{1} has been repaired ({0})"),
}


def before_validate(doc, method=None):
	"""Runs before ERPNext's own validate, so repair_status is right when it updates the Asset."""
	state = get_state(doc)

	if state == "Rejected":
		doc.repair_status = "Cancelled"
	elif state == "Repaired":
		doc.repair_status = "Completed"
		if not doc.completion_date:
			doc.completion_date = now_datetime()
	elif state in OPEN_STATES:
		doc.repair_status = "Pending"

	if state == "Sent to Vendor" and not doc.custom_sent_to_vendor_on:
		doc.custom_sent_to_vendor_on = today()

	if doc.custom_returned_to_employee and not doc.custom_returned_on:
		doc.custom_returned_on = today()

	if doc.failure_date and doc.completion_date and not doc.downtime:
		doc.downtime = f"{get_downtime(doc.failure_date, doc.completion_date)} Hrs"


def validate(doc, method=None):
	set_reported_by(doc)
	set_under_warranty(doc)
	validate_single_open_repair(doc)
	validate_state_requirements(doc)


def set_reported_by(doc):
	if not doc.custom_reported_by:
		doc.custom_reported_by = frappe.db.get_value("Employee", {"user_id": doc.owner}, "name")


def set_under_warranty(doc):
	warranty_end = frappe.db.get_value("Asset", doc.asset, "custom_warranty_end_date_") if doc.asset else None
	doc.custom_warranty_end_date = warranty_end
	doc.custom_under_warranty = int(
		bool(warranty_end and doc.failure_date and getdate(doc.failure_date) <= getdate(warranty_end))
	)


def get_state(doc):
	# A new repair has no workflow_state until Frappe's workflow check sets the first state
	return doc.get("workflow_state") or ("Reported" if doc.docstatus == 0 else None)


def validate_single_open_repair(doc):
	if doc.docstatus != 0 or get_state(doc) not in OPEN_STATES:
		return

	existing = frappe.db.get_value(
		"Asset Repair",
		{
			"asset": doc.asset,
			"docstatus": 0,
			"workflow_state": ["in", OPEN_STATES],
			"name": ["!=", doc.name],
		},
		"name",
	)
	if existing:
		frappe.throw(
			_("Asset {0} already has an open repair: {1}").format(
				frappe.bold(doc.asset), frappe.utils.get_link_to_form("Asset Repair", existing)
			),
			title=_("Repair Already Open"),
		)


def validate_state_requirements(doc):
	state = get_state(doc)
	missing = []

	if state == "Sent to Vendor":
		if not doc.custom_vendor:
			missing.append(_("Vendor"))
		if not doc.custom_data_backed_up:
			missing.append(_("Data Backed Up (checklist)"))

	if state == "Repaired":
		if not doc.custom_tested_after_repair:
			missing.append(_("Tested After Repair (checklist)"))
		if doc.custom_vendor and doc.repair_cost and not doc.custom_repair_bill:
			missing.append(_("Repair Bill"))

	if missing:
		frappe.throw(
			_("Please complete the following before moving to {0}:").format(frappe.bold(state))
			+ "<ul><li>"
			+ "</li><li>".join(missing)
			+ "</li></ul>",
			title=_("Missing Details"),
		)


def after_insert(doc, method=None):
	"""Tell the approvers a new repair is waiting."""
	users = [u for u in get_users_with_role(APPROVER_ROLE) if u != doc.owner]
	notify(
		doc,
		users,
		_("New repair request {0} for {1} needs approval").format(doc.name, doc.asset_name or doc.asset),
	)


def on_update(doc, method=None):
	notify_reporter_on_state_change(doc)


def notify_reporter_on_state_change(doc):
	if not doc.has_value_changed("workflow_state"):
		return

	template = REPORTER_MESSAGES.get(doc.workflow_state)
	if not template:
		return

	users = {doc.owner}
	if doc.custom_reported_by:
		users.add(frappe.db.get_value("Employee", doc.custom_reported_by, "user_id"))
	users.discard(frappe.session.user)
	users.discard(None)

	notify(doc, list(users), template.format(doc.name, doc.asset_name or doc.asset))


def get_users_with_role(role):
	return frappe.get_all(
		"Has Role",
		filters={"role": role, "parenttype": "User", "parent": ["not in", ("Administrator", "Guest")]},
		pluck="parent",
		distinct=True,
	)


def notify(doc, users, subject):
	"""In-app notification (bell icon); users' Notification Settings decide whether it is also emailed."""
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	users = [u for u in users if u and frappe.db.get_value("User", u, "enabled")]
	if not users:
		return

	enqueue_create_notification(
		users,
		{
			"type": "Alert",
			"document_type": doc.doctype,
			"document_name": doc.name,
			"subject": subject,
			"from_user": frappe.session.user,
		},
	)
