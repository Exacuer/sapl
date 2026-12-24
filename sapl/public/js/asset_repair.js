{% include "sapl/public/js/lifecycle_checklist.js" %}
frappe.ui.form.on('Asset Repair', {
    setup(frm) {
        frm.set_query('custom_standby_asset', () => ({
            filters: { custom_is_spare_asset: 1, docstatus: 1, name: ['!=', frm.doc.asset || ''] },
        }));
    },
    refresh(frm) {
        const hints = {
            'Reported': __('Waiting for approval by HR Manager.'),
            'Approved': __('Approved. Send it to a vendor or start an in-house repair.'),
            'Sent to Vendor': __('With vendor. Mark as Repaired once it is back and tested.'),
            'Under Repair': __('In-house repair in progress. Mark as Repaired once tested.'),
            'Rejected': __('This repair request was rejected.'),
        };
        const hint = hints[frm.doc.workflow_state];
        if (hint && !frm.is_new()) {
            frm.dashboard.set_headline_alert(hint, frm.doc.workflow_state === 'Rejected' ? 'red' : 'blue');
        }
    },
});

// Checklist from the Asset Lifecycle Template
frappe.ui.form.on('Asset Repair', {
    refresh(frm) {
        sapl_hr.lifecycle_checklist.refresh(frm, 'custom_lifecycle_checklist', 'custom_lifecycle_template');
    },
});

sapl_hr.lifecycle_checklist.setup('Asset Repair', 'custom_lifecycle_checklist', 'custom_lifecycle_template', ['asset', 'company', 'custom_repair_type']);
