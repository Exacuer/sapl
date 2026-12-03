// Asset History: one asset's full journey, or the movement register across all assets.
// Open with /app/asset-history?asset=<Asset ID> to jump straight to an asset.

const AH_API = 'sapl.api.asset_history';

const AH_KIND = {
    request: { color: 'var(--blue-500)', icon: 'file', label: __('Request') },
    purchase: { color: 'var(--green-500)', icon: 'buying', label: __('Purchase') },
    created: { color: 'var(--gray-500)', icon: 'add', label: __('Created') },
    movement: { color: 'var(--blue-500)', icon: 'move', label: __('Movement') },
    repair: { color: 'var(--orange-500)', icon: 'tool', label: __('Repair') },
    repaired: { color: 'var(--green-500)', icon: 'tick', label: __('Repaired') },
    disposal: { color: 'var(--red-500)', icon: 'delete', label: __('Disposal') },
    disposed: { color: 'var(--red-500)', icon: 'close', label: __('Disposed') },
    checklist: { color: 'var(--cyan-500)', icon: 'tick', label: __('Checklist') },
};
const AH_PURPOSE_COLOR = {
    'Issue': 'green',
    'Receipt': 'gray',
    'Transfer': 'blue',
    'Transfer and Issue': 'blue',
    'Return to Company': 'orange',
    'Scrapped': 'red',
    'Sold': 'purple',
};

frappe.pages['asset-history'].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({ parent: wrapper, title: __('Asset History'), single_column: true });
    frappe.breadcrumbs.add('Assets');
    ah_inject_style();
    wrapper.asset_history = new AssetHistory(page, wrapper);
};

frappe.pages['asset-history'].on_page_show = function (wrapper) {
    const from_form = frappe.route_options && frappe.route_options.asset;
    frappe.route_options = null;
    if (from_form) {
        wrapper.asset_history.fields.asset.set_value(from_form);
    } else {
        wrapper.asset_history.sync_from_url();
    }
};

class AssetHistory {
    constructor(page, wrapper) {
        this.page = page;
        this.wrapper = wrapper;
        this.start = 0;
        this.rows = [];
        this.$body = $('<div class="ah-root"></div>').appendTo(page.main);
        this.make_filters();
        this.page.set_secondary_action(__('Refresh'), () => this.refresh(), 'refresh');
        // Browser Back / Forward between the movement list and an asset's history
        window.addEventListener('popstate', () => {
            if (window.location.pathname.replace(/\/$/, '') === '/app/asset-history') this.sync_from_url();
        });
        // First load keeps the URL untouched; on_page_show then applies ?asset= from it
        this.from_history = true;
        this.refresh();
        this.from_history = false;
    }

    sync_from_url() {
        const asset = new URLSearchParams(window.location.search).get('asset') || '';
        if ((this.fields.asset.get_value() || '') === asset) return;
        this.from_history = true;
        Promise.resolve(this.fields.asset.set_value(asset)).finally(() => {
            this.from_history = false;
        });
    }

    make_filters() {
        const on_change = () => this.refresh();
        const f = (df) => this.page.add_field(Object.assign({ change: on_change }, df));
        this.fields = {
            asset: f({ fieldname: 'asset', label: __('Asset'), fieldtype: 'Link', options: 'Asset' }),
            employee: f({ fieldname: 'employee', label: __('Employee'), fieldtype: 'Link', options: 'Employee' }),
            asset_category: f({ fieldname: 'asset_category', label: __('Category'), fieldtype: 'Link', options: 'Asset Category' }),
            location: f({ fieldname: 'location', label: __('Location'), fieldtype: 'Link', options: 'Location' }),
            purpose: f({
                fieldname: 'purpose', label: __('Movement Type'), fieldtype: 'Select',
                options: ['', 'Issue', 'Receipt', 'Transfer', 'Transfer and Issue', 'Return to Company', 'Scrapped', 'Sold'],
            }),
            from_date: f({ fieldname: 'from_date', label: __('From'), fieldtype: 'Date' }),
            to_date: f({ fieldname: 'to_date', label: __('To'), fieldtype: 'Date' }),
        };
    }

    values() {
        const out = {};
        Object.entries(this.fields).forEach(([k, field]) => {
            const v = field.get_value();
            if (v) out[k] = v;
        });
        return out;
    }

