"""Data for the Asset History page (/app/asset-history) and the Asset form lifecycle stepper."""

import frappe
from frappe import _
from frappe.utils import date_diff, getdate, now_datetime

from sapl.utils.compat import asset_cost

PURPOSE_LABELS = {
	"Issue": _("Issued"),
	"Receipt": _("Received"),
	"Transfer": _("Transferred"),
	"Transfer and Issue": _("Transferred & Issued"),
	"Return to Company": _("Returned to Company"),
	"Scrapped": _("Scrapped"),
	"Sold": _("Sold"),
}


def _check():
	frappe.has_permission("Asset", "read", throw=True)


def _employee_names(ids):
	ids = [i for i in set(ids) if i]
	if not ids:
		return {}
	return dict(frappe.get_all("Employee", filters={"name": ["in", ids]}, fields=["name", "employee_name"], as_list=True))


def _movement_rows(conditions, values, limit=None, start=0):
	limit_sql = f"LIMIT {int(start)}, {int(limit)}" if limit else ""
	rows = frappe.db.sql(
		f"""
		SELECT am.name AS movement, am.purpose, am.transaction_date AS date, am.docstatus,
			am.custom_return_reason AS return_reason, am.owner,
			ami.asset, ami.asset_name, ami.from_employee, ami.to_employee,
			ami.source_location, ami.target_location,
			a.asset_category, a.custom_barcode_no AS barcode
		FROM `tabAsset Movement Item` ami
		JOIN `tabAsset Movement` am ON am.name = ami.parent
		LEFT JOIN `tabAsset` a ON a.name = ami.asset
		WHERE am.docstatus < 2 {conditions}
		ORDER BY am.transaction_date DESC, am.creation DESC
		{limit_sql}
		""",
		values,
		as_dict=True,
	)
	names = _employee_names([r.from_employee for r in rows] + [r.to_employee for r in rows])
	for r in rows:
		r.from_employee_name = names.get(r.from_employee)
		r.to_employee_name = names.get(r.to_employee)
		r.purpose_label = PURPOSE_LABELS.get(r.purpose, r.purpose)
	return rows


