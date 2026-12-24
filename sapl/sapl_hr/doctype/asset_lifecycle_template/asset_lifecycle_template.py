# Copyright (c) 2026, parag and contributors
# For license information, please see license.txt
"""Predefined activities for an asset process; see sapl.assets.lifecycle_checklist."""

import frappe
from frappe import _
from frappe.model.document import Document

from sapl.assets.lifecycle_checklist import get_stages, get_sub_types


class AssetLifecycleTemplate(Document):
	def validate(self):
		self.validate_sub_type()
		self.validate_activities()

	def on_update(self):
		if self.is_default and not self.disabled:
			# One default per process (and company)
			for other in frappe.get_all(
				self.doctype,
				filters={
					"process_type": self.process_type,
					"company": self.company or ["is", "not set"],
					"is_default": 1,
					"name": ["!=", self.name],
				},
				pluck="name",
			):
				frappe.db.set_value(self.doctype, other, "is_default", 0)

	def validate_sub_type(self):
		if self.sub_type and self.sub_type not in get_sub_types(self.process_type):
			frappe.throw(
				_("{0} is not a valid type for the {1} process").format(
					frappe.bold(self.sub_type), frappe.bold(self.process_type)
				)
			)

	def validate_activities(self):
		stages = get_stages(self.process_type)
		seen = set()
		for row in self.activities:
			if stages and row.stage not in stages:
				frappe.throw(
					_("Row {0}: {1} is not a stage of the {2} workflow ({3})").format(
						row.idx, frappe.bold(row.stage), self.process_type, ", ".join(stages)
					)
				)
			key = (row.activity_name.strip().lower(), row.stage)
			if key in seen:
				frappe.throw(_("Row {0}: {1} is listed twice for {2}").format(row.idx, row.activity_name, row.stage))
			seen.add(key)
			if row.user and row.role and row.role not in frappe.get_roles(row.user):
				frappe.msgprint(
					_("Row {0}: {1} does not have the role {2}").format(row.idx, row.user, row.role),
					indicator="orange",
					alert=True,
				)
