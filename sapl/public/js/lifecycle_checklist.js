// Checklist from an Asset Lifecycle Template (Asset Request, Asset Repair, Asset Disposal Request).
// Included from each form script; see sapl/assets/lifecycle_checklist.py.
frappe.provide('sapl_hr');

sapl_hr.lifecycle_checklist = {
    // On a new document, show the template's activities (stage, role, mandatory, ...) as soon
    // as the template is known, refreshing when a field that picks the template changes.
    // The server rebuilds the same rows from the template on save.
    setup(doctype, table, template_field, trigger_fields) {
        const handlers = {
            onload_post_render(frm) { sapl_hr.lifecycle_checklist.preview(frm, table, template_field); },
            [template_field](frm) {
                if (frm._lc_setting) return;
                sapl_hr.lifecycle_checklist.preview(frm, table, template_field);
            },
        };
        for (const field of trigger_fields) {
            handlers[field] = (frm) => sapl_hr.lifecycle_checklist.preview(frm, table, template_field);
        }
        frappe.ui.form.on(doctype, handlers);
    },
    preview(frm, table, template_field) {
        if (!frm.is_new()) return;
        // A template the user picked is kept; one we picked is re-picked when the fields change
        const manual = frm.doc[template_field] && frm.doc[template_field] !== frm._lc_auto_template;
        const doc = Object.assign({}, frm.doc, { [table]: [] });
        if (!manual) doc[template_field] = null;
        frappe.call({
            method: 'sapl.assets.lifecycle_checklist.preview_checklist',
            args: { doc },
        }).then(async ({ message }) => {
            if (!message || !frm.is_new()) return;
            if (!manual) {
                frm._lc_auto_template = message.template;
                if ((frm.doc[template_field] || null) !== message.template) {
                    frm._lc_setting = true;
                    try {
                        await frm.set_value(template_field, message.template);
                    } finally {
                        frm._lc_setting = false;
                    }
                }
            }
            frm.clear_table(table);
            for (const row of message.rows) frm.add_child(table, row);
            frm.refresh_field(table);
        });
    },
    refresh(frm, table, template_field) {
        const grid = frm.fields_dict[table] && frm.fields_dict[table].grid;
        if (!grid) return;
        // Activities come from the template only
        grid.cannot_add_rows = true;
        grid.wrapper.find('.grid-add-row').hide();
        frm.set_df_property(table, 'cannot_add_rows', 1);

        const rows = frm.doc[table] || [];
        const state = frm.doc.workflow_state;
        const done = rows.filter((r) => ['Done', 'Not Applicable'].includes(r.status)).length;
        if (rows.length) {
            const pending = rows.filter((r) => r.stage === state && r.mandatory && !['Done', 'Not Applicable'].includes(r.status));
            const color = pending.length ? 'orange' : (done === rows.length ? 'green' : 'blue');
            frm.dashboard.add_indicator(__('Checklist {0}/{1}', [done, rows.length]), color);
            if (pending.length) {
                frm.dashboard.add_comment(
                    __('Complete before moving on from {0}: {1}', [__(state), pending.map((r) => frappe.utils.escape_html(r.activity_name)).join(', ')])
                        + ' ' + __('Use Checklist > Complete Activities, or the Process Checklist table below.'),
                    'orange', true
                );
            }
        }

        const closed = frm.doc.docstatus === 2 || ['Rejected', 'Cancelled'].includes(state);
        // Open activities of the stages reached so far (a stage's rows get a due date when it starts)
        const open_rows = rows.filter((r) => !['Done', 'Not Applicable'].includes(r.status) && (r.stage === state || r.due_date));
        if (!frm.is_new() && !closed && open_rows.length && frm.perm[0] && frm.perm[0].write) {
            frm.add_custom_button(__('Complete Activities'), () => sapl_hr.lifecycle_checklist.complete_dialog(frm, open_rows, state), __('Checklist'));
        }

        if (!frm.is_new() && !closed && frm.perm[0] && frm.perm[0].write) {
            frm.add_custom_button(__('Refresh from Template'), () => {
                frappe.call({
                    method: 'sapl.assets.lifecycle_checklist.refresh_from_template',
                    args: { doctype: frm.doctype, name: frm.doc.name },
                    freeze: true,
                }).then(({ message }) => {
                    frappe.show_alert({
                        message: message ? __('{0} activities added', [message]) : __('Checklist is already up to date'),
                        indicator: message ? 'green' : 'blue',
                    });
                    frm.reload_doc();
                });
            }, __('Checklist'));
        }
    },
    complete_dialog(frm, open_rows, state) {
        const label = (r) => {
            let text = frappe.utils.escape_html(r.activity_name);
            if (r.stage !== state) text += ` (${frappe.utils.escape_html(__(r.stage))})`;
            if (r.mandatory) text += ` <span class="text-danger">*</span>`;
            if (r.attachment_required && !r.attachment) text += ` <span class="text-muted">${__('needs an attachment in the table')}</span>`;
            return text;
        };
        const d = new frappe.ui.Dialog({
            title: __('Complete Checklist Activities'),
            fields: [
                {
                    fieldname: 'rows', fieldtype: 'MultiCheck', label: __('Activities'), columns: 1,
                    options: open_rows.map((r) => ({
                        label: label(r), value: r.name,
                        checked: r.stage === state && !(r.attachment_required && !r.attachment),
                    })),
                },
                { fieldname: 'status', fieldtype: 'Select', label: __('Mark as'), options: ['Done', 'Not Applicable'], default: 'Done' },
                { fieldname: 'remarks', fieldtype: 'Small Text', label: __('Remarks') },
            ],
            primary_action_label: __('Update'),
            primary_action(values) {
                if (!values.rows || !values.rows.length) {
                    frappe.msgprint(__('Select at least one activity'));
                    return;
                }
                frappe.call({
                    method: 'sapl.assets.lifecycle_checklist.complete_activities',
                    args: { doctype: frm.doctype, name: frm.doc.name, rows: values.rows, status: values.status, remarks: values.remarks },
                    freeze: true,
                }).then(({ message }) => {
                    d.hide();
                    frappe.show_alert({ message: __('{0} activities updated', [message || 0]), indicator: 'green' });
                    frm.reload_doc();
                });
            },
        });
        d.show();
    },
};