@frappe.whitelist()
def get_asset_history(asset):
	_check()
	frappe.has_permission("Asset", "read", asset, throw=True)

	a = frappe.get_doc("Asset", asset)
	custodian_name = frappe.db.get_value("Employee", a.custodian, "employee_name") if a.custodian else None
	header = {
		"name": a.name,
		"asset_name": a.asset_name,
		"item_code": a.item_code,
		"item_name": a.item_name,
		"asset_category": a.asset_category,
		"status": a.status,
		"docstatus": a.docstatus,
		"custodian": a.custodian,
		"custodian_name": custodian_name,
		"location": a.location,
		"department": a.department,
		"purchase_date": a.purchase_date,
		"gross_purchase_amount": asset_cost(a),
		"value_after_depreciation": a.get("value_after_depreciation"),
		"warranty_end": a.get("custom_warranty_end_date_"),
		"barcode": a.get("custom_barcode_no"),
		"is_spare": a.get("custom_is_spare_asset"),
		"ram": a.get("custom_ram"),
		"storage": a.get("custom_storage_capacity"),
		"windows_license": a.get("custom_windows_license"),
		"other_specs": a.get("custom_other_hardware_specs"),
		"supplier": a.get("custom_vendor_name") or a.get("supplier"),
		"purchase_order_no": a.get("custom_purchase_order_no"),
		"invoice_no": a.get("custom_invoice_no"),
		"invoice_date": a.get("custom_invoice_date"),
		"purchase_receipt": a.purchase_receipt,
		"purchase_invoice": a.purchase_invoice,
		"disposal_date": a.disposal_date,
		"journal_entry_for_scrap": a.journal_entry_for_scrap,
	}

	events = []

	def add(date, kind, title, doctype=None, docname=None, detail=None, state=None, draft=False, sort=None):
		if date:
			events.append(
				{
					# Date-only events sort by when the document was created, so same-day order is right
					"sort": str(sort or date),
					"date": date,
					"kind": kind,
					"title": title,
					"doctype": doctype,
					"docname": docname,
					"detail": detail,
					"state": state,
					"draft": draft,
				}
			)

	# Request
	request = a.get("custom_asset_request") or frappe.db.get_value(
		"Asset Request", {"asset": asset, "docstatus": ["<", 2]}, order_by="creation desc"
	)
	if request:
		r = frappe.db.get_value(
			"Asset Request", request,
			["name", "request_date", "workflow_state", "employee_name", "request_type", "reason", "creation"], as_dict=True,
		)
		add(r.request_date, "request", _("{0} request by {1}").format(r.request_type or "", r.employee_name or ""),
			"Asset Request", r.name, r.reason, r.workflow_state, sort=r.creation)

	# Purchase / creation
	purchase_doc = ("Purchase Receipt", a.purchase_receipt) if a.purchase_receipt else (
		("Purchase Invoice", a.purchase_invoice) if a.purchase_invoice else (None, None)
	)
	vendor = a.get("custom_vendor_name") or a.get("supplier")
	purchase_detail = [frappe.format_value(asset_cost(a), {"fieldtype": "Currency"}) if asset_cost(a) else None]
	if a.get("custom_purchase_order_no"):
		purchase_detail.append(_("PO {0}").format(a.custom_purchase_order_no))
	if a.get("custom_invoice_no"):
		purchase_detail.append(_("Bill {0}").format(a.custom_invoice_no))
	add(a.purchase_date, "purchase", _("Purchased") + (f" · {vendor}" if vendor else ""),
		purchase_doc[0], purchase_doc[1],
		" · ".join(filter(None, purchase_detail)) or None)
	add(a.creation, "created", _("Asset record created"), detail=_("by {0}").format(a.owner))

	# Movements
	movements = _movement_rows("AND ami.asset = %(asset)s", {"asset": asset})
	for m in movements:
		parts = []
		if m.from_employee or m.to_employee:
			parts.append(f"{m.from_employee_name or m.from_employee or _('Company')} → {m.to_employee_name or m.to_employee or _('Company')}")
		if m.source_location != m.target_location and (m.source_location or m.target_location):
			parts.append(f"{m.source_location or '—'} → {m.target_location or '—'}")
		elif m.target_location:
			parts.append(m.target_location)
		if m.return_reason:
			parts.append(_("Reason: {0}").format(m.return_reason))
		add(m.date, "movement", m.purpose_label, "Asset Movement", m.movement, " · ".join(parts),
			m.purpose, draft=m.docstatus == 0)

	# Repairs
	for rep in frappe.get_all(
		"Asset Repair",
		filters={"asset": asset, "docstatus": ["<", 2]},
		fields=["name", "failure_date", "completion_date", "workflow_state", "description", "repair_cost",
			"custom_vendor", "custom_repair_type", "custom_reported_by_name", "docstatus"],
		order_by="failure_date",
	):
		who = f" · {rep.custom_reported_by_name}" if rep.custom_reported_by_name else ""
		add(rep.failure_date, "repair", _("Repair reported") + (f" ({rep.custom_repair_type})" if rep.custom_repair_type else "") + who,
			"Asset Repair", rep.name, frappe.utils.strip_html(rep.description or "")[:160], rep.workflow_state,
			draft=rep.docstatus == 0)
		if rep.completion_date and rep.docstatus == 1:
			cost = frappe.format_value(rep.repair_cost, {"fieldtype": "Currency"}) if rep.repair_cost else None
			add(rep.completion_date, "repaired", _("Repaired") + (f" · {rep.custom_vendor}" if rep.custom_vendor else ""),
				"Asset Repair", rep.name, cost, "Repaired")

	# Disposal
	for d in frappe.get_all(
		"Asset Disposal Request",
		filters={"asset": asset, "docstatus": ["<", 2]},
		fields=["name", "request_date", "disposal_type", "reason", "workflow_state", "disposal_date", "creation"],
	):
		add(d.request_date, "disposal", _("{0} requested · {1}").format(d.disposal_type, d.reason),
			"Asset Disposal Request", d.name, None, d.workflow_state, sort=d.creation)
	if a.status in ("Scrapped", "Sold") and a.disposal_date:
		disposal_doc = frappe.db.get_value(
			"Asset Disposal Request", {"asset": asset, "docstatus": 1}, "name", order_by="creation desc"
		)
		add(a.disposal_date, "disposed", _("Asset {0}").format(a.status),
			"Asset Disposal Request" if disposal_doc else ("Journal Entry" if a.journal_entry_for_scrap else None),
			disposal_doc or a.journal_entry_for_scrap,
			# Last event of the asset: after everything else on that day
			sort=f"{a.disposal_date} 23:59:59")

	# Checklist activities completed on the request, repairs and disposal requests
	process_docs = {"Asset Request": [request] if request else []}
	process_docs["Asset Repair"] = frappe.get_all("Asset Repair", filters={"asset": asset}, pluck="name")
	process_docs["Asset Disposal Request"] = frappe.get_all("Asset Disposal Request", filters={"asset": asset}, pluck="name")
	user_names = {}
	for parenttype, parents in process_docs.items():
		if not parents:
			continue
		for row in frappe.get_all(
			"Asset Lifecycle Checklist",
			filters={"parenttype": parenttype, "parent": ["in", parents], "status": ["in", ("Done", "Not Applicable")]},
			fields=["parent", "activity_name", "stage", "status", "completed_by", "completed_on", "remarks"],
		):
			if row.completed_by not in user_names:
				user_names[row.completed_by] = frappe.utils.get_fullname(row.completed_by) if row.completed_by else ""
			detail = " · ".join(
				filter(None, [_("by {0}").format(user_names[row.completed_by]) if row.completed_by else "", row.remarks])
			)
			add(row.completed_on, "checklist", row.activity_name, parenttype, row.parent, detail,
				row.status if row.status != "Done" else row.stage)

	events.sort(key=lambda e: (e.pop("sort"), e["kind"] != "created"), reverse=True)

	return {
		"header": header,
		"events": events,
		"custody": _custody_chain(asset, movements, a),
		"counts": {
			"movements": len([m for m in movements if m.docstatus == 1]),
			"repairs": frappe.db.count("Asset Repair", {"asset": asset, "docstatus": 1}),
			"holders": len({m.to_employee for m in movements if m.to_employee and m.docstatus == 1}),
		},
	}


