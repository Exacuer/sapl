import frappe
from frappe.tests.utils import FrappeTestCase

from sapl.patches.v1_0 import complete_site_setup, stop_asset_form_unsaved_on_open

ORIGINAL_SCRIPT = """frappe.ui.form.on("Asset", {
    refresh: function(frm) {
        // Always sync when form is refreshed (covers automatic updates too)
        if (frm.doc.custodian) {
            sync_name(frm);
        } else {
            frm.set_value("custom_employee_name", "");
        }
    },

    custodian: function(frm) {
        // Manual change still triggers this normally
        sync_name(frm);
    }
});
"""


class TestSiteSetup(FrappeTestCase):
	def set_script(self, script):
		if frappe.db.exists("Client Script", "Asset"):
			frappe.db.set_value("Client Script", "Asset", {"dt": "Asset", "script": script})
		else:
			frappe.get_doc(
				{"doctype": "Client Script", "name": "Asset", "dt": "Asset", "view": "Form", "script": script}
			).insert()

	def get_script(self):
		return frappe.db.get_value("Client Script", "Asset", "script")

	def test_refresh_handler_is_removed_and_custodian_handler_kept(self):
		self.set_script(ORIGINAL_SCRIPT)
		stop_asset_form_unsaved_on_open.execute()
		updated = self.get_script()
		self.assertNotIn("refresh:", updated)
		self.assertIn("custodian: function(frm)", updated)

		stop_asset_form_unsaved_on_open.execute()
		self.assertEqual(self.get_script(), updated)

	def test_edited_script_is_left_alone(self):
		edited = ORIGINAL_SCRIPT.replace("// Always sync when form is refreshed", "// Our own handler")
		self.set_script(edited)
		stop_asset_form_unsaved_on_open.execute()
		self.assertEqual(self.get_script(), edited)

	def test_setup_is_incomplete_when_one_workflow_is_missing(self):
		self.assertTrue(complete_site_setup.is_setup_complete())
		frappe.db.delete("Workflow", {"name": "Asset Repair Workflow"})
		self.assertFalse(complete_site_setup.is_setup_complete())
