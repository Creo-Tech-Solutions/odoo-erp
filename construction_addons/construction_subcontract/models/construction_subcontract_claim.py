from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class ConstructionSubcontractClaim(models.Model):
    _name = 'construction.subcontract.claim'
    _description = 'Subcontractor Progress Claim'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'order_id, claim_number desc, id desc'

    name = fields.Char(string="Reference", required=True, copy=False, readonly=True, default=lambda self: self.env._("New"))
    order_id = fields.Many2one(
        'purchase.order', string="Subcontract", required=True, index=True, tracking=True,
        domain="[('is_subcontract', '=', True), ('state', '=', 'purchase')]")
    partner_id = fields.Many2one(related='order_id.partner_id', string="Subcontractor", store=True)
    project_id = fields.Many2one(related='order_id.construction_job_id', string="Job", store=True, index=True)
    company_id = fields.Many2one(related='order_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='order_id.currency_id')
    subcontractor_compliance = fields.Selection(related='partner_id.subcontractor_compliance')
    claim_number = fields.Integer(readonly=True, copy=False)
    supplier_reference = fields.Char(string="Subcontractor Claim Ref.")
    claim_date = fields.Date(string="Received", default=fields.Date.context_today, required=True)
    period_end = fields.Date(string="Work Up To", default=fields.Date.context_today, required=True)
    due_date = fields.Date(compute='_compute_due_date', store=True, readonly=False)
    state = fields.Selection([
        ('draft', 'Received'),
        ('approved', 'Payment Schedule Issued'),
        ('billed', 'Billed'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, tracking=True, copy=False)
    line_ids = fields.One2many('construction.subcontract.claim.line', 'claim_id')
    retention_percent = fields.Float(readonly=True, string="Retention Rate %")
    retention_cap_amount = fields.Monetary(currency_field='currency_id', readonly=True, string="Retention Cap")
    previous_retention = fields.Monetary(currency_field='currency_id', readonly=True, string="Retention Previously Held")
    contract_value = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Subcontract Value")
    claimed_amount = fields.Monetary(currency_field='currency_id', string="Amount Claimed by Sub",
                                     help="The amount the subcontractor claimed, for comparison with the assessed value.")
    gross_to_date = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Assessed to Date")
    previous_gross = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Less Previous")
    this_period_gross = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="This Claim (Gross)")
    retention_to_date = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id')
    retention_this_claim = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Less Retention")
    net_payable = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Scheduled Amount (excl. GST)")
    percent_complete = fields.Float(compute='_compute_totals', store=True, string="% Complete")
    withholding_reason = fields.Text(string="Reasons for Withholding",
                                     help="Required in the payment schedule when the scheduled amount is less than claimed.")
    bill_id = fields.Many2one('account.move', string="Vendor Bill", readonly=True, copy=False)
    payment_state = fields.Selection(related='bill_id.payment_state', string="Payment")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            order = self.env['purchase.order'].browse(vals.get('order_id'))
            if self.search_count([('order_id', '=', order.id), ('state', '=', 'draft')]):
                raise UserError(self.env._("Subcontract %s already has an open claim.", order.name))
            last = self.search([('order_id', '=', order.id)], order='claim_number desc', limit=1)
            vals['claim_number'] = last.claim_number + 1
            if vals.get('name', self.env._("New")) == self.env._("New"):
                vals['name'] = f"{order.name} / SC{vals['claim_number']:02d}"
        claims = super().create(vals_list)
        claims._prepare_claim_lines()
        return claims

    @api.depends('claim_date', 'order_id.subcontract_payment_days')
    def _compute_due_date(self):
        for claim in self:
            claim.due_date = claim.claim_date + timedelta(days=claim.order_id.subcontract_payment_days or 0) if claim.claim_date else False

    @api.depends('line_ids.contract_value', 'line_ids.value_to_date', 'line_ids.previous_value',
                 'retention_percent', 'retention_cap_amount', 'previous_retention')
    def _compute_totals(self):
        for claim in self:
            contract_value = sum(claim.line_ids.mapped('contract_value'))
            gross_to_date = sum(claim.line_ids.mapped('value_to_date'))
            previous_gross = sum(claim.line_ids.mapped('previous_value'))
            retention_to_date = gross_to_date * claim.retention_percent / 100.0
            if claim.retention_cap_amount:
                retention_to_date = min(retention_to_date, claim.retention_cap_amount)
            claim.contract_value = contract_value
            claim.gross_to_date = gross_to_date
            claim.previous_gross = previous_gross
            claim.this_period_gross = gross_to_date - previous_gross
            claim.retention_to_date = retention_to_date
            claim.retention_this_claim = retention_to_date - claim.previous_retention
            claim.net_payable = claim.this_period_gross - claim.retention_this_claim
            claim.percent_complete = gross_to_date / contract_value * 100 if contract_value else 0.0

    def _prepare_claim_lines(self):
        for claim in self:
            if claim.state != 'draft':
                continue
            order = claim.order_id
            previous = self.search([
                ('order_id', '=', order.id),
                ('claim_number', '<', claim.claim_number),
                ('state', 'not in', ('draft', 'cancelled')),
            ], order='claim_number desc', limit=1)
            previous_by_line = {line.purchase_line_id: line.value_to_date for line in previous.line_ids}
            claim.line_ids.unlink()
            vals = []
            for po_line in order.order_line.filtered(lambda l: not l.display_type):
                previous_value = previous_by_line.get(po_line, 0.0)
                vals.append({
                    'claim_id': claim.id,
                    'purchase_line_id': po_line.id,
                    'sequence': po_line.sequence,
                    'previous_value': previous_value,
                    'percent_complete': previous_value / po_line.price_subtotal * 100 if po_line.price_subtotal else 0.0,
                })
            self.env['construction.subcontract.claim.line'].create(vals)
            claim.write({
                'retention_percent': order.subcontract_retention_percent,
                'retention_cap_amount': order.amount_untaxed * order.subcontract_retention_cap_percent / 100.0,
                'previous_retention': previous.retention_to_date,
            })

    def action_refresh_lines(self):
        self._prepare_claim_lines()

    def action_approve(self):
        for claim in self:
            if claim.state != 'draft':
                continue
            if claim.subcontractor_compliance == 'expired':
                raise UserError(self.env._(
                    "%s has expired or missing insurance/licence details. Update the subcontractor's compliance before approving payment.",
                    claim.partner_id.display_name))
            if claim.line_ids.filtered(lambda l: float_compare(l.percent_complete, 100.0, precision_digits=2) > 0):
                raise UserError(self.env._("A line cannot be assessed beyond 100%."))
            if claim.currency_id.compare_amounts(claim.this_period_gross, 0.0) <= 0:
                raise UserError(self.env._("Claim %s has no value this period.", claim.name))
        self.write({'state': 'approved'})

    def action_create_bill(self):
        for claim in self:
            if claim.state != 'approved':
                raise UserError(self.env._("Approve claim %s before billing it.", claim.name))
            claim.bill_id = self.env['account.move'].create(claim._prepare_bill_values())
            claim.state = 'billed'
        if len(self) == 1:
            return self.action_view_bill()
        return True

    def action_cancel(self):
        for claim in self:
            if claim.bill_id and claim.bill_id.state == 'posted':
                raise UserError(self.env._("Reverse the posted bill of %s first.", claim.name))
            claim.bill_id.filtered(lambda m: m.state == 'draft').unlink()
        self.write({'state': 'cancelled', 'bill_id': False})

    def action_view_bill(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.bill_id.id,
            'view_mode': 'form',
        }

    def _prepare_bill_values(self):
        self.ensure_one()
        order = self.order_id
        lines = []
        for line in self.line_ids.filtered(lambda l: not self.currency_id.is_zero(l.this_period_value)):
            po_line = line.purchase_line_id
            vals = po_line._prepare_account_move_line()
            fraction = line.this_period_value / po_line.price_subtotal if po_line.price_subtotal else 0.0
            vals.update({
                'name': f"{po_line.name} ({line.percent_complete:.1f}% complete)",
                'quantity': po_line.product_qty * fraction,
                'construction_job_id': po_line.construction_job_id.id or order.construction_job_id.id,
                'construction_cost_code_id': po_line.construction_cost_code_id.id,
            })
            lines.append(fields.Command.create(vals))
        if not self.currency_id.is_zero(self.retention_this_claim):
            lines.append(fields.Command.create({
                'name': self.env._("Retention withheld (%(rate)s%%)", rate=self.retention_percent),
                'quantity': 1.0,
                'price_unit': -self.retention_this_claim,
                'account_id': self.company_id._construction_get_retention_account('payable').id,
                'tax_ids': [fields.Command.clear()],
                'construction_job_id': order.construction_job_id.id,
                'construction_is_retention': True,
            }))
        return {
            'move_type': 'in_invoice',
            'partner_id': self.partner_id.id,
            'company_id': self.company_id.id,
            'currency_id': self.currency_id.id,
            'invoice_date': self.claim_date,
            'invoice_date_due': self.due_date,
            'ref': self.supplier_reference or self.name,
            'invoice_origin': order.name,
            'invoice_line_ids': lines,
        }
