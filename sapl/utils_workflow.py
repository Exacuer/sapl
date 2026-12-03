"""Create or update Frappe Workflows from code (used by the asset lifecycle patches).

Kept in code rather than fixtures because fixture files sync alphabetically and a
Workflow would be imported before the Workflow States it links to.
"""

import frappe

APPROVERS = ("HR Manager", "System Manager")
OPERATORS = ("Infra Team", "HR Manager", "System Manager")

STATE_STYLES = {
	"Requested": "Warning",
	"Reported": "Warning",
	"Approved": "Success",
	"Rejected": "Danger",
	"Ordered": "Info",
	"Sent to Vendor": "Info",
	"Under Repair": "Primary",
	"Received": "Success",
	"Repaired": "Success",
	"Disposed": "Inverse",
	"Cancelled": "Inverse",
}


def ensure_state(state):
	if frappe.db.exists("Workflow State", state):
		# States like Approved / Rejected are shared with other workflows; only fill a missing style
		if not frappe.db.get_value("Workflow State", state, "style") and STATE_STYLES.get(state):
			frappe.db.set_value("Workflow State", state, "style", STATE_STYLES[state])
		return
	frappe.get_doc(
		{"doctype": "Workflow State", "workflow_state_name": state, "style": STATE_STYLES.get(state, "")}
	).insert(ignore_permissions=True)


def ensure_action(action):
	if not frappe.db.exists("Workflow Action Master", action):
		frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
			ignore_permissions=True
		)


def build_workflow(name, document_type, states, transitions):
	"""states: (state, doc_status, allow_edit_role)
	transitions: (state, action, next_state, roles, allow_self_approval)
	"""
	for state, *_ in states:
		ensure_state(state)
	for _, action, *_ in transitions:
		ensure_action(action)

	if frappe.db.exists("Workflow", name):
		wf = frappe.get_doc("Workflow", name)
		wf.states = []
		wf.transitions = []
	else:
		wf = frappe.new_doc("Workflow")
		wf.workflow_name = name

	wf.update(
		{
			"document_type": document_type,
			"is_active": 1,
			"workflow_state_field": "workflow_state",
			# Notifications are sent from sapl code as in-app alerts instead
			"send_email_alert": 0,
		}
	)
	for state, doc_status, allow_edit in states:
		wf.append("states", {"state": state, "doc_status": doc_status, "allow_edit": allow_edit})
	for state, action, next_state, roles, self_approval in transitions:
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
	return wf


def users_with_role(role):
	return frappe.get_all(
		"Has Role",
		filters={"role": role, "parenttype": "User", "parent": ["not in", ("Administrator", "Guest")]},
		pluck="parent",
		distinct=True,
	)


def notify(doc, users, subject):
	"""In-app notification (bell icon); users' Notification Settings decide whether it is also emailed."""
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	users = sorted({u for u in users if u and u != frappe.session.user and frappe.db.get_value("User", u, "enabled")})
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


def is_it_user():
	return bool({"System Manager", "HR Manager", "Infra Team"} & set(frappe.get_roles()))


def session_employee():
	return frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, "name")


def employee_user(employee):
	return frappe.db.get_value("Employee", employee, "user_id") if employee else None


def require(doc, state, missing):
	if missing:
		frappe.throw(
			frappe._("Please complete the following before moving to {0}:").format(frappe.bold(state))
			+ "<ul><li>"
			+ "</li><li>".join(missing)
			+ "</li></ul>",
			title=frappe._("Missing Details"),
		)
