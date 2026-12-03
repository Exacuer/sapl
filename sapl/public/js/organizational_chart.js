// v15: replaces the HRMS Organizational Chart rendering with the Sapl tree.
// Appended to the HRMS page script via the `page_js` hook, so this on_page_load overrides the HRMS one.

// Loads the shared tree (org_chart_tree.js) into a page: `page_name` is HRMS's
// organizational-chart on v15 (page_js hook) or Sapl's sapl-org-chart on v16.
frappe.provide('sapl_hr');
sapl_hr.mount_org_chart = function (page_name) {
    frappe.pages[page_name].on_page_load = function (wrapper) {
        let page = frappe.ui.make_app_page({
            parent: wrapper,
            title: __('Organizational Chart'),
            single_column: true,
        });
        frappe.breadcrumbs.add('HR');
        frappe.require('/assets/sapl/js/org_chart_tree.js', () => {
            wrapper.sapl_org_chart = new sapl_hr.OrgChart(page);
            wrapper.sapl_org_chart.refresh();
        });
    };
    frappe.pages[page_name].on_page_show = function (wrapper) {
        wrapper.sapl_org_chart && wrapper.sapl_org_chart.refresh();
    };
};

sapl_hr.mount_org_chart('organizational-chart');
