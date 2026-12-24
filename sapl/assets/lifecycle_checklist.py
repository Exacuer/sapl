"""Asset Lifecycle Templates: predefined checklists for the asset processes.

Like HRMS's Employee Onboarding Template, an Asset Lifecycle Template lists the activities
of a process. When an Asset Request (Purchase), Asset Repair (Repair) or Asset Disposal
Request (Disposal) is created, the best-matching template is copied into the document's
checklist table. The copy is a snapshot: later template edits only reach a document
through "Refresh from Template", which adds the new activities.

Each activity belongs to a workflow state (stage):
- when the document reaches that stage, the activity gets a due date and a ToDo for its
  user (or every user with its role);
- a mandatory activity must be Done or Not Applicable before the document can move on
  from that stage (Reject / Cancel are always allowed);
- marking an activity Done records who and when; the parent document's Version log
  (track_changes) keeps every change.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, now_datetime, today

from sapl.utils.workflow import notify, require

CHILD_DOCTYPE = "Asset Lifecycle Checklist"
TEMPLATE_DOCTYPE = "Asset Lifecycle Template"

PROCESSES = {
	"Asset Request": frappe._dict(
		process_type="Purchase", table="lifecycle_checklist", template="lifecycle_template", sub_type="request_type"
	),
	"Asset Repair": frappe._dict(
		process_type="Repair",
		table="custom_lifecycle_checklist",
		template="custom_lifecycle_template",
		sub_type="custom_repair_type",
	),
	"Asset Disposal Request": frappe._dict(
		process_type="Disposal", table="lifecycle_checklist", template="lifecycle_template", sub_type="disposal_type"
	),
}
DOCTYPE_BY_PROCESS = {cfg.process_type: doctype for doctype, cfg in PROCESSES.items()}

# Leaving a stage into one of these never needs the checklist; it also closes every ToDo
EXIT_STATES = ("Rejected", "Cancelled")
RESOLVED = ("Done", "Not Applicable")
# These roles may complete any activity, whoever it is assigned to
SUPERVISOR_ROLES = {"HR Manager", "System Manager"}
# Copied from the template; users cannot change them on a document
DEFINITION_FIELDS = (
	"activity_name",
	"stage",
	"role",
	"user",
	"mandatory",
	"attachment_required",
	"description",
	"due_in_days",
)


# ---------------------------------------------------------------- processes and templates


def get_stages(process_type):
	"""Workflow states of the process's active workflow, in order."""
	from frappe.model.workflow import get_workflow_name

	doctype = DOCTYPE_BY_PROCESS.get(process_type)
	workflow = get_workflow_name(doctype) if doctype else None
	if not workflow:
		return []
	return frappe.get_all(
		"Workflow Document State", filters={"parent": workflow}, pluck="state", order_by="idx"
	)


def get_sub_types(process_type):
	doctype = DOCTYPE_BY_PROCESS.get(process_type)
	if not doctype:
		return []
	field = frappe.get_meta(doctype).get_field(PROCESSES[doctype].sub_type)
	return [o for o in (field.options or "").split("\n") if o] if field else []


@frappe.whitelist()
def get_process_options(process_type):
	"""Stages and types for the template form."""
	frappe.has_permission(TEMPLATE_DOCTYPE, "read", throw=True)
	return {"stages": get_stages(process_type), "sub_types": get_sub_types(process_type)}


def get_asset_category(doc):
	if doc.get("asset_category"):
		return doc.asset_category
	return frappe.db.get_value("Asset", doc.asset, "asset_category") if doc.get("asset") else None


def find_template(doc):
	"""Most specific enabled template: category beats type beats company; ties go to the default."""
	cfg = PROCESSES[doc.doctype]
	values = {
		"company": doc.get("company"),
		"asset_category": get_asset_category(doc),
		"sub_type": doc.get(cfg.sub_type),
	}
	best, best_score = None, None
	for t in frappe.get_all(
		TEMPLATE_DOCTYPE,
		filters={"process_type": cfg.process_type, "disabled": 0},
		fields=["name", "company", "asset_category", "sub_type", "is_default"],
		order_by="creation",
	):
		if any(t.get(f) and t.get(f) != values[f] for f in values):
			continue
		score = (
			4 * bool(t.asset_category) + 2 * bool(t.sub_type) + bool(t.company),
			cint(t.is_default),
		)
		if best_score is None or score > best_score:
			best, best_score = t.name, score
	return best


def apply_template(doc, template):
	"""Append the template's activities that the document does not have yet. Returns how many."""
	cfg = PROCESSES[doc.doctype]
	existing = {(r.activity_name, r.stage) for r in doc.get(cfg.table) or []}
	added = 0
	for act in frappe.get_doc(TEMPLATE_DOCTYPE, template).activities:
		if (act.activity_name, act.stage) in existing:
			continue
		doc.append(cfg.table, {**{f: act.get(f) for f in DEFINITION_FIELDS}, "status": "Open"})
		added += 1
	return added


