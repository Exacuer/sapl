from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from sapl.patches import backfill_current_interview_round, sync_asset_employee_name


class TestMissingCustomFields(FrappeTestCase):
	"""Patches run before fixtures are synced, so they must create the columns they write to."""

	def test_interview_round_field_is_created_when_column_is_missing(self):
		module = "sapl.patches.backfill_current_interview_round"
		with (
			patch.object(frappe.db, "has_column", return_value=False),
			patch.object(frappe.db, "updatedb") as updatedb,
			patch(f"{module}.create_custom_field") as create,
		):
			backfill_current_interview_round.ensure_current_interview_round_field()

		self.assertEqual(create.call_args.args[0], "Job Applicant")
		self.assertEqual(create.call_args.args[1]["fieldname"], "current_interview_round")
		updatedb.assert_called_once_with("Job Applicant")

	def test_interview_round_field_is_left_alone_when_column_exists(self):
		module = "sapl.patches.backfill_current_interview_round"
		with (
			patch.object(frappe.db, "has_column", return_value=True),
			patch(f"{module}.create_custom_field") as create,
		):
			backfill_current_interview_round.ensure_current_interview_round_field()

		create.assert_not_called()

	def test_fixtures_are_synced_before_employee_name_update(self):
		module = "sapl.patches.sync_asset_employee_name"
		for column_exists in (False, True):
			with (
				patch.object(frappe.db, "has_column", return_value=column_exists),
				patch.object(frappe.db, "sql"),
				patch(f"{module}.sync_fixtures") as sync,
			):
				sync_asset_employee_name.execute()
			self.assertEqual(sync.called, not column_exists)
