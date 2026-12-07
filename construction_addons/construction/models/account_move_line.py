from odoo import fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    construction_job_id = fields.Many2one(
        'project.project', string="Job", index='btree_not_null',
        domain="[('is_construction_job', '=', True)]")
    construction_cost_code_id = fields.Many2one('construction.cost.code', string="Cost Code", index='btree_not_null')
    construction_is_retention = fields.Boolean(
        string="Retention Line", copy=False,
        help="Retention withheld or released. Excluded from job cost so that cost is reported gross.")
