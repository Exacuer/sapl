frappe.pages["sapl-hr-dashboard"].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("HR Dashboard"),
		single_column: true,
	});

	frappe.breadcrumbs.add("HR");

	// Inject Google Font
	if (!document.getElementById("sapl-hr-font")) {
		var link = document.createElement("link");
		link.id = "sapl-hr-font";
		link.rel = "stylesheet";
		link.href = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap";
		document.head.appendChild(link);
	}

	// Inject Chart.js if not present
	function loadScript(src, cb) {
		if (document.querySelector('script[src="' + src + '"]')) { cb && cb(); return; }
		var s = document.createElement("script");
		s.src = src;
		s.onload = cb;
		document.head.appendChild(s);
	}

	$(wrapper).bind("show", function () {
		loadScript("https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js", function () {
			render_dashboard(page);
		});
	});
};

function render_dashboard(page) {
	var $main = $(page.main);

	$main.html(`
		<style>
			.shr-wrap { font-family: 'Inter', sans-serif; padding: 24px; background: #f8fafc; min-height: 100vh; }

			/* KPI Cards */
			.shr-kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; margin-bottom: 24px; }
			.shr-kpi { border-radius: 16px; padding: 20px; display: flex; flex-direction: column; gap: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.06); }
			.shr-kpi-label { display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; }
			.shr-kpi-label svg { flex-shrink: 0; }
			.shr-kpi-value { font-size: 36px; font-weight: 800; color: #0f172a; line-height: 1; }
			.shr-kpi-sub { font-size: 12px; font-weight: 500; }

			.shr-kpi-indigo { background: #eef2ff; }
			.shr-kpi-indigo .shr-kpi-label { color: #4338ca; }
			.shr-kpi-indigo .shr-kpi-sub { color: #6366f1; }

			.shr-kpi-emerald { background: #ecfdf5; }
			.shr-kpi-emerald .shr-kpi-label { color: #065f46; }
			.shr-kpi-emerald .shr-kpi-sub { color: #10b981; }

			.shr-kpi-amber { background: #fffbeb; }
			.shr-kpi-amber .shr-kpi-label { color: #92400e; }
			.shr-kpi-amber .shr-kpi-sub { color: #f59e0b; }

			.shr-kpi-rose { background: #fff1f2; }
			.shr-kpi-rose .shr-kpi-label { color: #9f1239; }
			.shr-kpi-rose .shr-kpi-sub { color: #f43f5e; }

			/* Charts row */
			.shr-charts-row { display: grid; grid-template-columns: 1fr 2fr; gap: 18px; margin-bottom: 24px; }
			.shr-card { background: #fff; border-radius: 16px; border: 1px solid #e2e8f0; padding: 22px; box-shadow: 0 1px 3px rgba(0,0,0,.05); }
			.shr-card-title { font-size: 15px; font-weight: 700; color: #1e293b; margin-bottom: 16px; }

			/* Dept list */
			.shr-dept-list { margin-top: 12px; max-height: 140px; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; }
			.shr-dept-item { display: flex; justify-content: space-between; align-items: center; font-size: 13px; }
			.shr-dept-dot-wrap { display: flex; align-items: center; gap: 8px; }
			.shr-dept-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
			.shr-dept-name { color: #475569; font-weight: 500; }
			.shr-dept-count { font-weight: 700; color: #1e293b; }

			/* Bar chart card */
			.shr-bar-card { position: relative; }

			/* Bottom row */
			.shr-bottom-row { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }

			/* Leave table */
			.shr-table { width: 100%; border-collapse: collapse; font-size: 13px; }
			.shr-table th { text-align: left; padding: 8px 10px; color: #94a3b8; font-weight: 600; border-bottom: 1px solid #f1f5f9; text-transform: uppercase; font-size: 11px; letter-spacing: .04em; }
			.shr-table td { padding: 10px 10px; border-bottom: 1px solid #f8fafc; color: #475569; }
			.shr-table tr:last-child td { border-bottom: none; }
			.shr-badge { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 11px; font-weight: 600; }
			.shr-badge-open { background: #fef9c3; color: #854d0e; }
			.shr-badge-approved { background: #dcfce7; color: #166534; }
			.shr-badge-rejected { background: #fee2e2; color: #991b1b; }

			/* Stat row */
			.shr-stat-row { display: flex; flex-direction: column; gap: 12px; }
			.shr-stat-item { display: flex; justify-content: space-between; align-items: center; }
			.shr-stat-label { font-size: 13px; color: #64748b; font-weight: 500; }
			.shr-stat-val { font-size: 14px; font-weight: 700; color: #1e293b; }
			.shr-progress-bar-wrap { height: 6px; background: #f1f5f9; border-radius: 99px; margin-top: 4px; }
			.shr-progress-bar { height: 6px; border-radius: 99px; }

			/* Donut center label */
			.shr-donut-wrap { position: relative; display: flex; align-items: center; justify-content: center; }
			.shr-donut-center { position: absolute; text-align: center; pointer-events: none; }
			.shr-donut-center-num { font-size: 26px; font-weight: 800; color: #0f172a; line-height: 1; }
			.shr-donut-center-label { font-size: 11px; color: #94a3b8; font-weight: 500; }

			/* Loading */
			.shr-loading { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 60px; color: #94a3b8; gap: 12px; }
			.shr-spinner { width: 36px; height: 36px; border: 3px solid #e2e8f0; border-top-color: #6366f1; border-radius: 50%; animation: shr-spin 0.8s linear infinite; }
			@keyframes shr-spin { to { transform: rotate(360deg); } }

			@media (max-width: 900px) {
				.shr-kpi-row { grid-template-columns: 1fr 1fr; }
				.shr-charts-row, .shr-bottom-row { grid-template-columns: 1fr; }
			}
		</style>

		<div class="shr-wrap" id="shr-dashboard-root">
			<div class="shr-loading">
				<div class="shr-spinner"></div>
				<span>Loading HR metrics&hellip;</span>
			</div>
		</div>
	`);

	frappe.call({
		method: "sapl.sapl_hr.api.get_dashboard_data",
		callback: function (r) {
			if (!r.message) {
				$("#shr-dashboard-root").html(
					'<div class="shr-loading"><span style="color:#f43f5e">Failed to load data. Check backend logs.</span></div>'
				);
				return;
			}

			var d = r.message;
			var m = d.metrics;
			var depts = d.department_health || [];
			var colors = ["#6366f1","#10b981","#f59e0b","#ec4899","#8b5cf6","#14b8a6","#f97316","#3b82f6"];

			var present = (m.total_employees || 0) - (m.on_leave || 0);
			var attendanceRate = m.total_employees > 0 ? Math.round((present / m.total_employees) * 100) : 0;

			// Build department items
			var deptListHTML = depts.map(function (dep, i) {
				var color = dep.color || colors[i % colors.length];
				return `
					<div class="shr-dept-item">
						<div class="shr-dept-dot-wrap">
							<div class="shr-dept-dot" style="background:${color}"></div>
							<span class="shr-dept-name">${dep.name || "Unassigned"}</span>
						</div>
						<span class="shr-dept-count">${dep.value}</span>
					</div>`;
			}).join("");

			// Build bar chart data
			var deptNames = depts.map(function (d) { return d.name || "Unassigned"; });
			var deptVals = depts.map(function (d) { return d.value; });
			var deptColors = depts.map(function (d, i) { return d.color || colors[i % colors.length]; });

			// Stats for quick stats card
			var statsHTML = [
				{ label: "Attendance Rate", val: attendanceRate + "%", bar: attendanceRate, color: "#6366f1" },
				{ label: "On Leave", val: m.on_leave || 0, bar: m.total_employees > 0 ? Math.round(((m.on_leave||0)/m.total_employees)*100) : 0, color: "#f59e0b" },
				{ label: "Pending Leaves", val: m.pending_leaves || 0, bar: Math.min(100, (m.pending_leaves||0) * 5), color: "#ec4899" },
				{ label: "Pending Expenses", val: m.pending_expenses || 0, bar: Math.min(100, (m.pending_expenses||0) * 5), color: "#10b981" },
			].map(function (s) {
				return `
					<div>
						<div class="shr-stat-item">
							<span class="shr-stat-label">${s.label}</span>
							<span class="shr-stat-val">${s.val}</span>
						</div>
						<div class="shr-progress-bar-wrap">
							<div class="shr-progress-bar" style="width:${s.bar}%;background:${s.color}"></div>
						</div>
					</div>`;
			}).join("");

			var html = `
				<!-- KPI Cards -->
				<div class="shr-kpi-row">
					<div class="shr-kpi shr-kpi-indigo">
						<div class="shr-kpi-label">
							<svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
							Total Employees
						</div>
						<div class="shr-kpi-value">${m.total_employees || 0}</div>
						<div class="shr-kpi-sub">Active Headcount</div>
					</div>
					<div class="shr-kpi shr-kpi-emerald">
						<div class="shr-kpi-label">
							<svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
							Present Today
						</div>
						<div class="shr-kpi-value">${present}</div>
						<div class="shr-kpi-sub">Not On Leave &mdash; ${attendanceRate}%</div>
					</div>
					<div class="shr-kpi shr-kpi-amber">
						<div class="shr-kpi-label">
							<svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
							On Leave
						</div>
						<div class="shr-kpi-value">${m.on_leave || 0}</div>
						<div class="shr-kpi-sub">Currently Away</div>
					</div>
					<div class="shr-kpi shr-kpi-rose">
						<div class="shr-kpi-label">
							<svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
							Pending Approvals
						</div>
						<div class="shr-kpi-value">${m.total_pending || 0}</div>
						<div class="shr-kpi-sub">${m.pending_leaves} Leaves &middot; ${m.pending_expenses} Expenses</div>
					</div>
				</div>

				<!-- Charts row -->
				<div class="shr-charts-row">
					<div class="shr-card">
						<div class="shr-card-title">Department Distribution</div>
						<div class="shr-donut-wrap" style="height:180px;">
							<canvas id="shr-donut-chart"></canvas>
							<div class="shr-donut-center">
								<div class="shr-donut-center-num">${m.total_employees || 0}</div>
								<div class="shr-donut-center-label">Employees</div>
							</div>
						</div>
						<div class="shr-dept-list">${deptListHTML}</div>
					</div>
					<div class="shr-card shr-bar-card">
						<div class="shr-card-title">Headcount by Department</div>
						<canvas id="shr-bar-chart" style="max-height:260px;"></canvas>
					</div>
				</div>

				<!-- Bottom row -->
				<div class="shr-bottom-row">
					<div class="shr-card">
						<div class="shr-card-title">Workforce Snapshot</div>
						<div class="shr-stat-row">${statsHTML}</div>
					</div>
					<div class="shr-card" id="shr-leave-card">
						<div class="shr-card-title">Recent Leave Applications</div>
						<div id="shr-leave-table-wrap">
							<div class="shr-loading" style="padding:24px;">
								<div class="shr-spinner"></div>
							</div>
						</div>
					</div>
				</div>
			`;

			$("#shr-dashboard-root").html(html);

			// --- Draw donut chart ---
			var donutCtx = document.getElementById("shr-donut-chart").getContext("2d");
			new Chart(donutCtx, {
				type: "doughnut",
				data: {
					labels: deptNames,
					datasets: [{
						data: deptVals,
						backgroundColor: deptColors,
						borderWidth: 2,
						borderColor: "#fff",
						hoverOffset: 6,
					}]
				},
				options: {
					responsive: true,
					maintainAspectRatio: false,
					cutout: "68%",
					plugins: {
						legend: { display: false },
						tooltip: {
							callbacks: {
								label: function(ctx) { return " " + ctx.label + ": " + ctx.parsed; }
							}
						}
					}
				}
			});

			// --- Draw bar chart ---
			var barCtx = document.getElementById("shr-bar-chart").getContext("2d");
			new Chart(barCtx, {
				type: "bar",
				data: {
					labels: deptNames,
					datasets: [{
						label: "Employees",
						data: deptVals,
						backgroundColor: deptColors.map(function(c) { return c + "cc"; }),
						borderColor: deptColors,
						borderWidth: 2,
						borderRadius: 8,
						borderSkipped: false,
					}]
				},
				options: {
					responsive: true,
					maintainAspectRatio: false,
					plugins: {
						legend: { display: false },
						tooltip: {
							callbacks: {
								label: function(ctx) { return " " + ctx.parsed.y + " employees"; }
							}
						}
					},
					scales: {
						x: {
							grid: { display: false },
							ticks: { font: { family: "Inter", size: 12 }, color: "#64748b" }
						},
						y: {
							grid: { color: "#f1f5f9" },
							ticks: { font: { family: "Inter", size: 12 }, color: "#94a3b8", stepSize: 1 },
							beginAtZero: true,
						}
					}
				}
			});

			// --- Load recent leave applications ---
			frappe.call({
				method: "frappe.client.get_list",
				args: {
					doctype: "Leave Application",
					fields: ["employee_name", "leave_type", "from_date", "to_date", "status"],
					order_by: "creation desc",
					limit: 6,
				},
				callback: function (lr) {
					var leaves = lr.message || [];
					if (!leaves.length) {
						$("#shr-leave-table-wrap").html('<p style="color:#94a3b8;font-size:13px;padding:8px 0;">No leave applications found.</p>');
						return;
					}
					var rows = leaves.map(function (l) {
						var badgeClass = l.status === "Approved" ? "shr-badge-approved" : l.status === "Rejected" ? "shr-badge-rejected" : "shr-badge-open";
						return `<tr>
							<td>${l.employee_name || "-"}</td>
							<td>${l.leave_type || "-"}</td>
							<td>${frappe.datetime.str_to_user(l.from_date)} &rarr; ${frappe.datetime.str_to_user(l.to_date)}</td>
							<td><span class="shr-badge ${badgeClass}">${l.status}</span></td>
						</tr>`;
					}).join("");
					$("#shr-leave-table-wrap").html(`
						<table class="shr-table">
							<thead>
								<tr>
									<th>Employee</th>
									<th>Leave Type</th>
									<th>Dates</th>
									<th>Status</th>
								</tr>
							</thead>
							<tbody>${rows}</tbody>
						</table>
					`);
				}
			});
		}
	});
}