    refresh() {
        const asset = this.fields.asset.get_value();
        // Keep the URL shareable
        const url = asset ? `/app/asset-history?asset=${encodeURIComponent(asset)}` : '/app/asset-history';
        // Each view gets its own history entry so the browser Back button returns to the list;
        // when the change itself came from Back / Forward, just keep the URL as it is
        if (window.location.pathname + window.location.search !== url && !this.from_history) {
            window.history.pushState(null, '', url);
        }

        ['employee', 'asset_category', 'location', 'purpose', 'from_date', 'to_date'].forEach((k) =>
            this.fields[k].$wrapper.toggle(!asset));
        return asset ? this.load_asset(asset) : this.load_register(true);
    }

    // ---------------------------------------------------------------- single asset
    load_asset(asset) {
        this.$body.html(ah_loading());
        frappe.call({ method: `${AH_API}.get_asset_history`, args: { asset } }).then(({ message }) => {
            if (message) this.render_asset(message);
        });
    }

    render_asset({ header: h, events, custody, counts }) {
        const esc = frappe.utils.escape_html;
        const money = (v) => (v ? format_currency(v) : '—');
        const date = (d) => (d ? frappe.datetime.str_to_user(String(d)).split(' ')[0] : '—');
        const age = h.purchase_date ? ah_age(h.purchase_date) : '—';
        const warranty_left = h.warranty_end ? frappe.datetime.get_day_diff(h.warranty_end, frappe.datetime.get_today()) : null;
        const config = [['RAM', h.ram], ['Storage', h.storage], ['Windows', h.windows_license], ['Other', h.other_specs]]
            .filter(([, v]) => v);

        this.$body.html(`
            <div class="ah-back"><a class="ah-link" data-action="back">← ${__('All movements')}</a></div>

            <div class="ah-card ah-header">
                <div class="ah-header-main">
                    <div class="ah-title">${esc(h.asset_name || h.name)}
                        <span class="indicator-pill ${ah_status_color(h.status)}">${esc(__(h.status))}</span>
                        ${h.is_spare ? `<span class="indicator-pill blue">${__('Spare')}</span>` : ''}
                    </div>
                    <div class="ah-sub">
                        <a href="/app/asset/${encodeURIComponent(h.name)}">${esc(h.name)}</a>
                        · ${esc(h.asset_category || '')}
                        ${h.item_name ? ` · ${esc(h.item_name)}` : ''}
                        ${h.barcode ? ` · ${__('Barcode')} ${esc(h.barcode)}` : ''}
                    </div>
                    ${config.length ? `<div class="ah-config">${config.map(([k, v]) =>
                        `<span class="ah-chip"><b>${k}</b> ${esc(v)}</span>`).join('')}</div>` : ''}
                </div>
                <div class="ah-facts">
                    ${ah_fact(__('With'), h.custodian
                        ? `<a href="/app/employee/${encodeURIComponent(h.custodian)}">${esc(h.custodian_name || h.custodian)}</a>`
                        : (h.is_spare ? __('Spare stock') : __('Company')))}
                    ${ah_fact(__('Location'), esc(h.location || '—'))}
                    ${ah_fact(__('Purchased'), `${date(h.purchase_date)} <span class="text-muted">(${age})</span>`)}
                    ${ah_fact(__('Cost / Book Value'), `${money(h.gross_purchase_amount)} / ${money(h.value_after_depreciation)}`)}
                    ${ah_fact(__('Warranty'), h.warranty_end
                        ? `${date(h.warranty_end)} <span class="${warranty_left < 0 ? 'text-danger' : 'text-muted'}">(${warranty_left < 0 ? __('expired') : __('{0} days left', [warranty_left])})</span>`
                        : '—')}
                </div>
            </div>

            <div class="ah-stats">
                ${ah_stat(counts.movements, __('Movements'))}
                ${ah_stat(counts.holders, __('Employees held it'))}
                ${ah_stat(counts.repairs, __('Repairs'))}
                ${ah_stat(age, __('Age'))}
            </div>

            <div class="ah-grid">
                <div class="ah-card">
                    <div class="ah-card-title">${__('Timeline')}</div>
                    <div class="ah-timeline">${events.length ? events.map((e) => this.event_html(e)).join('') : `<div class="text-muted">${__('No events')}</div>`}</div>
                </div>
                <div class="ah-card">
                    <div class="ah-card-title">${__('Who held it')}</div>
                    ${custody.length ? custody.map((c) => `
                        <a class="ah-holder ${c.current ? 'current' : ''}" href="/app/employee/${encodeURIComponent(c.employee)}">
                            <div class="ah-holder-name">${esc(c.employee_name || c.employee)}
                                ${c.current ? `<span class="indicator-pill green">${__('Current')}</span>` : ''}</div>
                            <div class="ah-holder-dates">${date(c.from)} → ${c.to ? date(c.to) : __('now')}
                                · ${__('{0} days', [c.days])}</div>
                        </a>`).join('') : `<div class="text-muted">${__('Never issued to an employee')}</div>`}
                </div>
            </div>
        `);

        this.$body.find('[data-action=back]').on('click', () => this.fields.asset.set_value(''));
    }