def _custody_chain(asset, movements, asset_doc):
	"""Who held the asset and for how long, from submitted movements (oldest first)."""
	periods = []
	current = None
	for m in sorted([m for m in movements if m.docstatus == 1], key=lambda m: m.date):
		if m.to_employee and m.to_employee != (current or {}).get("employee"):
			if current:
				current["to"] = m.date
				periods.append(current)
			current = {"employee": m.to_employee, "employee_name": m.to_employee_name, "from": m.date, "to": None, "movement": m.movement}
		elif not m.to_employee and m.purpose in ("Return to Company", "Receipt") and current and m.from_employee == current["employee"]:
			current["to"] = m.date
			periods.append(current)
			current = None
	if current:
		periods.append(current)

	now = now_datetime()
	for p in periods:
		p["days"] = max(date_diff(getdate(p["to"] or now), getdate(p["from"])), 0)
		p["current"] = not p["to"] and asset_doc.custodian == p["employee"]
	return list(reversed(periods))


DISPOSED_STATUSES = ("Scrapped", "Sold")


@frappe.whitelist()
def get_movements(filters=None, start=0, page_length=50):
	"""Movement register across all assets, plus one row per scrapped / sold asset
	(disposal does not create an Asset Movement)."""
	_check()
	filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
	values = {}
	mv, dp = [], []  # conditions for movements / disposals

	if filters.get("asset"):
		mv.append("AND ami.asset = %(asset)s")
		dp.append("AND a.name = %(asset)s")
		values["asset"] = filters["asset"]
	if filters.get("employee"):
		mv.append("AND (ami.from_employee = %(employee)s OR ami.to_employee = %(employee)s)")
		dp.append("AND adr.custodian = %(employee)s")
		values["employee"] = filters["employee"]
	if filters.get("location"):
		mv.append("AND (ami.source_location = %(location)s OR ami.target_location = %(location)s)")
		dp.append("AND a.location = %(location)s")
		values["location"] = filters["location"]
	if filters.get("purpose"):
		mv.append("AND am.purpose = %(purpose)s")
		dp.append("AND a.status = %(purpose)s")
		values["purpose"] = filters["purpose"]
	if filters.get("asset_category"):
		mv.append("AND a.asset_category = %(asset_category)s")
		dp.append("AND a.asset_category = %(asset_category)s")
		values["asset_category"] = filters["asset_category"]
	if filters.get("from_date"):
		mv.append("AND am.transaction_date >= %(from_date)s")
		dp.append("AND a.disposal_date >= %(from_date)s")
		values["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		mv.append("AND am.transaction_date <= %(to_date)s")
		dp.append("AND a.disposal_date <= %(to_date)s")
		values["to_date"] = f"{filters['to_date']} 23:59:59"
	if not filters.get("include_drafts"):
		mv.append("AND am.docstatus = 1")
	values["disposed"] = DISPOSED_STATUSES

	union = f"""
		SELECT am.name AS movement, 'Asset Movement' AS doctype, am.purpose, am.transaction_date AS date,
			am.docstatus, am.custom_return_reason AS return_reason, am.creation,
			ami.asset, ami.asset_name, ami.from_employee, ami.to_employee,
			ami.source_location, ami.target_location, a.asset_category
		FROM `tabAsset Movement Item` ami
		JOIN `tabAsset Movement` am ON am.name = ami.parent
		LEFT JOIN `tabAsset` a ON a.name = ami.asset
		WHERE am.docstatus < 2 {" ".join(mv)}
		UNION ALL
		SELECT COALESCE(adr.name, a.journal_entry_for_scrap) AS movement,
			IF(adr.name IS NULL, IF(a.journal_entry_for_scrap IS NULL, NULL, 'Journal Entry'), 'Asset Disposal Request') AS doctype,
			# Disposal is the asset's last event, so it sorts after same-day movements
			a.status AS purpose, TIMESTAMP(a.disposal_date, '23:59:59') AS date,
			1 AS docstatus, adr.reason AS return_reason, a.modified AS creation,
			a.name AS asset, a.asset_name, adr.custodian AS from_employee, NULL AS to_employee,
			a.location AS source_location, a.location AS target_location, a.asset_category
		FROM `tabAsset` a
		LEFT JOIN `tabAsset Disposal Request` adr ON adr.name = (
			SELECT x.name FROM `tabAsset Disposal Request` x
			WHERE x.asset = a.name AND x.docstatus = 1 ORDER BY x.creation DESC LIMIT 1
		)
		WHERE a.docstatus = 1 AND a.status IN %(disposed)s AND a.disposal_date IS NOT NULL {" ".join(dp)}
	"""

	start, page_length = int(start), int(page_length)
	rows = frappe.db.sql(
		f"SELECT * FROM ({union}) r ORDER BY r.date DESC, r.creation DESC LIMIT {start}, {page_length + 1}",
		values,
		as_dict=True,
	)
	names = _employee_names([r.from_employee for r in rows] + [r.to_employee for r in rows])
	for r in rows:
		r.from_employee_name = names.get(r.from_employee)
		r.to_employee_name = names.get(r.to_employee)
		r.purpose_label = PURPOSE_LABELS.get(r.purpose, r.purpose)

	summary = frappe.db.sql(
		f"SELECT r.purpose, COUNT(*) AS count FROM ({union}) r GROUP BY r.purpose ORDER BY count DESC",
		values,
		as_dict=True,
	)
	return {
		"rows": rows[:page_length],
		"has_more": len(rows) > page_length,
		"summary": [{"purpose": s.purpose, "label": PURPOSE_LABELS.get(s.purpose, s.purpose), "count": s.count} for s in summary],
	}
