// Rehire offers (sapl/hr/rehire.py): create the new Employee profile from the accepted offer.
frappe.ui.form.on('Job Offer', {
    refresh(frm) {
        if (!frm.doc.custom_rehire_of) return;
        const esc = frappe.utils.escape_html;
        const old = `<a href="/app/employee/${encodeURIComponent(frm.doc.custom_rehire_of)}">${esc(frm.doc.custom_rehire_of)}</a>`;
        const employee = frm.doc.__onload && frm.doc.__onload.employee;

        if (employee) {
            frm.dashboard.set_headline_alert(
                __('Rehire of {0}. New profile: {1}', [old,
                    `<a href="/app/employee/${encodeURIComponent(employee)}">${esc(employee)}</a>`]),
                'green'
            );
            return;
        }
        frm.dashboard.set_headline_alert(
            frm.doc.docstatus === 1 && frm.doc.status === 'Accepted'
                ? __('Rehire of {0}. Create the new Employee profile from this offer.', [old])
                : __('Rehire of {0}. Submit the offer with status Accepted to create the new Employee profile.', [old]),
            'blue'
        );
        if (frm.doc.docstatus === 1 && frm.doc.status === 'Accepted' && frappe.model.can_create('Employee')) {
            // Replaces HRMS's "Create Employee", which would open an empty form
            frm.remove_custom_button(__('Create Employee'));
            frm.add_custom_button(__('Create Rehire Employee'), () => {
                frappe.call({
                    method: 'sapl.hr.rehire.create_rehire_employee',
                    args: { job_offer: frm.doc.name },
                    freeze: true,
                    freeze_message: __('Creating Employee...'),
                }).then(({ message }) => {
                    if (!message) return;
                    frappe.show_alert({ message: __('Employee {0} created', [message]), indicator: 'green' });
                    frappe.set_route('Form', 'Employee', message);
                });
            }).addClass('btn-primary');
        }
    },
});
