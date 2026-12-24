{% include "sapl/public/js/report_asset_repair.js" %}

frappe.ui.form.on('Asset', {
    refresh(frm) {
        if (frm.doc.docstatus === 1) {
            frm.add_custom_button('Submit to Company', () => {
                let d = new frappe.ui.Dialog({
                    title: 'Return Asset to Company',
                    fields: [
                        {
                            fieldname: 'return_reason',
                            fieldtype: 'Link',
                            options: 'Return Reason',
                            label: 'Return Reason',
                            reqd: 1,
                            onchange() {
                                let is_other = d.get_value('return_reason') === 'Other';
                                d.set_df_property('description', 'hidden', is_other ? 0 : 1);
                                d.set_df_property('description', 'reqd', is_other ? 1 : 0);
                            }
                        },
                        {
                            fieldname: 'description',
                            fieldtype: 'Small Text',
                            label: 'Please specify reason',
                            hidden: 1
                        }
                    ],
                    primary_action_label: 'Create Draft',
                    primary_action(values) {
                        if (values.return_reason === 'Other' && !values.description) {
                            frappe.msgprint('Please enter a description for "Other".');
                            return;
                        }
                        frappe.call({
                            method: 'sapl.api.asset.submit_asset_to_company',
                            args: {
                                asset: frm.doc.name,
                                return_reason: values.return_reason,
                                description: values.description
                            },
                            freeze: true,
                            freeze_message: 'Creating Asset Movement...',
                            callback(r) {
                                if (!r.exc && r.message) {
                                    d.hide();
                                    frappe.set_route('Form', 'Asset Movement', r.message);
                                }
                            }
                        });
                    }
                });
                d.show();
            }, __('Manage'));
        }
    }
});
// Hardware configuration & Purchase Date defaults from the Item master
frappe.ui.form.on('Asset', {
    item_code(frm) {
        if (!frm.doc.item_code) return;
        frappe.db.get_value('Item', frm.doc.item_code, 'custom_purchase_date').then(({ message }) => {
            if (message && message.custom_purchase_date && !frm.doc.purchase_date) {
                frm.set_value('purchase_date', message.custom_purchase_date);
            }
        });
    },
    asset_category(frm) {
        // asset_category is itself fetched from the Item, so refresh the dependent flag explicitly
        if (!frm.doc.asset_category) {
            frm.set_value('custom_track_hardware_configuration', 0);
            return;
        }
        frappe.db.get_value('Asset Category', frm.doc.asset_category, 'custom_track_hardware_configuration')
            .then(({ message }) => {
                frm.set_value('custom_track_hardware_configuration', (message && message.custom_track_hardware_configuration) ? 1 : 0);
            });
    },
});

// Purchase Receipt / Purchase Invoice are optional for us.
// ERPNext's toggle_reference_doc marks both as required on new assets; this handler
// runs right after it (same trigger) and removes the requirement again.
frappe.ui.form.on('Asset', {
    toggle_reference_doc(frm) {
        ['purchase_receipt', 'purchase_invoice'].forEach((field) => frm.toggle_reqd(field, 0));
    },
});

// Repairs: "Report Repair" button and an alert while a repair is open
frappe.ui.form.on('Asset', {
    refresh(frm) {
        if (frm.doc.docstatus !== 1 || ['Scrapped', 'Sold'].includes(frm.doc.status)) return;

        frappe.call({
            method: 'sapl.api.asset_repair.get_open_repair',
            args: { asset: frm.doc.name },
        }).then(({ message: repair }) => {
            if (repair) {
                const since = frappe.datetime.str_to_user(repair.failure_date).split(' ')[0];
                let msg = __('In repair ({0}) since {1}', [repair.workflow_state, since]);
                if (repair.custom_vendor) msg += __(', with {0}', [repair.custom_vendor]);
                if (repair.custom_expected_return_date) {
                    msg += __(', expected back {0}', [frappe.datetime.str_to_user(repair.custom_expected_return_date)]);
                }
                frm.dashboard.set_headline_alert(
                    `<a href="${frappe.utils.get_form_link('Asset Repair', repair.name)}">${frappe.utils.escape_html(msg)} →</a>`,
                    'orange'
                );
                frm.add_custom_button(__('Open Repair'), () => frappe.set_route('Form', 'Asset Repair', repair.name), __('Manage'));
            } else {
                frm.add_custom_button(__('Report Repair'), () => sapl_hr.report_asset_repair(frm.doc.name), __('Manage'));
            }
        });
    },
});

