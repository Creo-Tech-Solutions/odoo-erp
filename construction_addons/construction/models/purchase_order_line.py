from odoo import api, fields, models


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    construction_job_id = fields.Many2one(
        'project.project', string="Job", index='btree_not_null',
        compute='_compute_construction_job_id', store=True, readonly=False, precompute=True,
        domain="[('is_construction_job', '=', True)]")
    construction_cost_code_id = fields.Many2one('construction.cost.code', string="Cost Code", index='btree_not_null')

    @api.depends('order_id.construction_job_id')
    def _compute_construction_job_id(self):
        for line in self:
            if not line.construction_job_id:
                line.construction_job_id = line.order_id.construction_job_id

    def _prepare_account_move_line(self, move=False):
        res = super()._prepare_account_move_line(move)
        res.update({
            'construction_job_id': self.construction_job_id.id,
            'construction_cost_code_id': self.construction_cost_code_id.id,
        })
        return res
