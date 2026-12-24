import frappe

from sapl.utils.compat import interview_round_field


def execute():
    """
    One-time backfill: populate `current_interview_round` on all Job Applicants
    that have at least one non-cancelled Interview linked to them.
    Mirrors the logic in sapl.doc_events.interview.update_latest_interview_round.
    """

    # Get every distinct job_applicant that has at least one non-cancelled interview
    applicants = frappe.db.sql(
        """
        SELECT DISTINCT job_applicant
        FROM `tabInterview`
        WHERE docstatus != 2
          AND job_applicant IS NOT NULL
          AND job_applicant != ''
        """,
        as_list=True,
    )

    total = len(applicants)
    print(f"Backfilling current_interview_round for {total} Job Applicants...")

    for idx, (applicant,) in enumerate(applicants, start=1):
        latest = frappe.db.get_value(
            "Interview",
            filters={
                "job_applicant": applicant,
                "docstatus": ["!=", 2],
            },
            fieldname=interview_round_field(),
            order_by="scheduled_on desc",
        )

        frappe.db.set_value(
            "Job Applicant",
            applicant,
            "current_interview_round",
            latest or "",
            update_modified=False,
        )

        if idx % 100 == 0:
            frappe.db.commit()
            print(f"  {idx}/{total} done...")

    frappe.db.commit()
    print("Backfill complete.")