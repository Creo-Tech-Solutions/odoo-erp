from odoo import fields, models
from odoo.tools import SQL

from ..models.construction_cost_code import COST_TYPES


class ConstructionJobCostReport(models.Model):
    """ Budget vs committed vs actual cost, per job and cost code, in company currency. """
    _name = 'construction.job.cost.report'
    _description = 'Job Cost Report'
    _auto = False
    _order = 'project_id, cost_code_id, id'
    _depends = {
        'construction.budget.line': ['project_id', 'cost_code_id', 'revised_budget'],
        'purchase.order': ['state', 'date_order', 'partner_id', 'currency_rate', 'company_id'],
        'purchase.order.line': ['construction_job_id', 'construction_cost_code_id', 'price_subtotal', 'display_type', 'order_id'],
        'account.move': ['move_type'],
        'account.move.line': ['construction_job_id', 'construction_cost_code_id', 'balance', 'parent_state',
                              'display_type', 'construction_is_retention', 'date', 'partner_id', 'move_id'],
        'account.analytic.line': ['project_id', 'construction_cost_code_id', 'amount', 'employee_id', 'date'],
        'project.project': ['is_construction_job', 'date_start', 'company_id'],
    }

    project_id = fields.Many2one('project.project', string="Job", readonly=True)
    cost_code_id = fields.Many2one('construction.cost.code', string="Cost Code", readonly=True)
    cost_type = fields.Selection(COST_TYPES, readonly=True)
    source = fields.Selection([
        ('budget', 'Budget'),
        ('commitment', 'Purchase Order / Subcontract'),
        ('bill', 'Vendor Bill'),
        ('labour', 'Timesheet'),
    ], readonly=True)
    date = fields.Date(readonly=True)
    partner_id = fields.Many2one('res.partner', string="Supplier", readonly=True)
    company_id = fields.Many2one('res.company', readonly=True)
    budget = fields.Float(readonly=True, string="Budget")
    committed = fields.Float(readonly=True)
    actual = fields.Float(readonly=True, string="Actual Cost")

    @property
    def _table_sql(self):
        # The query is custom, so the fields of _depends must be flushed explicitly
        to_flush = [
            self.env[model_name]._fields[field_name]
            for model_name, field_names in self._depends.items()
            for field_name in field_names
        ]
        return SQL("""(
            SELECT row_number() OVER () AS id, u.*, cc.cost_type
              FROM (
                SELECT b.project_id, b.cost_code_id, 'budget' AS source, p.date_start AS date,
                       NULL::integer AS partner_id, p.company_id,
                       b.revised_budget AS budget, 0.0 AS committed, 0.0 AS actual
                  FROM construction_budget_line b
                  JOIN project_project p ON p.id = b.project_id
                 UNION ALL
                SELECT l.construction_job_id, l.construction_cost_code_id, 'commitment', o.date_order::date,
                       o.partner_id, o.company_id,
                       0.0, l.price_subtotal / COALESCE(NULLIF(o.currency_rate, 0), 1.0), 0.0
                  FROM purchase_order_line l
                  JOIN purchase_order o ON o.id = l.order_id
                 WHERE l.construction_job_id IS NOT NULL
                   AND o.state = 'purchase'
                   AND l.display_type IS NULL
                 UNION ALL
                SELECT aml.construction_job_id, aml.construction_cost_code_id, 'bill', aml.date,
                       aml.partner_id, aml.company_id,
                       0.0, 0.0, aml.balance
                  FROM account_move_line aml
                  JOIN account_move m ON m.id = aml.move_id
                 WHERE aml.construction_job_id IS NOT NULL
                   AND aml.parent_state = 'posted'
                   AND m.move_type IN ('in_invoice', 'in_refund')
                   AND aml.display_type = 'product'
                   AND aml.construction_is_retention IS NOT TRUE
                 UNION ALL
                SELECT a.project_id, a.construction_cost_code_id, 'labour', a.date,
                       NULL, a.company_id,
                       0.0, 0.0, -a.amount
                  FROM account_analytic_line a
                  JOIN project_project p ON p.id = a.project_id
                 WHERE a.employee_id IS NOT NULL
                   AND p.is_construction_job
              ) u
              LEFT JOIN construction_cost_code cc ON cc.id = u.cost_code_id
        )""", to_flush=to_flush)