    event_html(e) {
        const esc = frappe.utils.escape_html;
        const kind = AH_KIND[e.kind] || AH_KIND.created;
        const color = e.kind === 'movement' ? `var(--${AH_PURPOSE_COLOR[e.state] || 'gray'}-500)` : kind.color;
        const href = e.doctype && e.docname ? `/app/${frappe.router.slug(e.doctype)}/${encodeURIComponent(e.docname)}` : null;
        const tag = href ? 'a' : 'div';
        const state = e.kind !== 'movement' && e.state ? `<span class="ah-state">${esc(__(e.state))}</span>` : '';
        return `
            <${tag} class="ah-event ${href ? 'clickable' : ''}" ${href ? `href="${href}"` : ''}>
                <span class="ah-dot" style="background:${color}">${frappe.utils.icon(kind.icon, 'xs')}</span>
                <div class="ah-event-body">
                    <div class="ah-event-top">
                        <span class="ah-event-title">${esc(e.title)}</span>
                        ${e.draft ? `<span class="indicator-pill gray">${__('Draft')}</span>` : ''}
                        ${state}
                        <span class="ah-event-date">${frappe.datetime.str_to_user(String(e.date)).split(' ')[0]}</span>
                    </div>
                    ${e.detail ? `<div class="ah-event-detail">${esc(e.detail)}</div>` : ''}
                    ${e.docname ? `<div class="ah-event-doc">${esc(e.docname)}</div>` : ''}
                </div>
            </${tag}>`;
    }

    // ---------------------------------------------------------------- register
    load_register(reset) {
        if (reset) {
            this.start = 0;
            this.rows = [];
            this.$body.html(ah_loading());
        }
        frappe.call({
            method: `${AH_API}.get_movements`,
            args: { filters: this.values(), start: this.start, page_length: 50 },
        }).then(({ message }) => {
            if (!message) return;
            this.rows = this.rows.concat(message.rows);
            this.start += message.rows.length;
            this.render_register(message);
        });
    }

    render_register({ summary, has_more }) {
        const esc = frappe.utils.escape_html;
        const active = this.fields.purpose.get_value();
        const total = summary.reduce((s, x) => s + x.count, 0);
        const emp = (id, name) => (id ? esc(name || id) : `<span class="text-muted">${__('Company')}</span>`);

        this.$body.html(`
            <div class="ah-summary">
                <button class="ah-pill ${!active ? 'active' : ''}" data-purpose="">${__('All')} <b>${total}</b></button>
                ${summary.map((s) => `
                    <button class="ah-pill ${active === s.purpose ? 'active' : ''}" data-purpose="${esc(s.purpose)}">
                        <span class="ah-pill-dot" style="background:var(--${AH_PURPOSE_COLOR[s.purpose] || 'gray'}-500)"></span>
                        ${esc(s.label)} <b>${s.count}</b>
                    </button>`).join('')}
            </div>
            <div class="ah-card ah-table-card">
                <table class="ah-table">
                    <thead><tr>
                        <th>${__('Date')}</th><th>${__('Asset')}</th><th class="ah-type">${__('Type')}</th>
                        <th>${__('From → To')}</th><th>${__('Location')}</th><th>${__('Document')}</th>
                    </tr></thead>
                    <tbody>
                    ${this.rows.length ? this.rows.map((r) => `
                        <tr class="ah-row" data-asset="${esc(r.asset)}" title="${__('Open asset history')}">
                            <td class="nowrap">${frappe.datetime.str_to_user(String(r.date)).split(' ')[0]}</td>
                            <td>
                                <span class="ah-asset-name">${esc(r.asset_name || r.asset)}</span>
                                <div class="text-muted small">${esc(r.asset)}${r.asset_category ? ' · ' + esc(r.asset_category) : ''}</div>
                            </td>
                            <td class="ah-type">
                                <span class="ah-badge ${AH_PURPOSE_COLOR[r.purpose] || 'gray'}">${esc(r.purpose_label)}</span>
                                ${r.docstatus === 0 ? `<span class="ah-badge gray">${__('Draft')}</span>` : ''}
                                ${r.return_reason ? `<div class="ah-reason">${esc(r.return_reason)}</div>` : ''}</td>
                            <td>${emp(r.from_employee, r.from_employee_name)} → ${emp(r.to_employee, r.to_employee_name)}</td>
                            <td>${r.source_location && r.source_location !== r.target_location
                                ? `${esc(r.source_location)} → ${esc(r.target_location || '—')}` : esc(r.target_location || '—')}</td>
                            <td class="nowrap">${r.movement && r.doctype
                                ? `<a href="/app/${frappe.router.slug(r.doctype)}/${encodeURIComponent(r.movement)}">${esc(r.movement)}</a>`
                                : '—'}</td>
                        </tr>`).join('') : `<tr><td colspan="6" class="text-muted text-center ah-empty">${__('No movements match these filters')}</td></tr>`}
                    </tbody>
                </table>
            </div>
            ${has_more ? `<div class="ah-more"><button class="btn btn-default btn-sm" data-action="more">${__('Load more')}</button></div>` : ''}
        `);

        this.$body.find('[data-purpose]').on('click', (e) => this.fields.purpose.set_value($(e.currentTarget).attr('data-purpose')));
        // Whole row opens the asset's history; real links inside (movement document) keep working
        this.$body.find('tr.ah-row').on('click', (e) => {
            if ($(e.target).closest('a[href]').length) return;
            this.fields.asset.set_value($(e.currentTarget).attr('data-asset'));
            window.scrollTo({ top: 0 });
        });
        this.$body.find('[data-action=more]').on('click', () => this.load_register(false));
    }
}

