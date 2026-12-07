from odoo import api, fields, models


class ConstructionEstimateLine(models.Model):
    _name = 'construction.estimate.line'
    _description = 'Estimate Line'
    _order = 'estimate_id, sequence, id'

    estimate_id = fields.Many2one('construction.estimate', required=True, index=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    display_type = fields.Selection([('line_section', 'Section'), ('line_note', 'Note')], default=False)
    currency_id = fields.Many2one(related='estimate_id.currency_id')
    cost_code_id = fields.Many2one('construction.cost.code', string="Cost Code")
    cost_type = fields.Selection(related='cost_code_id.cost_type')
    name = fields.Char(string="Description", required=True)
    product_id = fields.Many2one('product.product', string="Product")
    quantity = fields.Float(default=1.0, digits='Product Unit')
    uom_id = fields.Many2one('uom.uom', string="Unit")
    unit_cost = fields.Monetary(currency_field='currency_id')
    markup_percent = fields.Float(string="Markup %", default=lambda self: self._default_markup())
    cost_total = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Cost")
    sell_total = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Sell")

    @api.model
    def _default_markup(self):
        estimate_id = self.env.context.get('default_estimate_id')
        if estimate_id:
            return self.env['construction.estimate'].browse(estimate_id).default_markup
        return 15.0

    @api.depends('quantity', 'unit_cost', 'markup_percent', 'display_type')
    def _compute_totals(self):
        for line in self:
            if line.display_type:
                line.cost_total = line.sell_total = 0.0
                continue
            line.cost_total = line.quantity * line.unit_cost
            line.sell_total = line.cost_total * (1 + line.markup_percent / 100.0)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.name = self.product_id.display_name
            self.uom_id = self.product_id.uom_id
            self.unit_cost = self.product_id.standard_price
