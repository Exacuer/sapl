// Checklist from an Asset Lifecycle Template (Asset Request, Asset Repair, Asset Disposal Request).
// Included from each form script; see sapl/lifecycle_checklist.py.
frappe.provide('sapl_hr');

sapl_hr.lifecycle_checklist = {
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
                    __('Complete before moving on from {0}: {1}', [__(state), pending.map((r) => frappe.utils.escape_html(r.activity_name)).join(', ')]),
                    'orange', true
                );
            }
        }

        const closed = frm.doc.docstatus === 2 || ['Rejected', 'Cancelled'].includes(state);
        if (!frm.is_new() && !closed && frm.perm[0] && frm.perm[0].write) {
            frm.add_custom_button(__('Refresh from Template'), () => {
                frappe.call({
                    method: 'sapl.lifecycle_checklist.refresh_from_template',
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
};
