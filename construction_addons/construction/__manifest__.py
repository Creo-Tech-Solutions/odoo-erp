{
    'name': 'Construction',
    'version': '1.0.0',
    'category': 'Construction',
    'sequence': 1,
    'summary': 'Construction jobs, cost codes, estimates, budgets and job costing',
    'description': """
Construction core
=================
Turns Odoo projects into construction jobs:

* Jobs with site address, contract type, phase (tender to final completion)
  and defects liability period tracking
* Cost code structure (trade breakdown) used across the whole system
* Estimates / bills of quantities with markup, converted into job budgets
* Job budgets by cost code with committed cost (purchase orders), actual
  cost (vendor bills + timesheets), forecast final cost and variance
* Job cost report (pivot / graph) across all jobs
""",
    'depends': ['project', 'hr_timesheet', 'purchase', 'account'],
    'data': [
        'security/construction_security.xml',
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'data/construction_cost_code_data.xml',
        'views/construction_menus.xml',
        'views/construction_cost_code_views.xml',
        'views/construction_budget_line_views.xml',
        'views/construction_estimate_views.xml',
        'views/project_project_views.xml',
        'views/project_task_views.xml',
        'views/purchase_order_views.xml',
        'views/account_move_views.xml',
        'views/account_analytic_line_views.xml',
        'report/construction_job_cost_report_views.xml',
    ],
    'application': True,
    'author': 'Creo Tech Solutions',
    'license': 'LGPL-3',
}