def current_state(doc):
	"""Frappe sets a new document's first workflow state after `validate`, so fall back to it."""
	if doc.get("workflow_state"):
		return doc.workflow_state
	if doc.docstatus == 0:
		from frappe.model.workflow import get_workflow_name

		workflow = get_workflow_name(doc.doctype)
		if workflow:
			return frappe.db.get_value("Workflow Document State", {"parent": workflow, "idx": 1}, "state")
	return None


@frappe.whitelist()
def preview_checklist(doc):
	"""Template and activities for an unsaved document, so the form shows who does what
	before it is saved. Uses the document's template if set, else the best match."""
	doc = frappe.get_doc(frappe.parse_json(doc))
	if doc.doctype not in PROCESSES:
		frappe.throw(_("Not an asset lifecycle document"))
	frappe.has_permission(doc.doctype, "create", throw=True)
	cfg = PROCESSES[doc.doctype]
	template = doc.get(cfg.template) or find_template(doc)
	if not template or not frappe.db.exists(TEMPLATE_DOCTYPE, template):
		return {"template": None, "rows": []}
	rows = [
		{**{f: act.get(f) for f in DEFINITION_FIELDS}, "status": "Open"}
		for act in frappe.get_doc(TEMPLATE_DOCTYPE, template).activities
	]
	return {"template": template, "rows": rows}


# ---------------------------------------------------------------- document events


def validate(doc, method=None):
	cfg = PROCESSES[doc.doctype]
	prev = doc.get_doc_before_save()

	if doc.is_new():
		# The form shows the template's activities before saving (preview_checklist); rebuild
		# them here so the saved checklist always matches the template exactly
		template = doc.get(cfg.template) or find_template(doc)
		doc.set(cfg.table, [])
		if template:
			doc.set(cfg.template, template)
			apply_template(doc, template)

	check_rows(doc, prev)

	old_state = prev.get("workflow_state") if prev else None
	new_state = current_state(doc)
	if old_state and new_state != old_state and new_state not in EXIT_STATES:
		block_if_pending(doc, old_state, new_state)
	if new_state and (not prev or new_state != old_state):
		set_due_dates(doc, new_state)


def before_update_after_submit(doc, method=None):
	check_rows(doc, doc.get_doc_before_save())


def on_update(doc, method=None):
	sync_todos(doc)


def check_rows(doc, prev):
	"""Keep template-defined fields fixed, check who completes what, stamp completed by / on."""
	cfg = PROCESSES[doc.doctype]
	before = {r.name: r for r in (prev.get(cfg.table) if prev else None) or []}
	roles = set(frappe.get_roles())
	seen = set()

	for row in doc.get(cfg.table) or []:
		old = before.get(row.name)
		if old:
			seen.add(row.name)
			for field in DEFINITION_FIELDS:
				row.set(field, old.get(field))
		old_status = old.status if old else "Open"
		if (row.status or "Open") == old_status:
			continue

		if not can_complete(row, roles):
			frappe.throw(
				_("Row {0}: {1} can only be updated by {2}").format(
					row.idx, frappe.bold(row.activity_name), frappe.bold(row.user or _(row.role))
				),
				frappe.PermissionError,
			)
		if row.status == "Done" and cint(row.attachment_required) and not row.attachment:
			frappe.throw(
				_("Row {0}: attach the supporting document before marking {1} Done").format(
					row.idx, frappe.bold(row.activity_name)
				),
				title=_("Attachment Required"),
			)
		if row.status in RESOLVED:
			row.completed_by = frappe.session.user
			row.completed_on = now_datetime()
		else:
			row.completed_by = None
			row.completed_on = None

	removed = [r.activity_name for name, r in before.items() if name not in seen and cint(r.mandatory)]
	if removed:
		frappe.throw(
			_("Mandatory checklist activities cannot be removed: {0}").format(", ".join(removed)),
			title=_("Not Allowed"),
		)


def can_complete(row, roles):
	if roles & SUPERVISOR_ROLES:
		return True
	if row.user and row.user == frappe.session.user:
		return True
	if row.role:
		return row.role in roles
	return not row.user


def block_if_pending(doc, old_state, new_state):
	cfg = PROCESSES[doc.doctype]
	pending = [
		r.activity_name
		for r in doc.get(cfg.table) or []
		if r.stage == old_state and cint(r.mandatory) and r.status not in RESOLVED
	]
	require(doc, new_state, [_("Checklist: {0}").format(a) for a in pending])


