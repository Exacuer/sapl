// Copyright (c) 2026, parag and contributors
frappe.ui.form.on('Asset Lifecycle Template', {
    setup(frm) {
        frm.set_query('stage', 'activities', () => ({
            filters: { name: ['in', frm._lc_stages || []] },
        }));
    },
    refresh(frm) {
        load_process_options(frm);
        if (!frm.is_new()) {
            const doctype = { Purchase: 'Asset Request', Repair: 'Asset Repair', Disposal: 'Asset Disposal Request' }[frm.doc.process_type];
            const field = doctype === 'Asset Repair' ? 'custom_lifecycle_template' : 'lifecycle_template';
            if (doctype) {
                frm.add_custom_button(__('Documents using this Template'), () => {
                    frappe.set_route('List', doctype, { [field]: frm.doc.name });
                });
            }
        }
        frm.set_intro(__('Changes apply to new documents. Open documents keep their checklist until someone uses Refresh from Template.'), 'blue');
    },
    process_type(frm) {
        frm.set_value('sub_type', '');
        load_process_options(frm);
    },
});

function load_process_options(frm) {
    if (!frm.doc.process_type) return;
    frappe.call({
        method: 'sapl.assets.lifecycle_checklist.get_process_options',
        args: { process_type: frm.doc.process_type },
    }).then(({ message }) => {
        frm._lc_stages = message.stages;
        frm.set_df_property('sub_type', 'options', [''].concat(message.sub_types));
        frm.fields_dict.activities.grid.update_docfield_property(
            'stage', 'description',
            __('Stages: {0}', [message.stages.join(' → ')])
        );
    });
}