// Lifecycle stepper (clickable) + "Request Disposal" + "View History"
frappe.ui.form.on('Asset', {
    refresh(frm) {
        if (frm.is_new()) return;
        frm.add_custom_button(__('View History'), () => open_asset_history(frm.doc.name));
        // Saving a new asset refreshes the form twice in a row; only the latest call renders
        const call_id = (frm._sapl_lc_call = (frm._sapl_lc_call || 0) + 1);
        frappe.call({
            method: 'sapl.api.asset_lifecycle.get_lifecycle',
            args: { asset: frm.doc.name },
        }).then(({ message }) => {
            if (!message || call_id !== frm._sapl_lc_call) return;
            render_lifecycle(frm, message);
            if (frm.doc.docstatus === 1 && !message.disposal && !['Scrapped', 'Sold'].includes(frm.doc.status)) {
                frm.add_custom_button(__('Request Disposal'), () => {
                    frappe.new_doc('Asset Disposal Request', { asset: frm.doc.name });
                }, __('Manage'));
            }
        });
    },
});

function open_asset_history(asset) {
    frappe.route_options = { asset };
    frappe.set_route('asset-history');
}

function render_lifecycle(frm, lc) {
    const esc = frappe.utils.escape_html;
    const fmt = (d) => (d ? frappe.datetime.str_to_user(String(d)).split(' ')[0] : '');
    const disposed = ['Scrapped', 'Sold'].includes(frm.doc.status);
    const open_form = (doctype, name) => () => frappe.set_route('Form', doctype, name);

    // state: done | active | warn | todo
    const steps = [
        {
            label: __('Requested'),
            state: lc.request ? 'done' : 'todo',
            detail: lc.request ? esc(lc.request.name) : __('No request'),
            sub: lc.request ? esc(sapl_lc_sub(lc.request)) : '',
            action: lc.request ? open_form('Asset Request', lc.request.name) : null,
            hint: lc.request ? __('Open Asset Request') : '',
        },
        {
            label: __('Purchased'),
            state: frm.doc.purchase_date ? 'done' : 'todo',
            detail: fmt(frm.doc.purchase_date) || __('Not recorded'),
            sub: esc([frm.doc.custom_vendor_name, frm.doc.custom_invoice_no && __('Bill {0}', [frm.doc.custom_invoice_no])]
                .filter(Boolean).join(' · ') || frm.doc.purchase_receipt || frm.doc.purchase_invoice || frm.doc.supplier || ''),
            action: frm.doc.purchase_receipt ? open_form('Purchase Receipt', frm.doc.purchase_receipt)
                : frm.doc.purchase_invoice ? open_form('Purchase Invoice', frm.doc.purchase_invoice)
                : () => frm.scroll_to_field('purchase_date'),
            hint: frm.doc.purchase_receipt || frm.doc.purchase_invoice ? __('Open purchase document') : __('Go to purchase details'),
        },
        {
            label: __('In Use'),
            state: disposed ? 'done' : (frm.doc.custodian ? 'active' : 'todo'),
            detail: frm.doc.custodian ? esc(frm.doc.custom_employee_name || frm.doc.custodian)
                : (frm.doc.custom_is_spare_asset ? __('Spare stock') : __('Not assigned')),
            sub: [lc.issued_on ? __('since {0}', [fmt(lc.issued_on)]) : '',
                lc.movements ? __('{0} movements', [lc.movements]) : ''].filter(Boolean).join(' · '),
            action: () => open_asset_history(frm.doc.name),
            hint: __('See all movements and holders'),
        },
        {
            label: __('Repairs'),
            state: lc.repairs.open ? 'warn' : (lc.repairs.total ? 'done' : 'todo'),
            detail: lc.repairs.open ? __('In repair') : (lc.repairs.total ? __('{0} completed', [lc.repairs.total]) : __('None')),
            sub: lc.repairs.open ? esc(sapl_lc_sub(lc.repairs.open)) : '',
            action: lc.repairs.open ? open_form('Asset Repair', lc.repairs.open.name)
                : lc.repairs.total ? () => frappe.set_route('List', 'Asset Repair', { asset: frm.doc.name })
                : (frm.doc.docstatus === 1 && window.sapl_hr && sapl_hr.report_asset_repair
                    ? () => sapl_hr.report_asset_repair(frm.doc.name) : null),
            hint: lc.repairs.open ? __('Open the repair') : (lc.repairs.total ? __('See repair history') : __('Report a repair')),
        },
        {
            label: __('Disposed'),
            state: disposed ? 'done' : (lc.disposal ? 'warn' : 'todo'),
            detail: disposed ? esc(__(frm.doc.status)) : (lc.disposal ? __('Requested') : __('Active')),
            sub: disposed ? fmt(frm.doc.disposal_date) : (lc.disposal ? esc(sapl_lc_sub(lc.disposal)) : ''),
            action: lc.disposal ? open_form('Asset Disposal Request', lc.disposal.name)
                : (frm.doc.journal_entry_for_scrap ? open_form('Journal Entry', frm.doc.journal_entry_for_scrap) : null),
            hint: lc.disposal ? __('Open disposal request') : '',
        },
    ];

    // Only show the stages this asset has actually reached
    const shown = steps.filter((s) => s.state !== 'todo');
    const icon = { done: 'tick', active: 'users', warn: 'tool', todo: '' };
    const html = `
    <div class="sapl-lc">
        <div class="sapl-lc-steps">
        ${shown.length ? '' : `<div class="sapl-lc-empty">${__('No lifecycle activity yet')}</div>`}
        ${shown.map((s, i) => `
            <div class="sapl-lc-step ${s.state} ${s.action ? 'clickable' : ''}" data-step="${i}" title="${esc(s.hint || '')}">
                <div class="sapl-lc-track">
                    <span class="sapl-lc-line left ${i === 0 ? 'hidden' : ''}"></span>
                    <span class="sapl-lc-dot">${icon[s.state] ? frappe.utils.icon(icon[s.state], 'xs') : i + 1}</span>
                    <span class="sapl-lc-line right ${i === shown.length - 1 ? 'hidden' : ''}"></span>
                </div>
                <div class="sapl-lc-label">${s.label}</div>
                <div class="sapl-lc-detail">${s.detail}</div>
                ${s.sub ? `<div class="sapl-lc-sub">${s.sub}</div>` : ''}
            </div>`).join('')}
        </div>
        <div class="sapl-lc-footer">
            <a class="sapl-lc-history">${__('View full history')} →</a>
        </div>
    </div>`;

    sapl_lc_style();
    // re-rendered on every refresh; a card moved out of the dashboard is not cleared by it
    frm.layout.wrapper.find('.sapl-lc-host').remove();
    frm.layout.wrapper.find('.form-dashboard-section.sapl-lc-section').remove();
    const $section = frm.dashboard.add_section(html, __('Lifecycle'), 'sapl-lc-section');
    sapl_lc_place(frm, $section);
    $section.find('.sapl-lc-step.clickable').on('click', function () {
        const step = shown[Number($(this).attr('data-step'))];
        step.action && step.action();
    });
    $section.find('.sapl-lc-history').on('click', () => open_asset_history(frm.doc.name));
    frm.dashboard.show();
}

