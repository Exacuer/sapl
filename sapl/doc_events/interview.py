import frappe

from sapl.utils.compat import interview_round_field

def update_latest_interview_round(doc, method=None):
    """
    After an Interview is saved, submitted or cancelled, update the
    `current_interview_round` field on the linked Job Applicant with
    the most recent interview round (ordered by scheduled_on desc).
    """
    if not doc.job_applicant:
        return

    # Fetch the latest interview round for this applicant
    # (excluding cancelled docs, ordered by scheduled_on descending)
    latest = frappe.db.get_value(
        "Interview",
        filters={
            "job_applicant": doc.job_applicant,
            "docstatus": ["!=", 2],          # exclude cancelled
        },
        fieldname=interview_round_field(),
        order_by="scheduled_on desc",
    )

    frappe.db.set_value(
        "Job Applicant",
        doc.job_applicant,
        "current_interview_round",
        latest or "",
        update_modified=False,
    )
 