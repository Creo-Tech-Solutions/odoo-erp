from odoo import api, fields, models


class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    construction_cost_code_id = fields.Many2one(
        'construction.cost.code', string="Cost Code", index='btree_not_null',
        compute='_compute_construction_cost_code_id', store=True, readonly=False)

    @api.depends('task_id.construction_cost_code_id')
    def _compute_construction_cost_code_id(self):
        for line in self:
            if line.task_id.construction_cost_code_id:
                line.construction_cost_code_id = line.task_id.construction_cost_code_id
