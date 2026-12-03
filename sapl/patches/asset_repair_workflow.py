"""Asset Repair approval workflow, permissions and migration of existing repairs.

Kept in code (not fixtures) because fixture files sync alphabetically and the Workflow
would be imported before the Workflow States it links to.
"""

import frappe
from frappe.permissions import add_permission, update_permission_property
from frappe.utils.fixtures import sync_fixtures

WORKFLOW_NAME = "Asset Repair Workflow"
APPROVERS = ("HR Manager", "System Manager")
OPERATORS = ("Infra Team", "HR Manager", "System Manager")

STATE_STYLES = {
	"Reported": "Warning",
	"Approved": "Success",
	"Rejected": "Danger",
	"Sent to Vendor": "Info",
	"Under Repair": "Primary",
	"Repaired": "Success",
	"Cancelled": "Inverse",
}

ACTIONS = ("Approve", "Reject", "Send to Vendor", "Start In-house Repair", "Mark Repaired", "Cancel", "Reopen")

# state, doc_status, only-allow-edit-for
STATES = (
	("Reported", "0", "Infra Team"),
	("Approved", "0", "Infra Team"),
	("Rejected", "0", "HR Manager"),
	("Sent to Vendor", "0", "Infra Team"),
	("Under Repair", "0", "Infra Team"),
	("Repaired", "1", "Infra Team"),
	("Cancelled", "2", "HR Manager"),
)

# state, action, next_state, roles, allow_self_approval
TRANSITIONS = (
	("Reported", "Approve", "Approved", APPROVERS, 0),
	("Reported", "Reject", "Rejected", APPROVERS, 0),
	("Rejected", "Reopen", "Reported", APPROVERS, 1),
	("Approved", "Send to Vendor", "Sent to Vendor", OPERATORS, 1),
	("Approved", "Start In-house Repair", "Under Repair", OPERATORS, 1),
	("Sent to Vendor", "Mark Repaired", "Repaired", OPERATORS, 1),
	("Under Repair", "Mark Repaired", "Repaired", OPERATORS, 1),
	("Repaired", "Cancel", "Cancelled", APPROVERS, 1),
)


def execute():
	# Custom fields are synced after patches; create them now so the columns exist
	sync_fixtures("sapl")

	make_masters()
	make_workflow()
	set_permissions()
	migrate_existing_repairs()


def make_masters():
	for state, style in STATE_STYLES.items():
		if frappe.db.exists("Workflow State", state):
			# Approved / Rejected are shared with other workflows; only fill a missing style
			if not frappe.db.get_value("Workflow State", state, "style"):
				frappe.db.set_value("Workflow State", state, "style", style)
		else:
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(
				ignore_permissions=True
			)

	for action in ACTIONS:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True
			)


def make_workflow():
	if frappe.db.exists("Workflow", WORKFLOW_NAME):
		wf = frappe.get_doc("Workflow", WORKFLOW_NAME)
		wf.states = []
		wf.transitions = []
	else:
		wf = frappe.new_doc("Workflow")
		wf.workflow_name = WORKFLOW_NAME

	wf.update(
		{
			"document_type": "Asset Repair",
			"is_active": 1,
			"workflow_state_field": "workflow_state",
			# Approvers get in-app notifications from sapl.doc_events.asset_repair instead
			"send_email_alert": 0,
		}
	)
	for state, doc_status, allow_edit in STATES:
		wf.append("states", {"state": state, "doc_status": doc_status, "allow_edit": allow_edit})
	for state, action, next_state, roles, self_approval in TRANSITIONS:
		for role in roles:
			wf.append(
				"transitions",
				{
					"state": state,
					"action": action,
					"next_state": next_state,
					"allowed": role,
					"allow_self_approval": self_approval,
				},
			)
	wf.save(ignore_permissions=True)


def set_permissions():
	full = ("read", "write", "create", "submit", "cancel", "amend", "report", "export", "print", "email")

	for role in APPROVERS:
		add_permission("Asset Repair", role)
		for ptype in full:
			update_permission_property("Asset Repair", role, 0, ptype, 1, validate=False)
		# Approvers need to see the asset they are approving a repair for
		add_permission("Asset", role)
		update_permission_property("Asset", role, 0, "read", 1, validate=False)

	# Employees see only the repairs they reported (they create them through the Report dialog)
	add_permission("Asset Repair", "Employee")
	update_permission_property("Asset Repair", "Employee", 0, "read", 1, validate=False)
	update_permission_property("Asset Repair", "Employee", 0, "if_owner", 1, validate=False)

	frappe.clear_cache(doctype="Asset Repair")
	frappe.clear_cache(doctype="Asset")


def migrate_existing_repairs():
	# Saving the Workflow already gave every existing repair the first state for its docstatus
	# ("Reported" for drafts); refine drafts whose repair_status says otherwise.
	frappe.db.sql(
		"""
		UPDATE `tabAsset Repair`
		SET workflow_state = CASE
			WHEN docstatus = 1 THEN 'Repaired'
			WHEN docstatus = 2 THEN 'Cancelled'
			WHEN repair_status = 'Cancelled' THEN 'Rejected'
			WHEN repair_status = 'Completed' THEN 'Under Repair'
			ELSE 'Reported'
		END
		WHERE IFNULL(workflow_state, '') IN ('', 'Reported', 'Repaired', 'Cancelled')
		"""
	)
