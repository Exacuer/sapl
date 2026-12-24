"""Link the Form I - Employee Register report from the Employee Lifecycle workspace's Reports card.

Rows are written directly (as in asset_management_workspace) because saving a standard workspace
in developer mode would export it into HRMS's files. Idempotent.
"""

import frappe

WORKSPACE = "Employee Lifecycle"
CARD = "Reports"
REPORT = "Employee Register"
LABEL = "Employee Register (Form I)"


def execute():
	frappe.reload_doc("sapl", "report", "employee_register")
	if not frappe.db.exists("Workspace", WORKSPACE) or not frappe.db.exists("Report", REPORT):
		return

	ws = frappe.get_doc("Workspace", WORKSPACE)
	if any(l.type == "Link" and l.link_type == "Report" and l.link_to == REPORT for l in ws.links):
		return

	links = [l.as_dict() for l in ws.links]
	card_idx = next((i for i, l in enumerate(links) if l.type == "Card Break" and l.label == CARD), None)
	new_link = {
		"type": "Link",
		"label": LABEL,
		"link_type": "Report",
		"link_to": REPORT,
		"is_query_report": 1,
		"onboard": 0,
		"hidden": 0,
		"link_count": 0,
	}
	if card_idx is None:
		links.append({"type": "Card Break", "label": CARD, "link_count": 1})
		links.append(new_link)
	else:
		# Insert at the top of the card and count it
		links[card_idx]["link_count"] = (links[card_idx].get("link_count") or 0) + 1
		links.insert(card_idx + 1, new_link)

	frappe.db.delete("Workspace Link", {"parent": WORKSPACE, "parenttype": "Workspace", "parentfield": "links"})
	for idx, row in enumerate(links, 1):
		for key in ("name", "creation", "modified", "modified_by", "owner", "docstatus"):
			row.pop(key, None)
		row.update({"doctype": "Workspace Link", "parent": WORKSPACE, "parenttype": "Workspace", "parentfield": "links", "idx": idx})
		frappe.get_doc(row).db_insert()

	# Newer modified than HRMS's JSON, so a normal migrate keeps this link
	frappe.db.set_value("Workspace", WORKSPACE, "modified", frappe.utils.now())
	frappe.cache.delete_key("bootinfo")
	frappe.clear_cache()
