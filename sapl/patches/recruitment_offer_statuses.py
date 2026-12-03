"""Dashboard corrections (24 Nov 2026):

- Agency master: add "Website".
- Job Applicant status and Interview status dropdowns: add Offer Accepted, Offer Rejected, Joined
  (property setters are fixtures; synced here so they apply right away).
- Interview Round master: add Offer Accepted, Offer Rejected, Joined as stages.
"""

import frappe
from frappe.utils.fixtures import sync_fixtures

STAGES = ("Offer Accepted", "Offer Rejected", "Joined")


def execute():
	sync_fixtures("sapl")

	if frappe.db.exists("DocType", "Agency") and not frappe.db.exists("Agency", "Website"):
		frappe.get_doc({"doctype": "Agency", "agency_name": "Website"}).insert(ignore_permissions=True)

	# Interview Round needs at least one expected skill; reuse the first existing skill
	skill = frappe.db.get_value("Expected Skill Set", {"parenttype": "Interview Round"}, "skill") or (
		frappe.db.get_value("Skill", {}, "name")
	)
	for stage in STAGES:
		if frappe.db.exists("Interview Round", stage) or not skill:
			continue
		round_doc = frappe.new_doc("Interview Round")
		round_doc.round_name = stage
		round_doc.append("expected_skill_set", {"skill": skill})
		round_doc.insert(ignore_permissions=True)

	frappe.clear_cache(doctype="Job Applicant")
	frappe.clear_cache(doctype="Interview")