// ---------------------------------------------------------------- helpers
function ah_fact(label, value) {
    return `<div class="ah-fact"><div class="ah-fact-label">${label}</div><div class="ah-fact-value">${value}</div></div>`;
}
function ah_stat(value, label) {
    return `<div class="ah-card ah-stat"><div class="ah-stat-value">${value ?? 0}</div><div class="ah-stat-label">${label}</div></div>`;
}
function ah_loading() {
    return `<div class="ah-loading text-muted">${__('Loading...')}</div>`;
}
function ah_age(purchase_date) {
    const days = frappe.datetime.get_day_diff(frappe.datetime.get_today(), purchase_date);
    if (days < 31) return __('{0} days', [days]);
    const years = Math.floor(days / 365.25);
    const months = Math.floor((days % 365.25) / 30.44);
    return years ? __('{0}y {1}m', [years, months]) : __('{0} months', [months]);
}
function ah_status_color(status) {
    return { 'Out of Order': 'orange', 'Scrapped': 'red', 'Sold': 'red', 'Draft': 'gray', 'In Maintenance': 'orange' }[status] || 'green';
}
function ah_inject_style() {
    $('#ah-style').remove();
    const css = `
    .ah-root { display:flex; flex-direction:column; gap:12px; padding:4px 0 32px; }
    .ah-card { background:var(--card-bg); border:1px solid var(--border-color); border-radius:var(--border-radius-lg, 10px); padding:14px 16px; }
    .ah-card-title { font-weight:600; font-size:var(--text-md); margin-bottom:12px; color:var(--heading-color, var(--text-color)); }
    .ah-link { cursor:pointer; color:var(--primary, var(--blue-600)); }
    .ah-link:hover { text-decoration:underline; }
    .ah-back { font-size:var(--text-sm); }
    .ah-header { display:flex; gap:24px; justify-content:space-between; flex-wrap:wrap; }
    .ah-header-main { min-width:240px; flex:1; }
    .ah-title { font-size:var(--text-xl); font-weight:600; display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
    .ah-sub { color:var(--text-muted); font-size:var(--text-sm); margin-top:4px; }
    .ah-config { display:flex; gap:6px; flex-wrap:wrap; margin-top:10px; }
    .ah-chip { background:var(--bg-light-gray, var(--subtle-fg)); border-radius:999px; padding:2px 10px; font-size:var(--text-xs); }
    .ah-chip b { color:var(--text-muted); font-weight:500; margin-right:4px; }
    .ah-facts { display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:10px 20px; flex:1.4; min-width:280px; }
    .ah-fact-label { font-size:var(--text-xs); color:var(--text-muted); text-transform:uppercase; letter-spacing:.04em; }
    .ah-fact-value { font-size:var(--text-sm); margin-top:2px; }
    .ah-stats { display:grid; grid-template-columns:repeat(auto-fit, minmax(140px, 1fr)); gap:12px; }
    .ah-stat-value { font-size:22px; font-weight:600; }
    .ah-stat-label { color:var(--text-muted); font-size:var(--text-sm); }
    .ah-grid { display:grid; grid-template-columns:minmax(0, 2fr) minmax(0, 1fr); gap:12px; align-items:start; }
    @media (max-width: 900px) { .ah-grid { grid-template-columns:1fr; } }
    .ah-timeline { position:relative; padding-left:4px; }
    .ah-timeline::before { content:''; position:absolute; left:15px; top:6px; bottom:6px; width:2px; background:var(--border-color); }
    .ah-event { position:relative; display:flex; gap:12px; padding:8px 8px 8px 0; border-radius:8px; color:inherit; text-decoration:none !important; }
    .ah-event.clickable:hover { background:var(--bg-light-gray, var(--subtle-fg)); }
    .ah-dot { position:relative; z-index:1; flex:none; width:24px; height:24px; border-radius:50%; display:flex; align-items:center; justify-content:center; color:#fff; box-shadow:0 0 0 3px var(--card-bg); }
    .ah-dot svg { stroke:#fff; width:12px; height:12px; }
    .ah-event-body { flex:1; min-width:0; }
    .ah-event-top { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
    .ah-event-title { font-weight:500; }
    .ah-event-date { margin-left:auto; color:var(--text-muted); font-size:var(--text-xs); white-space:nowrap; }
    .ah-event-detail { color:var(--text-muted); font-size:var(--text-sm); margin-top:2px; overflow-wrap:anywhere; }
    .ah-event-doc { color:var(--text-light, var(--text-muted)); font-size:var(--text-xs); margin-top:2px; }
    .ah-state { font-size:var(--text-xs); border:1px solid var(--border-color); border-radius:999px; padding:0 8px; color:var(--text-muted); }
    .ah-holder { display:block; padding:8px 10px; border-radius:8px; border-left:3px solid var(--border-color); margin-bottom:6px; color:inherit; text-decoration:none !important; }
    .ah-holder:hover { background:var(--bg-light-gray, var(--subtle-fg)); }
    .ah-holder.current { border-left-color:var(--green-500); }
    .ah-holder-name { font-weight:500; display:flex; gap:6px; align-items:center; }
    .ah-holder-dates { color:var(--text-muted); font-size:var(--text-xs); margin-top:2px; }
    .ah-summary { display:flex; gap:8px; flex-wrap:wrap; }
    .ah-pill { border:1px solid var(--border-color); background:var(--card-bg); border-radius:999px; padding:4px 12px; font-size:var(--text-sm); display:inline-flex; gap:6px; align-items:center; }
    .ah-pill.active { border-color:var(--primary, var(--blue-500)); box-shadow:0 0 0 1px var(--primary, var(--blue-500)); }
    .ah-pill b { font-weight:600; }
    .ah-pill-dot { width:8px; height:8px; border-radius:50%; }
    .ah-table-card { padding:0; overflow-x:auto; }
    .ah-table { width:100%; font-size:var(--text-sm); border-collapse:collapse; min-width:760px; }
    .ah-table th { text-align:left; font-weight:500; color:var(--text-muted); padding:10px 14px; border-bottom:1px solid var(--border-color); white-space:nowrap; }
    .ah-table td { padding:9px 14px; border-bottom:1px solid var(--border-color); vertical-align:top; }
    .ah-table tr:last-child td { border-bottom:0; }
    .ah-table tbody tr:hover { background:var(--bg-light-gray, var(--subtle-fg)); }
    .ah-table .nowrap { white-space:nowrap; }
    .ah-table tr.ah-row { cursor:pointer; }
    .ah-table tr.ah-row:hover .ah-asset-name { color:var(--primary, var(--blue-600)); text-decoration:underline; }
    .ah-asset-name { font-weight:500; }
    .ah-table .ah-type { min-width:190px; }
    .ah-badge { display:inline-flex; align-items:center; gap:6px; white-space:nowrap; line-height:1.4;
        padding:2px 10px; border-radius:999px; font-size:var(--text-xs); font-weight:500; }
    .ah-badge::before { content:''; width:6px; height:6px; border-radius:50%; background:currentColor; }
    .ah-badge + .ah-badge { margin-left:4px; }
    .ah-badge.green { background:var(--bg-green); color:var(--text-on-green); }
    .ah-badge.blue { background:var(--bg-blue); color:var(--text-on-blue); }
    .ah-badge.orange { background:var(--bg-orange); color:var(--text-on-orange); }
    .ah-badge.gray { background:var(--bg-gray); color:var(--text-on-gray); }
    .ah-badge.red { background:var(--bg-red); color:var(--text-on-red); }
    .ah-badge.purple { background:var(--bg-purple); color:var(--text-on-purple); }
    .ah-reason { color:var(--text-muted); font-size:var(--text-xs); margin-top:4px; }
    .ah-empty { padding:32px !important; }
    .ah-more { text-align:center; }
    .ah-loading { padding:40px; text-align:center; }
    `;
    $('<style id="ah-style"></style>').text(css).appendTo('head');
}
