from odoo import api, fields, models


class ConstructionContractItem(models.Model):
    _name = 'construction.contract.item'
    _description = 'Schedule of Values Item'
    _order = 'project_id, sequence, id'

    project_id = fields.Many2one('project.project', string="Job", required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    sequence = fields.Integer(default=10)
    name = fields.Char(string="Description", required=True)
    cost_code_id = fields.Many2one('construction.cost.code', string="Cost Code")
    amount = fields.Monetary(string="Contract Value", currency_field='currency_id', required=True)
    variation_id = fields.Many2one('construction.variation', string="Variation", readonly=True, index='btree_not_null', ondelete='restrict')
    claim_line_ids = fields.One2many('construction.progress.claim.line', 'contract_item_id')
    claimed_to_date = fields.Monetary(compute='_compute_claimed', currency_field='currency_id')
    percent_claimed = fields.Float(compute='_compute_claimed', string="% Claimed")
    remaining_amount = fields.Monetary(compute='_compute_claimed', currency_field='currency_id', string="Remaining")

    @api.depends('amount', 'claim_line_ids.value_to_date', 'claim_line_ids.claim_id.state')
    def _compute_claimed(self):
        for item in self:
            lines = item.claim_line_ids.filtered(lambda l: l.claim_id.state != 'cancelled')
            last = lines.sorted(lambda l: (l.claim_id.claim_number, l.id))[-1:] if lines else lines
            item.claimed_to_date = last.value_to_date if last else 0.0
            item.percent_claimed = item.claimed_to_date / item.amount * 100 if item.amount else 0.0
            item.remaining_amount = item.amount - item.claimed_to_date
