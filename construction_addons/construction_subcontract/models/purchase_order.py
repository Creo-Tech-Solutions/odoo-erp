from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    is_subcontract = fields.Boolean(string="Subcontract", index=True, copy=True)
    subcontract_scope = fields.Html(string="Scope of Works")
    subcontract_retention_percent = fields.Float(string="Retention per Claim %", default=5.0)
    subcontract_retention_cap_percent = fields.Float(string="Retention Cap %", default=5.0)
    subcontract_payment_days = fields.Integer(string="Payment Terms (days)", default=30)
    subcontractor_compliance = fields.Selection(related='partner_id.subcontractor_compliance')
    subcontract_claim_ids = fields.One2many('construction.subcontract.claim', 'order_id', string="Subcontractor Claims")
    subcontract_claim_count = fields.Integer(compute='_compute_subcontract_figures')
    subcontract_claimed = fields.Monetary(compute='_compute_subcontract_figures', string="Claimed to Date", currency_field='currency_id')
    subcontract_retention_held = fields.Monetary(compute='_compute_subcontract_figures', string="Retention Held", currency_field='currency_id')
    subcontract_percent_claimed = fields.Float(compute='_compute_subcontract_figures', string="% Claimed")

    @api.depends('subcontract_claim_ids.state', 'subcontract_claim_ids.gross_to_date', 'subcontract_claim_ids.retention_to_date', 'amount_untaxed')
    def _compute_subcontract_figures(self):
        for order in self:
            claims = order.subcontract_claim_ids.filtered(lambda c: c.state not in ('draft', 'cancelled'))
            last = claims.sorted('claim_number')[-1:]
            order.subcontract_claim_count = len(order.subcontract_claim_ids)
            order.subcontract_claimed = last.gross_to_date
            order.subcontract_retention_held = last.retention_to_date
            order.subcontract_percent_claimed = last.gross_to_date / order.amount_untaxed * 100 if order.amount_untaxed else 0.0

    def action_new_subcontract_claim(self):
        self.ensure_one()
        claim = self.env['construction.subcontract.claim'].create({'order_id': self.id})
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'construction.subcontract.claim',
            'res_id': claim.id,
            'view_mode': 'form',
        }

    def action_view_subcontract_claims(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Subcontractor Claims"),
            'res_model': 'construction.subcontract.claim',
            'view_mode': 'list,form',
            'domain': [('order_id', '=', self.id)],
            'context': {'default_order_id': self.id},
        }
