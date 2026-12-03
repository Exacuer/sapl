frappe.ui.form.on('Asset Movement', {
    refresh(frm) {
        set_return_fields(frm);
    },
    purpose(frm) {
        frm.set_value('custom_is_return', frm.doc.purpose === 'Return to Company' ? 1 : 0);
        set_return_fields(frm);
    }
});

// Return to Company: employee hands the asset back, custodian is cleared.
// From Employee / Source Location come from the asset; there is no To Employee.
function set_return_fields(frm) {
    if (frm.doc.purpose !== 'Return to Company') return;

    const props = {
        target_location: { read_only: 0, reqd: 0 },
        source_location: { read_only: 1, reqd: 0 },
        from_employee: { read_only: 1, reqd: 0 },
        to_employee: { read_only: 1, reqd: 0 },
    };
    Object.entries(props).forEach(([fieldname, values]) => {
        Object.entries(values).forEach(([property, value]) => {
            frm.fields_dict['assets'].grid.update_docfield_property(fieldname, property, value);
        });
    });
    frm.refresh_field('assets');
}
