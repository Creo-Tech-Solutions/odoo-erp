from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_is_zero


class ConstructionProgressClaim(models.Model):
    _name = 'construction.progress.claim'
    _description = 'Progress Claim (Payment Claim)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'project_id, claim_number desc, id desc'

    name = fields.Char(string="Reference", required=True, copy=False, readonly=True, default=lambda self: self.env._("New"))
    project_id = fields.Many2one(
        'project.project', string="Job", required=True, index=True, tracking=True,
        domain="[('is_construction_job', '=', True)]")
    partner_id = fields.Many2one(related='project_id.partner_id', string="Client", store=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    claim_number = fields.Integer(readonly=True, copy=False, help="Sequential claim number for this job.")
    claim_date = fields.Date(string="Claim Date", default=fields.Date.context_today, required=True)
    period_end = fields.Date(string="Work Up To", default=fields.Date.context_today, required=True)
    due_date = fields.Date(compute='_compute_due_date', store=True, readonly=False,
                           help="Payment due date under the contract / Security of Payment Act.")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('certified', 'Certified'),
        ('invoiced', 'Invoiced'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, tracking=True, copy=False)
    line_ids = fields.One2many('construction.progress.claim.line', 'claim_id', string="Claim Lines")
    retention_percent = fields.Float(string="Retention Rate %", readonly=True)
    retention_cap_amount = fields.Monetary(currency_field='currency_id', readonly=True,
                                           string="Retention Cap", help="Maximum retention for the contract.")
    previous_retention = fields.Monetary(currency_field='currency_id', readonly=True, string="Retention Previously Held")

    contract_value = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Contract Sum")
    gross_to_date = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Completed to Date")
    previous_gross = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Less Previous Claims")
    this_period_gross = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="This Claim (Gross)")
    retention_to_date = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id')
    retention_this_claim = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Less Retention")
    net_claim = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Amount Claimed (excl. GST)")
    percent_complete = fields.Float(compute='_compute_totals', store=True, string="% Complete")

    certified_amount = fields.Monetary(
        currency_field='currency_id', tracking=True, copy=False, string="Scheduled Amount (excl. GST)",
        help="Amount the superintendent/client proposes to pay in the payment schedule.")
    certified_date = fields.Date(string="Payment Schedule Date", copy=False)
    certification_note = fields.Text(string="Reasons for Withholding", copy=False,
                                     help="If the scheduled amount is less than the claimed amount, the reasons given.")
    invoice_id = fields.Many2one('account.move', string="Tax Invoice", readonly=True, copy=False)
    payment_state = fields.Selection(related='invoice_id.payment_state', string="Payment")
    sopa_statement = fields.Boolean(
        string="Endorse as SOPA Payment Claim", default=True,
        help="Print the Security of Payment Act endorsement on the claim.")
    notes = fields.Html()

    _project_claim_number_uniq = models.Constraint(
        'UNIQUE (project_id, claim_number)',
        "Claim numbers must be unique per job.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            project = self.env['project.project'].browse(vals.get('project_id'))
            if self.search_count([('project_id', '=', project.id), ('state', '=', 'draft')]):
                raise UserError(self.env._("Job %s already has a draft claim. Submit or cancel it first.", project.display_name))
            last = self.search([('project_id', '=', project.id)], order='claim_number desc', limit=1)
            vals['claim_number'] = last.claim_number + 1
            if vals.get('name', self.env._("New")) == self.env._("New"):
                vals['name'] = f"{project.job_number or project.name} / PC{vals['claim_number']:02d}"
        claims = super().create(vals_list)
        claims._prepare_claim_lines()
        return claims

    @api.depends('claim_date', 'project_id.claim_payment_days')
    def _compute_due_date(self):
        for claim in self:
            if claim.claim_date:
                claim.due_date = claim.claim_date + timedelta(days=claim.project_id.claim_payment_days or 0)
            else:
                claim.due_date = False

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
            claim.net_claim = claim.this_period_gross - claim.retention_this_claim
            claim.percent_complete = gross_to_date / contract_value * 100 if contract_value else 0.0

    # ------------------------------------------------------------------
    # Line preparation
    # ------------------------------------------------------------------

    def _get_previous_claim(self):
        self.ensure_one()
        return self.search([
            ('project_id', '=', self.project_id.id),
            ('claim_number', '<', self.claim_number),
            ('state', 'not in', ('draft', 'cancelled')),
        ], order='claim_number desc', limit=1)

    def _prepare_claim_lines(self):
        """ (Re)build the claim lines from the job's schedule of values, carrying previous values forward. """
        for claim in self:
            if claim.state != 'draft':
                continue
            project = claim.project_id
            previous = claim._get_previous_claim()
            previous_by_item = {line.contract_item_id: line.value_to_date for line in previous.line_ids}
            current_by_item = {line.contract_item_id: line.percent_complete for line in claim.line_ids}
            claim.line_ids.unlink()
            line_vals = []
            for item in project.contract_item_ids:
                previous_value = previous_by_item.get(item, 0.0)
                previous_percent = previous_value / item.amount * 100 if item.amount else 0.0
                line_vals.append({
                    'claim_id': claim.id,
                    'contract_item_id': item.id,
                    'sequence': item.sequence,
                    'previous_value': previous_value,
                    'percent_complete': max(current_by_item.get(item, previous_percent), previous_percent),
                })
            self.env['construction.progress.claim.line'].create(line_vals)
            claim.write({
                'retention_percent': project.retention_percent,
                'retention_cap_amount': project.revised_contract_sum * project.retention_cap_percent / 100.0,
                'previous_retention': previous.retention_to_date,
            })

    def action_refresh_lines(self):
        self._prepare_claim_lines()

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------

    def action_submit(self):
        for claim in self:
            if claim.state != 'draft':
                continue
            if float_is_zero(claim.this_period_gross, precision_rounding=claim.currency_id.rounding):
                raise UserError(self.env._("Claim %s has no value this period. Update the % complete first.", claim.name))
            if claim.line_ids.filtered(lambda l: float_compare(l.percent_complete, 100.0, precision_digits=2) > 0):
                raise UserError(self.env._("A line cannot be claimed beyond 100%."))
        self.write({'state': 'submitted'})

    def action_certify(self):
        for claim in self:
            if claim.state != 'submitted':
                raise UserError(self.env._("Only submitted claims can be certified."))
            vals = {'state': 'certified'}
            if not claim.certified_amount:
                vals['certified_amount'] = claim.net_claim
            if not claim.certified_date:
                vals['certified_date'] = fields.Date.context_today(claim)
            claim.write(vals)

    def action_create_invoice(self):
        for claim in self:
            if claim.state != 'certified':
                raise UserError(self.env._("Certify claim %s before invoicing it.", claim.name))
            claim.invoice_id = self.env['account.move'].create(claim._prepare_invoice_values())
            claim.state = 'invoiced'
        if len(self) == 1:
            return self.action_view_invoice()
        return True

    def action_cancel(self):
        for claim in self:
            if claim.invoice_id and claim.invoice_id.state == 'posted':
                raise UserError(self.env._("Reverse the posted invoice of %s before cancelling it.", claim.name))
            claim.invoice_id.filtered(lambda m: m.state == 'draft').unlink()
        self.write({'state': 'cancelled', 'invoice_id': False})

    def action_reset_draft(self):
        for claim in self:
            if self.search_count([('project_id', '=', claim.project_id.id), ('claim_number', '>', claim.claim_number),
                                  ('state', '!=', 'cancelled')]):
                raise UserError(self.env._("A later claim exists for this job; %s cannot be reset.", claim.name))
            if self.search_count([('project_id', '=', claim.project_id.id), ('state', '=', 'draft'), ('id', '!=', claim.id)]):
                raise UserError(self.env._("This job already has a draft claim."))
        self.write({'state': 'draft', 'certified_amount': 0.0, 'certified_date': False})

    def action_view_invoice(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.invoice_id.id,
            'view_mode': 'form',
        }

    # ------------------------------------------------------------------
    # Invoicing
    # ------------------------------------------------------------------

    def _get_claim_product(self):
        return self.env.ref('construction_contract.product_progress_claim', raise_if_not_found=False) or self.env['product.product']

    def _prepare_invoice_values(self):
        self.ensure_one()
        company = self.company_id or self.env.company
        product = self._get_claim_product()
        sale_tax = company.account_sale_tax_id
        lines = []
        for line in self.line_ids.filtered(lambda l: not self.currency_id.is_zero(l.this_period_value)):
            lines.append(fields.Command.create({
                'product_id': product.id,
                'name': f"{line.name} ({line.percent_complete:.1f}% complete)",
                'quantity': 1.0,
                'price_unit': line.this_period_value,
                'tax_ids': [fields.Command.set(sale_tax.ids)],
                'construction_job_id': self.project_id.id,
                'construction_cost_code_id': line.contract_item_id.cost_code_id.id,
            }))
        if not self.currency_id.is_zero(self.retention_this_claim):
            lines.append(fields.Command.create({
                'name': self.env._("Retention withheld (%(rate)s%%)", rate=self.retention_percent),
                'quantity': 1.0,
                'price_unit': -self.retention_this_claim,
                'account_id': company._construction_get_retention_account('receivable').id,
                'tax_ids': [fields.Command.clear()],
                'construction_job_id': self.project_id.id,
                'construction_is_retention': True,
            }))
        adjustment = self.certified_amount - self.net_claim
        if not self.currency_id.is_zero(adjustment):
            lines.append(fields.Command.create({
                'product_id': product.id,
                'name': self.env._("Adjustment per payment schedule dated %s", self.certified_date or ''),
                'quantity': 1.0,
                'price_unit': adjustment,
                'tax_ids': [fields.Command.set(sale_tax.ids)],
                'construction_job_id': self.project_id.id,
            }))
        return {
            'move_type': 'out_invoice',
            'partner_id': self.partner_id.id,
            'company_id': company.id,
            'invoice_date': self.claim_date,
            'invoice_date_due': self.due_date,
            'ref': self.name,
            'invoice_origin': self.name,
            'narration': self.env._("Progress claim %(claim)s for work completed up to %(date)s.",
                                    claim=self.name, date=self.period_end),
            'invoice_line_ids': lines,
        }
