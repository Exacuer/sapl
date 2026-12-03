// Extend existing Interview list view settings (HRMS sets the indicator)
frappe.listview_settings['Interview'] = Object.assign(
    frappe.listview_settings['Interview'] || {},
    {
        onload: function (list_view) {
            sapl_hr_add_position_filter(list_view);
        },

        refresh: function (list_view) {
            // Keep the dropdown in sync when the filter pill is removed manually
            var control = list_view.sapl_position_control;
            if (control && control.get_value() &&
                !list_view.filter_area.filter_list.get_filter('custom_job_title_')) {
                control.set_value('');
            }
        },
    }
);

// Position dropdown replacing the free-text "Job Title" filter. One position can
// be stored under several spellings, so selecting it applies an "in" filter on
// all of them.
function sapl_hr_add_position_filter(list_view) {
    if (list_view.sapl_position_control) return;

    var text_filter = list_view.page.fields_dict.custom_job_title_;
    if (text_filter) {
        text_filter.$wrapper.hide();
    }

    var positions = {};
    var control = frappe.ui.form.make_control({
        parent: list_view.filter_area.standard_filters_wrapper,
        df: {
            fieldtype: 'Autocomplete',
            fieldname: 'sapl_position',
            label: __('Position'),
            placeholder: __('Position'),
            input_class: 'input-xs',
            options: [],
            change: function () {
                apply(control.get_value());
            },
        },
        // Placeholder only, no label above the input (same as standard filters)
        only_input: true,
    });
    control.refresh();
    // Twice the width of a standard filter: position names are long
    control.$wrapper.addClass('col-md-4').attr('title', __('Position'));
    control.$input.attr('placeholder', __('Position'));
    if (text_filter) {
        // Take the hidden "Job Title" filter's place
        control.$wrapper.insertAfter(text_filter.$wrapper);
    }
    // Let the suggestion list grow wider than the input for long names
    control.$wrapper.addClass('sapl-position-filter');
    if (!document.getElementById('sapl-position-filter-style')) {
        $('<style id="sapl-position-filter-style">')
            .text('.sapl-position-filter .awesomplete > ul { min-width: 100%; width: max-content; max-width: 480px; }')
            .appendTo('head');
    }
    list_view.sapl_position_control = control;

    frappe.call({
        method: 'sapl.api.interview.get_position_options',
        callback: function (r) {
            var options = (r.message || []).map(function (o) {
                positions[o.value] = o.values;
                return { label: o.label + ' (' + o.count + ')', value: o.value };
            });
            control.set_data(options);
        },
    });

    function apply(key) {
        var filter_area = list_view.filter_area;
        var existing = filter_area.filter_list.get_filter('custom_job_title_');
        if (existing) existing.remove();
        if (text_filter) text_filter.set_value('');

        if (key && positions[key]) {
            filter_area.add('Interview', 'custom_job_title_', 'in', positions[key]);
        } else {
            filter_area.filter_list.apply();
        }
    }
}
