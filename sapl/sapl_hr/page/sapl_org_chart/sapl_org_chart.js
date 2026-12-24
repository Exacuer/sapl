// v16: HRMS's organizational-chart is a Frappe UI app there, so Sapl's tree lives on this page
// and the HR Setup sidebar points here (sapl.setup.defaults.use_sapl_org_chart_in_sidebar).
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

sapl_hr.mount_org_chart('sapl-org-chart');
