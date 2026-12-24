# Copyright (c) 2026, hybrowlabs and contributors
# For license information, please see license.txt
"""Form I - Employee Register (sapl.hr.employee_register builds the rows and the Excel file)."""

from sapl.hr.employee_register import get_report_columns, get_register_rows


def execute(filters=None):
	return get_report_columns(), get_register_rows(filters or {})
