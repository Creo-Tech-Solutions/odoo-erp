from odoo import api, fields, models


class ConstructionBudgetLine(models.Model):
    _name = 'construction.budget.line'
    _description = 'Job Budget Line'
    _order = 'project_id, sequence, cost_code_id, id'

    sequence = fields.Integer(default=10)
    project_id = fields.Many2one(
        'project.project', string="Job", required=True, index=True, ondelete='cascade',
        domain="[('is_construction_job', '=', True)]")
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    cost_code_id = fields.Many2one('construction.cost.code', string="Cost Code", required=True, index=True)
    cost_type = fields.Selection(related='cost_code_id.cost_type', store=True)
    name = fields.Char(string="Description")
    original_budget = fields.Monetary(currency_field='currency_id')
    budget_adjustment = fields.Monetary(
        currency_field='currency_id', string="Adjustments",
        help="Approved variations and budget transfers.")
    revised_budget = fields.Monetary(compute='_compute_revised_budget', store=True, currency_field='currency_id')
    committed_cost = fields.Monetary(compute='_compute_costs', currency_field='currency_id', string="Committed")
    actual_cost = fields.Monetary(compute='_compute_costs', currency_field='currency_id', string="Actual")
    uncommitted_budget = fields.Monetary(compute='_compute_costs', currency_field='currency_id', string="Uncommitted")
    forecast_override = fields.Monetary(
        currency_field='currency_id', string="Forecast Override",
        help="Manual forecast final cost for this line. Leave empty to forecast automatically "
             "as the greater of the revised budget and committed + uncommitted actual costs.")
    forecast_cost = fields.Monetary(compute='_compute_costs', currency_field='currency_id', string="Forecast Final Cost")
    variance = fields.Monetary(compute='_compute_costs', currency_field='currency_id')
    percent_spent = fields.Float(compute='_compute_costs', string="% Spent")

    _project_cost_code_uniq = models.Constraint(
        'UNIQUE (project_id, cost_code_id)',
        "Each cost code can only appear once in a job budget.",
    )

    @api.depends('original_budget', 'budget_adjustment')
    def _compute_revised_budget(self):
        for line in self:
            line.revised_budget = line.original_budget + line.budget_adjustment

    @api.depends('revised_budget', 'forecast_override')
    def _compute_costs(self):
        data = self.project_id._get_job_cost_data()
        for line in self:
            values = data.get((line.project_id.id, line.cost_code_id.id)) or {
                'committed': 0.0, 'actual': 0.0, 'actual_uncommitted': 0.0}
            line.committed_cost = values['committed']
            line.actual_cost = values['actual']
            line.uncommitted_budget = line.revised_budget - values['committed'] - values['actual_uncommitted']
            line.forecast_cost = line.forecast_override or max(
                line.revised_budget, values['committed'] + values['actual_uncommitted'])
            line.variance = line.revised_budget - line.forecast_cost
            line.percent_spent = values['actual'] / line.revised_budget * 100 if line.revised_budget else 0.0

    @api.model
    def _add_budget_adjustment(self, project, cost_code, amount):
        """ Add ``amount`` to the budget of ``cost_code`` on ``project``, creating the line if needed. """
        line = self.search([('project_id', '=', project.id), ('cost_code_id', '=', cost_code.id)], limit=1)
        if line:
            line.budget_adjustment += amount
        else:
            line = self.create({
                'project_id': project.id,
                'cost_code_id': cost_code.id,
                'name': cost_code.name,
                'budget_adjustment': amount,
            })
        return line
