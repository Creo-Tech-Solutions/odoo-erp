from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    construction_job_id = fields.Many2one(
        'project.project', string="Job", index='btree_not_null', tracking=True,
        domain="[('is_construction_job', '=', True)]",
        help="Default job for the lines of this order. Costs are committed against the job budget once confirmed.")

    @api.onchange('construction_job_id')
    def _onchange_construction_job_id(self):
        for line in self.order_line:
            line.construction_job_id = self.construction_job_id
