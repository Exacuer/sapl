// Replaces the HRMS Organizational Chart rendering with a top-down hierarchy
// tree (manager boxes connected by lines, team members stacked below their
// manager). Everything is built from Employee "Reports To" data.
// Appended to the HRMS page script via the `page_js` hook, so this
// on_page_load overrides the HRMS one.
frappe.pages['organizational-chart'].on_page_load = function (wrapper) {
    let page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Organizational Chart'),
        single_column: true,
    });
    frappe.breadcrumbs.add('HR');
    wrapper.sapl_org_chart = new sapl_hr.OrgChart(page);
};

frappe.pages['organizational-chart'].on_page_show = function (wrapper) {
    wrapper.sapl_org_chart && wrapper.sapl_org_chart.refresh();
};

// Assigned (not declared) so re-evaluating the page script doesn't throw
frappe.provide('sapl_hr');
sapl_hr.OrgChart = class SaplOrgChart {
    // Team groups with more members than this start collapsed
    static GROUP_OPEN_LIMIT = 3;
    // Branch colours, assigned in order to the top-level branches
    static COLORS = ['green', 'yellow', 'orange', 'purple', 'cyan', 'pink', 'red', 'gray'];

    constructor(page) {
        this.page = page;
        this.zoom = 1;
        this.add_style();
        this.setup_toolbar();
        this.$body = $('<div class="sapl-org-wrapper"></div>').appendTo(page.main);
    }

    setup_toolbar() {
        this.company = this.page.add_field({
            fieldtype: 'Link',
            options: 'Company',
            fieldname: 'company',
            label: __('Company'),
            default: frappe.defaults.get_default('company'),
            change: () => this.refresh(),
        });
        this.page.set_primary_action(__('Expand All'), () => this.toggle_all(true));
        this.page.set_secondary_action(__('Collapse All'), () => this.toggle_all(false));
        this.page.add_inner_button(__('Zoom In'), () => this.set_zoom(this.zoom + 0.1));
        this.page.add_inner_button(__('Zoom Out'), () => this.set_zoom(this.zoom - 0.1));
        this.page.add_inner_button(__('Reset Zoom'), () => this.set_zoom(1));
    }

    refresh() {
        this.$body.html(`<div class="text-muted text-center p-5">${__('Loading...')}</div>`);
        frappe.call({
            method: 'sapl.api.org_chart.get_org_chart_data',
            args: { company: this.company.get_value() || null },
            callback: (r) => this.render(r.message || []),
        });
    }

    // ---- data -----------------------------------------------------------

    build_tree(employees) {
        let by_id = {};
        employees.forEach((e) => (by_id[e.id] = Object.assign(e, { children: [] })));

        let roots = [];
        employees.forEach((e) => {
            // Manager missing (left / other company) -> show as a top-level node
            let manager = e.reports_to && by_id[e.reports_to];
            if (manager && manager !== e) manager.children.push(e);
            else roots.push(e);
        });

        // Guard against Reports To loops: nodes unreachable from a root
        let seen = new Set();
        let walk = (n) => {
            if (seen.has(n.id)) return;
            seen.add(n.id);
            n.children.forEach(walk);
        };
        roots.forEach(walk);
        employees.forEach((e) => {
            if (!seen.has(e.id)) {
                if (by_id[e.reports_to]) {
                    let siblings = by_id[e.reports_to].children;
                    siblings.splice(siblings.indexOf(e), 1);
                }
                roots.push(e);
                walk(e);
            }
        });

        let size = (n) => (n.size = 1 + n.children.reduce((s, c) => s + size(c), 0));
        roots.forEach(size);
        // Largest organisation first; the head with the most people is the top
        roots.sort((a, b) => b.size - a.size);
        return roots;
    }

    // ---- rendering ------------------------------------------------------

    render(employees) {
        if (!employees.length) {
            this.$body.html(`<div class="text-muted text-center p-5">${__('No active employees found')}</div>`);
            return;
        }
        let roots = this.build_tree(employees);
        let $tree = $('<div class="sapl-org-tree"></div>');
        let $ul = $('<ul class="sapl-org-roots"></ul>').appendTo($tree);
        roots.forEach((root) => {
            root.color = 'blue';
            // Each branch below a top-level head gets its own colour
            root.children
                .filter((c) => c.children.length)
                .forEach((c, i) => (c.color = SaplOrgChart.COLORS[i % SaplOrgChart.COLORS.length]));
            $ul.append(this.render_node(root));
        });
        this.$body.empty().append($tree);
        this.set_zoom(this.zoom);
        this.bind_events();
    }

    render_node(node, inherited_color) {
        let color = node.color || inherited_color || 'gray';
        let $li = $('<li></li>');
        $li.append(this.card(node, color));

        let managers = node.children.filter((c) => c.children.length);
        let members = node.children.filter((c) => !c.children.length);
        if (!node.children.length) return $li;

        let $children = $('<ul></ul>').appendTo($li);
        managers
            .sort((a, b) => b.size - a.size || a.name.localeCompare(b.name))
            .forEach((m) => $children.append(this.render_node(m, color)));
        if (members.length) {
            $('<li></li>').append(this.team(members, color, !managers.length)).appendTo($children);
        }
        return $li;
    }

    card(e, color) {
        let esc = frappe.utils.escape_html;
        let count = e.children.length
            ? `<span class="sapl-org-count" title="${__('Direct reports')}">${e.children.length}
                 <span class="sapl-org-caret"></span></span>`
            : '';
        return `
            <div class="sapl-org-card sapl-org-${color} ${e.children.length ? 'has-children' : ''}">
                ${frappe.avatar(null, 'avatar-small', e.name, e.image)}
                <div class="sapl-org-info">
                    <a class="sapl-org-name" href="/app/employee/${encodeURIComponent(e.id)}"
                        title="${esc(e.name)}">${esc(e.name)}</a>
                    <div class="sapl-org-title" title="${esc(e.designation || '')}">${esc(e.designation || '')}</div>
                    <div class="sapl-org-dept" title="${esc(e.department || '')}">${esc(e.department || '')}</div>
                </div>
                ${count}
            </div>`;
    }

    // Employees without reports, stacked under their manager and grouped by
    // designation (e.g. Assistant Manager, then the team).
    team(members, color, only_team) {
        let esc = frappe.utils.escape_html;
        let groups = {};
        members.forEach((m) => (groups[m.designation || __('Not Set')] ||= []).push(m));
        // Smaller groups (usually the more senior roles) on top
        let names = Object.keys(groups).sort(
            (a, b) => groups[a].length - groups[b].length || a.localeCompare(b),
        );

        let $team = $(`<div class="sapl-org-team sapl-org-${color}"></div>`);
        $team.append(`<div class="sapl-org-team-head">
            ${only_team ? __('Team') : __('Direct Reports')} <span class="text-muted">(${members.length})</span>
        </div>`);
        names.forEach((name) => {
            let list = groups[name];
            let open = list.length <= SaplOrgChart.GROUP_OPEN_LIMIT;
            let $group = $(`<div class="sapl-org-group ${open ? '' : 'collapsed'}">
                <div class="sapl-org-group-head">
                    <span class="sapl-org-caret"></span>${esc(name)}
                    <span class="text-muted">(${list.length})</span>
                </div>
                <div class="sapl-org-group-list"></div>
            </div>`);
            let $list = $group.find('.sapl-org-group-list');
            list.forEach((m) =>
                $list.append(`<a class="sapl-org-member" href="/app/employee/${encodeURIComponent(m.id)}"
                    title="${esc(m.department || '')}">
                    ${frappe.avatar(null, 'avatar-xs', m.name, m.image)}<span>${esc(m.name)}</span></a>`),
            );
            $team.append($group);
        });
        return $team;
    }

    bind_events() {
        this.$body.off('click');
        this.$body.on('click', '.sapl-org-card.has-children', function (e) {
            if ($(e.target).closest('a').length) return;
            $(this).closest('li').toggleClass('collapsed');
        });
        this.$body.on('click', '.sapl-org-group-head', function () {
            $(this).closest('.sapl-org-group').toggleClass('collapsed');
        });
    }

    toggle_all(expand) {
        this.$body.find('li').toggleClass('collapsed', !expand);
        this.$body.find('.sapl-org-group').toggleClass('collapsed', !expand);
    }

    set_zoom(zoom) {
        this.zoom = Math.min(1.5, Math.max(0.4, Math.round(zoom * 10) / 10));
        this.$body.find('.sapl-org-tree').css('zoom', this.zoom);
    }

    add_style() {
        if (document.getElementById('sapl-org-chart-style')) return;
        $('<style id="sapl-org-chart-style">').text(`
            .sapl-org-wrapper { overflow: auto; padding: 16px 0 32px; min-height: 60vh; }
            .sapl-org-tree { display: inline-block; min-width: 100%; }
            .sapl-org-tree ul { display: flex; justify-content: center; padding: 20px 0 0; margin: 0; position: relative; }
            .sapl-org-tree ul.sapl-org-roots { padding-top: 0; gap: 48px; }
            .sapl-org-tree li { list-style: none; position: relative; padding: 20px 6px 0;
                display: flex; flex-direction: column; align-items: center; }
            .sapl-org-roots > li { padding-top: 0; }

            /* connectors */
            .sapl-org-tree li::before, .sapl-org-tree li::after { content: ''; position: absolute; top: 0;
                right: 50%; width: 50%; height: 20px; border-top: 1px solid var(--gray-500); }
            .sapl-org-tree li::after { right: auto; left: 50%; border-left: 1px solid var(--gray-500); }
            .sapl-org-tree li:only-child::before, .sapl-org-tree li:only-child::after { display: none; }
            .sapl-org-tree li:only-child { padding-top: 0; }
            .sapl-org-tree li:first-child::before, .sapl-org-tree li:last-child::after { border: 0 none; }
            .sapl-org-tree li:last-child::before { border-right: 1px solid var(--gray-500); border-radius: 0 6px 0 0; }
            .sapl-org-tree li:first-child::after { border-radius: 6px 0 0 0; }
            .sapl-org-tree ul ul::before { content: ''; position: absolute; top: 0; left: 50%;
                height: 20px; border-left: 1px solid var(--gray-500); }
            .sapl-org-roots > li::before, .sapl-org-roots > li::after { display: none; }
            .sapl-org-tree li.collapsed > ul { display: none; }

            /* boxes */
            .sapl-org-card, .sapl-org-team { width: 190px; border-radius: var(--border-radius-md);
                border: 1px solid var(--border-color); background: var(--card-bg); box-shadow: var(--shadow-xs); }
            .sapl-org-card { display: flex; align-items: flex-start; gap: 8px; padding: 8px 10px;
                border-top-width: 3px; text-align: left; position: relative; }
            .sapl-org-card.has-children { cursor: pointer; }
            .sapl-org-info { min-width: 0; flex: 1; }
            .sapl-org-name { display: block; font-weight: 600; font-size: var(--text-sm); color: var(--text-color);
                white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
            .sapl-org-title, .sapl-org-dept { font-size: var(--text-xs); color: var(--text-muted);
                white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
            .sapl-org-title { color: var(--text-color); }
            .sapl-org-count { font-size: var(--text-xs); color: var(--text-muted); white-space: nowrap;
                display: inline-flex; align-items: center; gap: 2px; }
            .sapl-org-caret { display: inline-block; width: 0; height: 0; margin-right: 4px;
                border-left: 4px solid transparent; border-right: 4px solid transparent;
                border-top: 5px solid currentColor; transition: transform .15s; }
            li.collapsed > .sapl-org-card .sapl-org-caret,
            .sapl-org-group.collapsed .sapl-org-caret { transform: rotate(-90deg); }

            .sapl-org-team { padding: 6px 0; border-top-width: 3px; text-align: left; }
            .sapl-org-team-head { font-size: var(--text-xs); font-weight: 600; padding: 2px 10px 6px;
                border-bottom: 1px solid var(--border-color); color: var(--text-color); }
            .sapl-org-group-head { font-size: var(--text-xs); font-weight: 600; padding: 6px 10px 2px;
                cursor: pointer; color: var(--text-color); user-select: none; }
            .sapl-org-group.collapsed .sapl-org-group-list { display: none; }
            .sapl-org-member { display: flex; align-items: center; gap: 6px; padding: 3px 10px 3px 22px;
                font-size: var(--text-xs); color: var(--text-color); }
            .sapl-org-member:hover { background: var(--subtle-fg); text-decoration: none; }
            .sapl-org-member span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

            /* branch colours (Frappe theme variables, work in light and dark mode) */
            .sapl-org-blue   { border-top-color: var(--blue-500);   } .sapl-org-card.sapl-org-blue   { background: var(--bg-blue); }
            .sapl-org-green  { border-top-color: var(--green-500);  } .sapl-org-card.sapl-org-green  { background: var(--bg-green); }
            .sapl-org-yellow { border-top-color: var(--yellow-500); } .sapl-org-card.sapl-org-yellow { background: var(--bg-yellow); }
            .sapl-org-orange { border-top-color: var(--orange-500); } .sapl-org-card.sapl-org-orange { background: var(--bg-orange); }
            .sapl-org-purple { border-top-color: var(--purple-500); } .sapl-org-card.sapl-org-purple { background: var(--bg-purple); }
            .sapl-org-cyan   { border-top-color: var(--cyan-500);   } .sapl-org-card.sapl-org-cyan   { background: var(--bg-cyan); }
            .sapl-org-pink   { border-top-color: var(--pink-500);   } .sapl-org-card.sapl-org-pink   { background: var(--bg-pink); }
            .sapl-org-red    { border-top-color: var(--red-500);    } .sapl-org-card.sapl-org-red    { background: var(--bg-red); }
            .sapl-org-gray   { border-top-color: var(--gray-500);   }
        `).appendTo('head');
    }
};
