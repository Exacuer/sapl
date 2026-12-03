// Shared "Report a Repair" dialog — included in asset.js and asset_repair_list.js
frappe.provide('sapl_hr');

sapl_hr.report_asset_repair = function (asset) {
    const d = new frappe.ui.Dialog({
        title: __('Report a Repair'),
        fields: [
            {
                fieldname: 'asset', fieldtype: 'Link', options: 'Asset', label: __('Asset'),
                reqd: 1, default: asset, read_only: asset ? 1 : 0,
                get_query: () => ({ query: 'sapl.api.asset_repair.asset_query' }),
                description: asset ? '' : __('Only assets assigned to you are listed'),
            },
            {
                fieldname: 'repair_type', fieldtype: 'Select', label: __('Repair Type'), reqd: 1,
                options: ['', 'Hardware', 'Software', 'Physical Damage', 'Other'],
            },
            { fieldtype: 'Column Break' },
            {
                fieldname: 'priority', fieldtype: 'Select', label: __('Priority'), default: 'Medium',
                options: ['Low', 'Medium', 'High', 'Critical'],
            },
            { fieldtype: 'Section Break' },
            {
                fieldname: 'description', fieldtype: 'Small Text', label: __('What is the problem?'), reqd: 1,
            },
        ],
        primary_action_label: __('Report'),
        primary_action(values) {
            frappe.call({
                method: 'sapl.api.asset_repair.report_repair',
                args: values,
                freeze: true,
                freeze_message: __('Reporting repair...'),
                callback(r) {
                    if (r.exc || !r.message) return;
                    d.hide();
                    frappe.show_alert({ message: __('Repair {0} reported and sent for approval', [r.message]), indicator: 'green' });
                    frappe.set_route('Form', 'Asset Repair', r.message);
                },
            });
        },
    });
    d.show();
};
