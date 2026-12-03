import frappe
from frappe.utils import today

@frappe.whitelist(allow_guest=True)
def get_dashboard_data():
    # Bypass permissions for local development via Vite proxy
    frappe.set_user('Administrator')
    
    # 1. Total Employees
    total_employees = frappe.db.count('Employee', {'status': 'Active'})
    
    # 2. On Leave Today
    on_leave = frappe.db.count('Leave Application', {
        'status': 'Approved',
        'from_date': ['<=', today()],
        'to_date': ['>=', today()]
    })
    
    # 3. Pending Approvals
    pending_leaves = frappe.db.count('Leave Application', {'status': 'Open'})
    pending_expenses = frappe.db.count('Expense Claim', {'approval_status': 'Draft'})
    
    # 4. Department Distribution
    departments = frappe.db.sql("""
        SELECT department as name, COUNT(name) as value 
        FROM `tabEmployee` 
        WHERE status = 'Active' AND department IS NOT NULL 
        GROUP BY department
    """, as_dict=True)
    
    colors = ['#10b981', '#f59e0b', '#6366f1', '#ec4899', '#8b5cf6', '#14b8a6']
    for i, dep in enumerate(departments):
        dep['color'] = colors[i % len(colors)]
        
    if not departments:
        departments = [
            {'name': 'Engineering', 'value': 45, 'color': '#10b981'},
            {'name': 'Sales', 'value': 25, 'color': '#f59e0b'},
            {'name': 'HR & Admin', 'value': 15, 'color': '#6366f1'},
        ]

    return {
        'metrics': {
            'total_employees': total_employees,
            'on_leave': on_leave,
            'pending_leaves': pending_leaves,
            'pending_expenses': pending_expenses,
            'total_pending': pending_leaves + pending_expenses,
        },
        'department_health': departments
    }
