// Extend existing Job Applicant list view settings
frappe.listview_settings['Job Applicant'] = Object.assign(
    frappe.listview_settings['Job Applicant'] || {},
    {
        // Fetch current_interview_round from the DB so it is available as a column
        add_fields: ['current_interview_round'],

        onload: function (list_view) {
            // Automatically hide applicants tagged as 'Archive' on list load,
            // unless the user has already applied explicit tag filters manually.
            var existing_tag_filter = list_view.filter_area.filter_list.get_filter('_user_tags');
            if (!existing_tag_filter) {
                list_view.filter_area.add(
                    'Job Applicant',
                    '_user_tags',
                    'not like',
                    '%Archive%'
                );
            }
        },
    }
);
