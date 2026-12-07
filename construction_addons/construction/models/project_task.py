from odoo import fields, models


class ProjectTask(models.Model):
    _inherit = 'project.task'

    construction_cost_code_id = fields.Many2one(
        'construction.cost.code', string="Cost Code", index='btree_not_null',
        help="Labour booked on this task is costed against this cost code.")
    is_construction_job = fields.Boolean(related='project_id.is_construction_job')