def set_due_dates(doc, state):
	for row in doc.get(PROCESSES[doc.doctype].table) or []:
		if row.stage == state and not row.due_date and row.status not in RESOLVED:
			row.due_date = add_days(today(), cint(row.due_in_days))


# ---------------------------------------------------------------- ToDos


def sync_todos(doc, method=None):
	"""Open ToDos for open activities whose stage has been reached (they have a due date);
	close them when the activity is resolved or the document is rejected / cancelled."""
	cfg = PROCESSES[doc.doctype]
	rows = doc.get(cfg.table) or []
	if not rows:
		return
	closing_all = doc.docstatus == 2 or doc.get("workflow_state") in EXIT_STATES

	for row in rows:
		todos = [t for t in (row.todos or "").split(",") if t]
		want_open = not closing_all and row.status not in RESOLVED and bool(row.due_date)

		if want_open and not todos:
			users = assignees(row)
			todos = [create_todo(doc, row, user) for user in users]
			if todos:
				set_row_todos(row, todos)
				notify(
					doc,
					users,
					_("{0} for {1} {2} is assigned to you").format(row.activity_name, _(doc.doctype), doc.name),
				)
		elif not want_open and todos:
			close_todos(todos, "Closed" if row.status in RESOLVED else "Cancelled")
			set_row_todos(row, [])


def assignees(row):
	if row.user:
		return [row.user] if frappe.db.get_value("User", row.user, "enabled") else []
	if not row.role:
		return []
	return frappe.db.sql_list(
		"""
		SELECT DISTINCT hr.parent FROM `tabHas Role` hr
		JOIN `tabUser` u ON u.name = hr.parent
		WHERE hr.role = %s AND hr.parenttype = 'User' AND u.enabled = 1
			AND u.name NOT IN ('Administrator', 'Guest')
		""",
		row.role,
	)


def create_todo(doc, row, user):
	description = _("{0} ({1} step) for {2} {3}").format(
		frappe.bold(row.activity_name), _(row.stage), _(doc.doctype), doc.name
	)
	if row.description:
		description += "<br>" + frappe.utils.escape_html(row.description)
	return (
		frappe.get_doc(
			{
				"doctype": "ToDo",
				"allocated_to": user,
				"reference_type": doc.doctype,
				"reference_name": doc.name,
				"description": description,
				"date": row.due_date,
				"priority": "High" if cint(row.mandatory) else "Medium",
				"assigned_by": frappe.session.user,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


def close_todos(names, status):
	for name in names:
		if frappe.db.get_value("ToDo", name, "status") == "Open":
			todo = frappe.get_doc("ToDo", name)
			todo.status = status
			todo.save(ignore_permissions=True)


def set_row_todos(row, todos):
	row.todos = ",".join(todos)
	frappe.db.set_value(CHILD_DOCTYPE, row.name, "todos", row.todos, update_modified=False)


# ---------------------------------------------------------------- actions and reporting


@frappe.whitelist()
def refresh_from_template(doctype, name):
	"""Add activities that were added to the template after this document was created."""
	if doctype not in PROCESSES:
		frappe.throw(_("Not an asset lifecycle document"))
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")
	if doc.docstatus == 2 or doc.get("workflow_state") in EXIT_STATES:
		frappe.throw(_("{0} is closed").format(doc.name))

	cfg = PROCESSES[doctype]
	template = doc.get(cfg.template) or find_template(doc)
	if not template:
		frappe.throw(_("No Asset Lifecycle Template matches this document"))
	doc.set(cfg.template, template)
	added = apply_template(doc, template)
	if not added:
		return 0

	set_due_dates(doc, current_state(doc))
	doc.add_comment("Info", _("Added {0} checklist activities from template {1}").format(added, template))
	doc.save()
	return added


@frappe.whitelist()
def complete_activities(doctype, name, rows, status="Done", remarks=None):
	"""Resolve several checklist activities at once (the form's Checklist > Complete Activities)."""
	if doctype not in PROCESSES:
		frappe.throw(_("Not an asset lifecycle document"))
	if status not in RESOLVED:
		frappe.throw(_("Status must be one of {0}").format(", ".join(RESOLVED)))
	rows = set(frappe.parse_json(rows) or [])
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")

	changed = 0
	for row in doc.get(PROCESSES[doctype].table) or []:
		if row.name in rows and row.status not in RESOLVED:
			row.status = status
			if remarks:
				row.remarks = remarks
			changed += 1
	if changed:
		doc.save()  # check_rows checks who may complete each row and stamps completed by / on
	return changed


def get_progress(doctype, name):
	"""(resolved, total) for one document's checklist."""
	rows = frappe.get_all(
		CHILD_DOCTYPE, filters={"parenttype": doctype, "parent": name}, pluck="status"
	)
	return sum(s in RESOLVED for s in rows), len(rows)
