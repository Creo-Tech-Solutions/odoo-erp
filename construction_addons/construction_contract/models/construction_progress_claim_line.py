from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ConstructionProgressClaimLine(models.Model):
    _name = 'construction.progress.claim.line'
    _description = 'Progress Claim Line'
    _order = 'claim_id, sequence, id'

    claim_id = fields.Many2one('construction.progress.claim', required=True, index=True, ondelete='cascade')
    currency_id = fields.Many2one(related='claim_id.currency_id')
    sequence = fields.Integer(default=10)
    contract_item_id = fields.Many2one('construction.contract.item', required=True, index=True, ondelete='restrict')
    name = fields.Char(related='contract_item_id.name')
    is_variation = fields.Boolean(compute='_compute_is_variation')
    contract_value = fields.Monetary(related='contract_item_id.amount', store=True, currency_field='currency_id')
    previous_value = fields.Monetary(currency_field='currency_id', readonly=True, string="Previously Claimed")
    previous_percent = fields.Float(compute='_compute_values', store=True, string="Previous %")
    percent_complete = fields.Float(string="% Complete to Date")
    value_to_date = fields.Monetary(compute='_compute_values', store=True, currency_field='currency_id', string="Value to Date")
    this_period_value = fields.Monetary(compute='_compute_values', store=True, currency_field='currency_id', string="This Claim")

    _percent_range = models.Constraint(
        'CHECK (percent_complete >= 0 AND percent_complete <= 100)',
        "Percent complete must be between 0 and 100.",
    )

    @api.depends('contract_item_id.variation_id')
    def _compute_is_variation(self):
        for line in self:
            line.is_variation = bool(line.contract_item_id.variation_id)

    @api.constrains('percent_complete')
    def _check_percent_complete(self):
        for line in self:
            if not 0 <= line.percent_complete <= 100:
                raise ValidationError(self.env._("Percent complete must be between 0 and 100 (%s).", line.name))

    @api.depends('contract_value', 'percent_complete', 'previous_value')
    def _compute_values(self):
        for line in self:
            line.previous_percent = line.previous_value / line.contract_value * 100 if line.contract_value else 0.0
            line.value_to_date = line.currency_id.round(line.contract_value * line.percent_complete / 100.0) \
                if line.currency_id else line.contract_value * line.percent_complete / 100.0
            line.this_period_value = line.value_to_date - line.previous_value
