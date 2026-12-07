from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ConstructionSubcontractClaimLine(models.Model):
    _name = 'construction.subcontract.claim.line'
    _description = 'Subcontractor Claim Line'
    _order = 'claim_id, sequence, id'

    claim_id = fields.Many2one('construction.subcontract.claim', required=True, index=True, ondelete='cascade')
    currency_id = fields.Many2one(related='claim_id.currency_id')
    sequence = fields.Integer(default=10)
    purchase_line_id = fields.Many2one('purchase.order.line', string="Subcontract Item", required=True, ondelete='restrict')
    name = fields.Text(related='purchase_line_id.name')
    cost_code_id = fields.Many2one(related='purchase_line_id.construction_cost_code_id')
    contract_value = fields.Monetary(related='purchase_line_id.price_subtotal', store=True, currency_field='currency_id')
    previous_value = fields.Monetary(currency_field='currency_id', readonly=True, string="Previously Assessed")
    percent_complete = fields.Float(string="% Complete to Date")
    value_to_date = fields.Monetary(compute='_compute_values', store=True, currency_field='currency_id')
    this_period_value = fields.Monetary(compute='_compute_values', store=True, currency_field='currency_id', string="This Claim")

    _percent_range = models.Constraint(
        'CHECK (percent_complete >= 0 AND percent_complete <= 100)',
        "Percent complete must be between 0 and 100.",
    )

    @api.constrains('percent_complete')
    def _check_percent_complete(self):
        for line in self:
            if not 0 <= line.percent_complete <= 100:
                raise ValidationError(self.env._("Percent complete must be between 0 and 100 (%s).", line.name))

    @api.depends('contract_value', 'percent_complete', 'previous_value')
    def _compute_values(self):
        for line in self:
            value = line.contract_value * line.percent_complete / 100.0
            line.value_to_date = line.currency_id.round(value) if line.currency_id else value
            line.this_period_value = line.value_to_date - line.previous_value
