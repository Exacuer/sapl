{% include "sapl/public/js/report_asset_repair.js" %}

frappe.listview_settings['Asset Repair'] = frappe.listview_settings['Asset Repair'] || {};
Object.assign(frappe.listview_settings['Asset Repair'], {
    add_fields: ['workflow_state', 'custom_priority'],
    onload(listview) {
        listview.page.add_inner_button(__('Report a Repair'), () => sapl_hr.report_asset_repair());
    },
});
