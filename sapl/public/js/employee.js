// Rehire a former employee (sapl/hr/rehire.py) and show every tenure of this person.
frappe.ui.form.on('Employee', {
    refresh(frm) {
        if (frm.is_new()) return;
        render_employment_history(frm);
        if (frm.doc.custom_previous_employee) {
            frm.dashboard.set_headline_alert(
                __('Rehired employee. Previous employment: {0}', [
                    `<a href="/app/employee/${encodeURIComponent(frm.doc.custom_previous_employee)}">${frappe.utils.escape_html(frm.doc.custom_previous_employee)}</a>`,
                ]),
                'blue'
            );
        }
        if (frm.doc.status !== 'Left') return;

        frappe.call({
            method: 'sapl.hr.rehire.get_rehire_status',
            args: { employee: frm.doc.name },
        }).then(({ message: st }) => {
            if (!st) return;
            if (st.rehired_as) {
                frm.dashboard.set_headline_alert(
                    __('Rehired as {0}', [
                        `<a href="/app/employee/${encodeURIComponent(st.rehired_as.name)}">${frappe.utils.escape_html(st.rehired_as.name)}</a>`,
                    ]),
                    'green'
                );
                frm.add_custom_button(__('Open New Profile'), () => frappe.set_route('Form', 'Employee', st.rehired_as.name), __('Rehire'));
                if (st.rehired_as.status !== 'Left') return;
            }
            if (st.open_offer) {
                frm.add_custom_button(__('Open Rehire Offer'), () => frappe.set_route('Form', 'Job Offer', st.open_offer.name), __('Rehire'));
                return;
            }
            if (frappe.model.can_create('Job Offer')) {
                frm.add_custom_button(__('Rehire Employee'), () => rehire_dialog(frm), __('Rehire'));
            }
        });
    },
});

function rehire_dialog(frm) {
    const d = new frappe.ui.Dialog({
        title: __('Rehire {0}', [frm.doc.employee_name]),
        fields: [
            {
                fieldtype: 'HTML',
                options: `<p class="text-muted small">${__(
                    'Creates a new Job Offer. When it is accepted, a new Employee profile with a new Employee ID is created from it, with personal, contact, statutory and bank details copied from {0}. This record stays unchanged.',
                    [frappe.utils.escape_html(frm.doc.name)]
                )}</p>`,
            },
            { fieldname: 'date_of_joining', fieldtype: 'Date', label: __('New Date of Joining'), reqd: 1 },
            { fieldname: 'designation', fieldtype: 'Link', options: 'Designation', label: __('Designation'), reqd: 1, default: frm.doc.designation },
            { fieldname: 'department', fieldtype: 'Link', options: 'Department', label: __('Department'), default: frm.doc.department },
            { fieldtype: 'Column Break' },
            { fieldname: 'company', fieldtype: 'Link', options: 'Company', label: __('Company'), reqd: 1, default: frm.doc.company },
            { fieldname: 'reports_to', fieldtype: 'Link', options: 'Employee', label: __('Reports To'),
              get_query: () => ({ filters: { status: 'Active' } }) },
            { fieldname: 'branch', fieldtype: 'Link', options: 'Branch', label: __('Branch / Location'), reqd: 1, default: frm.doc.branch },
            { fieldtype: 'Section Break' },
            { fieldname: 'email', fieldtype: 'Data', options: 'Email', label: __('Email for the Offer'), reqd: 1,
              default: frm.doc.personal_email || frm.doc.prefered_email || frm.doc.company_email },
            { fieldname: 'company_email', fieldtype: 'Data', options: 'Email', label: __('Company Email'), reqd: 1,
              default: frm.doc.company_email },
            { fieldtype: 'Column Break' },
            { fieldname: 'job_opening', fieldtype: 'Link', options: 'Job Opening', label: __('Job Opening (optional)'),
              get_query: () => ({ filters: { status: 'Open' } }) },
        ],
        primary_action_label: __('Create Offer'),
        primary_action(values) {
            frappe.call({
                method: 'sapl.hr.rehire.create_rehire_offer',
                args: { employee: frm.doc.name, values },
                freeze: true,
                freeze_message: __('Creating Job Offer...'),
            }).then(({ message }) => {
                if (!message) return;
                d.hide();
                frappe.show_alert({ message: __('Job Offer {0} created', [message]), indicator: 'green' });
                frappe.set_route('Form', 'Job Offer', message);
            });
        },
    });
    d.show();
}

function render_employment_history(frm) {
    const field = frm.fields_dict.custom_employment_history_html;
    if (!field) return;
    frappe.call({
        method: 'sapl.hr.rehire.get_employment_history',
        args: { employee: frm.doc.name },
    }).then(({ message: rows }) => {
        const esc = frappe.utils.escape_html;
        const date = (d) => (d ? frappe.datetime.str_to_user(d) : '—');
        const link = (dt, name) => (name ? `<a href="/app/${frappe.router.slug(dt)}/${encodeURIComponent(name)}">${esc(name)}</a>` : '—');
        if (!rows || !rows.length) {
            field.$wrapper.html(`<p class="text-muted small">${__('Only one employment with the company.')}</p>`);
            return;
        }
        field.$wrapper.html(`
            <div class="table-responsive">
            <table class="table table-bordered table-sm" style="font-size: var(--text-sm)">
                <thead><tr>
                    <th>#</th><th>${__('Employee ID')}</th><th>${__('Joined')}</th><th>${__('Relieved')}</th>
                    <th>${__('Tenure')}</th><th>${__('Designation')}</th><th>${__('Department')}</th>
                    <th>${__('Reason for Leaving')}</th><th>${__('Separation')}</th><th>${__('Offer')}</th>
                </tr></thead>
                <tbody>
                ${rows.map((r, i) => `
                    <tr${r.current ? ' style="font-weight:600"' : ''}>
                        <td>${i + 1}</td>
                        <td>${link('Employee', r.name)}${r.current ? ` <span class="text-muted">(${__('this record')})</span>` : ''}
                            <div class="text-muted small">${esc(__(r.status))}</div></td>
                        <td>${date(r.date_of_joining)}</td>
                        <td>${date(r.relieving_date)}</td>
                        <td>${esc(r.tenure || '')}</td>
                        <td>${esc(r.designation || '—')}</td>
                        <td>${esc(r.department || '—')}</td>
                        <td>${esc(r.reason_for_leaving || '—')}</td>
                        <td>${link('Employee Separation', r.separation)}</td>
                        <td>${link('Job Offer', r.custom_rehire_job_offer)}</td>
                    </tr>`).join('')}
                </tbody>
            </table></div>`);
    });
}
