// Copyright (c) 2026, hybrowlabs and contributors
// Form I - Employee Register. The Excel download follows the prescribed Form I layout.

frappe.query_reports['Employee Register'] = {
    filters: [
        {
            fieldname: 'company',
            label: __('Company'),
            fieldtype: 'Link',
            options: 'Company',
            reqd: 1,
            default: frappe.defaults.get_user_default('Company'),
        },
        {
            fieldname: 'status',
            label: __('Status'),
            fieldtype: 'Select',
            options: ['', 'Active', 'Inactive', 'Suspended', 'Left'],
        },
        {
            fieldname: 'department',
            label: __('Department'),
            fieldtype: 'Link',
            options: 'Department',
        },
        {
            fieldname: 'employment_type',
            label: __('Employment Type'),
            fieldtype: 'Link',
            options: 'Employment Type',
        },
        {
            fieldname: 'employee',
            label: __('Employee'),
            fieldtype: 'Link',
            options: 'Employee',
        },
    ],

    onload(report) {
        report.page.add_inner_button(__('Download Form I (Excel)'), () => {
            const filters = report.get_filter_values(true);
            if (!filters) return;
            const url = '/api/method/sapl.hr.employee_register.download_form_i?filters='
                + encodeURIComponent(JSON.stringify(filters));
            window.open(url);
        });
    },
};
