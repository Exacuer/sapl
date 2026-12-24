import frappe

from sapl.setup.install import run_setup_patches


def execute():
	# Sites installed before sapl.setup.install.after_install existed never ran the set-up patches
	# (install-app marks them done). Sites that did run them are left alone, so workflow or
	# workspace changes made there since are kept.
	if frappe.db.exists("Workflow", "Asset Request Workflow"):
		return
	run_setup_patches()
