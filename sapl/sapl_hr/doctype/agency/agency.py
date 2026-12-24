# Copyright (c) 2026, parag and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

from sapl.hr.job_application_agency import ensure_web_forms


class Agency(Document):
	# Keep the job application web form's Agency Name options in sync
	def on_update(self):
		ensure_web_forms()

	def after_rename(self, old, new, merge=False):
		ensure_web_forms()

	def after_delete(self):
		ensure_web_forms()
