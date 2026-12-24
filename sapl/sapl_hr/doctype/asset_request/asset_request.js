{% include "sapl/public/js/lifecycle_checklist.js" %}
// Copyright (c) 2026, parag and contributors
const HINTS = {
    Requested: __('Waiting for approval by HR Manager.'),
    Approved: __('Approved. Create a Purchase Order (or an Asset directly), or issue a spare asset from stock and mark Received.'),
    Ordered: __('Ordered. Create the Asset when it arrives, set it in Asset Issued, then Mark Received.'),
    Received: __('Received. Issue it to the employee if not done yet.'),
    Rejected: __('This request was rejected.'),
};

frappe.ui.form.on('Asset Request', {
    setup(frm) {
        frm.set_query('item_code', () => ({
            filters: Object.assign({ is_fixed_asset: 1, disabled: 0 },
                frm.doc.asset_category ? { asset_category: frm.doc.asset_category } : {}),
        }));
        frm.set_query('replacing_asset', () => ({
            filters: Object.assign({ docstatus: 1 }, frm.doc.requested_by ? { custodian: frm.doc.requested_by } : {}),
        }));
        frm.set_query('asset', () => ({
            filters: Object.assign({ docstatus: 1, status: ['not in', ['Scrapped', 'Sold', 'Out of Order']] },
                frm.doc.asset_category ? { asset_category: frm.doc.asset_category } : {}),
        }));
    },

    refresh(frm) {
        const state = frm.doc.workflow_state;
        if (HINTS[state] && !frm.is_new()) {
            frm.dashboard.set_headline_alert(HINTS[state], state === 'Rejected' ? 'red' : 'blue');
        }
        if (frm.is_new() || !frm.perm[0]?.write) return;

        if (['Approved', 'Ordered'].includes(state)) {
            if (!frm.doc.purchase_order) {
                frm.add_custom_button(__('Purchase Order'), () => call(frm, 'create_purchase_order', 'Purchase Order'), __('Create'));
            }
            frm.add_custom_button(__('Asset'), () => make_asset(frm), __('Create'));
        }
        if (frm.doc.asset && !frm.doc.asset_movement && ['Approved', 'Ordered', 'Received'].includes(state)) {
            // Not needed when the asset was created with the requester as custodian
            frappe.db.get_value('Asset', frm.doc.asset, 'custodian').then(({ message }) => {
                if (message && message.custodian === frm.doc.requested_by) return;
                frm.add_custom_button(__('Issue to Employee'), () => call(frm, 'issue_asset', 'Asset Movement'), __('Create'));
            });
        }
    },

    item_code(frm) {
        if (!frm.doc.item_code) return;
        frappe.db.get_value('Item', frm.doc.item_code,
            ['asset_category', 'custom_ram', 'custom_storage_capacity', 'custom_windows_license', 'custom_other_hardware_specs'])
            .then(({ message: item }) => {
                if (!item) return;
                if (item.asset_category && !frm.doc.asset_category) frm.set_value('asset_category', item.asset_category);
                ['ram', 'storage_capacity', 'windows_license', 'other_hardware_specs'].forEach((f) => {
                    if (!frm.doc[f] && item[`custom_${f}`]) frm.set_value(f, item[`custom_${f}`]);
                });
            });
    },
});

function call(frm, method, doctype) {
    frappe.call({
        method: `sapl.sapl_hr.doctype.asset_request.asset_request.${method}`,
        args: { name: frm.doc.name },
        freeze: true,
    }).then(({ message }) => {
        if (message) frappe.set_route('Form', doctype, message);
    });
}

function make_asset(frm) {
    if (!frm.doc.item_code) {
        frappe.msgprint(__('Select the Item first.'));
        return;
    }
    frappe.new_doc('Asset', {
        item_code: frm.doc.item_code,
        company: frm.doc.company,
        purchase_date: frappe.datetime.get_today(),
        custom_asset_request: frm.doc.name,
        // The requester gets the asset: ERPNext issues it to the custodian when the Asset is submitted
        custodian: frm.doc.requested_by,
        custom_employee_name: frm.doc.employee_name,
        department: frm.doc.department,
        custom_ram: frm.doc.ram,
        custom_storage_capacity: frm.doc.storage_capacity,
        custom_windows_license: frm.doc.windows_license,
        custom_other_hardware_specs: frm.doc.other_hardware_specs,
    });
}

// Checklist from the Asset Lifecycle Template
frappe.ui.form.on('Asset Request', {
    refresh(frm) {
        sapl_hr.lifecycle_checklist.refresh(frm, 'lifecycle_checklist', 'lifecycle_template');
    },
});

sapl_hr.lifecycle_checklist.setup('Asset Request', 'lifecycle_checklist', 'lifecycle_template', ['request_type', 'company', 'asset_category', 'asset']);
