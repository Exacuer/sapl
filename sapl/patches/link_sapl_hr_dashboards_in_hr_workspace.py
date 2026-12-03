import frappe


SAPL_HR_SHORTCUTS = [
	("Sapl HR Home", "/sapl_hr/home", 1),
	("Recruitment Dashboard", "/sapl_hr/recruitment", 5),
	("Human Resource Dashboard", "/sapl_hr/human-resource", 8),
	("Employee Lifecycle Dashboard", "/sapl_hr/employee-lifecycle", 6),
	("Attendance Dashboard", "/sapl_hr/attendance", 7),
	("Expense Claims Dashboard", "/sapl_hr/expense-claims", 4),
]


def execute():
	# Remove the temporary classic Desk "HR Dashboard" workspace if present.
	if frappe.db.exists("Workspace", "HR Dashboard"):
		frappe.delete_doc("Workspace", "HR Dashboard", force=1, ignore_permissions=True)

	if not frappe.db.exists("Workspace", "HR"):
		return

	for label, url, idx in SAPL_HR_SHORTCUTS:
		existing = frappe.db.get_value(
			"Workspace Shortcut",
			{"parent": "HR", "label": label},
			"name",
		)
		if existing:
			frappe.db.set_value(
				"Workspace Shortcut",
				existing,
				{"type": "URL", "url": url, "link_to": None, "doc_view": None},
				update_modified=False,
			)
		else:
			frappe.get_doc(
				{
					"doctype": "Workspace Shortcut",
					"parent": "HR",
					"parenttype": "Workspace",
					"parentfield": "shortcuts",
					"label": label,
					"type": "URL",
					"url": url,
					"idx": idx,
				}
			).insert(ignore_permissions=True)

	# Keep content shortcut names in sync for the main Sapl HR entry point.
	content = frappe.db.get_value("Workspace", "HR", "content") or "[]"
	if "HR Dashboard" in content and "Sapl HR Home" not in content:
		content = content.replace('"shortcut_name":"HR Dashboard"', '"shortcut_name":"Sapl HR Home"')
		content = content.replace('"shortcut_name": "HR Dashboard"', '"shortcut_name": "Sapl HR Home"')
		frappe.db.set_value("Workspace", "HR", "content", content, update_modified=False)
