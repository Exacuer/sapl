{% include "sapl/public/js/lifecycle_checklist.js" %}
// Copyright (c) 2026, parag and contributors
const HINTS = {
    Requested: __('Waiting for approval by HR Manager.'),
    Approved: __('Approved. Collect the asset, wipe data, complete the checklist, then Mark Disposed.'),
    Disposed: __('Disposed.'),
    Rejected: __('This disposal request was rejected.'),
};

frappe.ui.form.on('Asset Disposal Request', {
    setup(frm) {
        frm.set_query('asset', () => ({
            filters: { docstatus: 1, status: ['not in', ['Scrapped', 'Sold', 'Capitalized', 'Decapitalized']] },
        }));
    },
    refresh(frm) {
        const state = frm.doc.workflow_state;
        if (HINTS[state] && !frm.is_new()) {
            const extra = state === 'Approved' && frm.doc.disposal_type === 'Sell'
                ? ' ' + __('For a sale, create and submit the Sales Invoice first.') : '';
            frm.dashboard.set_headline_alert(HINTS[state] + extra, state === 'Rejected' ? 'red' : 'blue');
        }
        if (state === 'Approved' && frm.doc.disposal_type === 'Sell' && !frm.doc.sales_invoice && frm.perm[0]?.write) {
            frm.add_custom_button(__('Sales Invoice'), () => {
                frappe.call({
                    method: 'sapl.sapl_hr.doctype.asset_disposal_request.asset_disposal_request.create_sales_invoice',
                    args: { name: frm.doc.name },
                    freeze: true,
                }).then(({ message }) => message && frappe.set_route('Form', 'Sales Invoice', message));
            }, __('Create'));
        }
    },
});

// Checklist from the Asset Lifecycle Template
frappe.ui.form.on('Asset Disposal Request', {
    refresh(frm) {
        sapl_hr.lifecycle_checklist.refresh(frm, 'lifecycle_checklist', 'lifecycle_template');
    },
});

sapl_hr.lifecycle_checklist.setup('Asset Disposal Request', 'lifecycle_checklist', 'lifecycle_template', ['disposal_type', 'company', 'asset_category', 'asset']);