// v15's Asset form has no tabs, so the form dashboard (and this card) is at the top.
// ERPNext v16 added tabs and shows the dashboard only in the Connections tab, which hid
// the card; move it to the top of the first tab instead.
function sapl_lc_place(frm, $body) {
    const first_tab = frm.layout.tabs && frm.layout.tabs.length && frm.layout.tabs[0].wrapper;
    const $dashboard = frm.dashboard.parent;
    if (!first_tab || $.contains(first_tab[0], $dashboard[0])) return;
    // keep the dashboard's card styling by hosting the section in a form-dashboard wrapper
    const $host = $('<div class="form-dashboard visible-section sapl-lc-host"></div>').prependTo(first_tab);
    $body.closest('.form-dashboard-section').appendTo($host);
}

// Workflow state plus checklist progress, e.g. "Approved · checklist 2/5"
function sapl_lc_sub(row) {
    const state = __(row.workflow_state || '');
    return row.checklist ? `${state} · ${__('checklist {0}', [row.checklist])}` : state;
}

function sapl_lc_style() {
    if (document.getElementById('sapl-lc-style')) return;
    $('<style id="sapl-lc-style"></style>').text(`
    .sapl-lc-steps { display:flex; gap:0; overflow-x:auto; padding-bottom:4px; }
    .sapl-lc-step { flex:1 1 0; min-width:130px; text-align:center; padding:6px 6px 10px; border-radius:10px; transition:background .15s; }
    .sapl-lc-step.clickable { cursor:pointer; }
    .sapl-lc-step.clickable:hover { background:var(--bg-light-gray, var(--subtle-fg)); }
    .sapl-lc-track { display:flex; align-items:center; margin-bottom:8px; }
    .sapl-lc-line { flex:1; height:2px; background:var(--border-color); }
    .sapl-lc-line.hidden { visibility:hidden; }
    .sapl-lc-dot { flex:none; width:28px; height:28px; border-radius:50%; display:flex; align-items:center; justify-content:center;
        font-size:12px; font-weight:600; border:2px solid var(--border-color); background:var(--card-bg); color:var(--text-muted); }
    .sapl-lc-dot svg { width:14px; height:14px; }
    .sapl-lc-step.done .sapl-lc-dot { background:var(--green-500); border-color:var(--green-500); color:#fff; }
    .sapl-lc-step.done .sapl-lc-dot svg { stroke:#fff; }
    .sapl-lc-step.active .sapl-lc-dot { background:var(--blue-500); border-color:var(--blue-500); color:#fff; box-shadow:0 0 0 4px var(--blue-100, rgba(59,130,246,.15)); }
    .sapl-lc-step.active .sapl-lc-dot svg, .sapl-lc-step.warn .sapl-lc-dot svg { stroke:#fff; }
    .sapl-lc-step.warn .sapl-lc-dot { background:var(--orange-500); border-color:var(--orange-500); color:#fff; box-shadow:0 0 0 4px var(--orange-100, rgba(249,115,22,.15)); }
    .sapl-lc-step.done .sapl-lc-line.right, .sapl-lc-step.done + .sapl-lc-step .sapl-lc-line.left { background:var(--green-500); }
    .sapl-lc-label { font-size:11px; text-transform:uppercase; letter-spacing:.05em; color:var(--text-muted); }
    .sapl-lc-detail { font-size:13px; font-weight:500; margin-top:2px; color:var(--text-color); }
    .sapl-lc-step.warn .sapl-lc-detail { color:var(--orange-600, var(--orange-500)); }
    .sapl-lc-sub { font-size:11px; color:var(--text-muted); margin-top:1px; }
    .sapl-lc-steps { justify-content:center; }
    .sapl-lc-step { max-width:260px; }
    .sapl-lc-empty { color:var(--text-muted); font-size:13px; padding:8px 0; }
    .sapl-lc-footer { text-align:right; margin-top:2px; }
    .sapl-lc-history { font-size:12px; cursor:pointer; }
    `).appendTo('head');
}

// Manage menu: drop ERPNext actions that bypass Sapl's processes
// - Repair Asset: duplicate of "Report Repair" (asset_repair workflow + checklist)
// - Scrap Asset / Sell Asset: disposal goes through the approved Asset Disposal Request
// Accounting actions stay for accounts users only.
frappe.ui.form.on('Asset', {
    refresh(frm) {
        if (frm.doc.docstatus !== 1) return;
        ['Repair Asset', 'Scrap Asset', 'Sell Asset'].forEach((label) => frm.remove_custom_button(label, 'Manage'));
        const accounts = ['Accounts User', 'Accounts Manager', 'System Manager'].some((r) => frappe.user.has_role(r));
        if (!accounts) {
            ['Split Asset', 'Adjust Asset Value', 'Create Depreciation Entry', 'View General Ledger']
                .forEach((label) => frm.remove_custom_button(label, 'Manage'));
        }
    },
});
