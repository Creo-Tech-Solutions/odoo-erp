from odoo import api, fields, models
from odoo.exceptions import UserError


class ConstructionVariation(models.Model):
    _name = 'construction.variation'
    _description = 'Contract Variation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(string="Number", required=True, copy=False, readonly=True, default=lambda self: self.env._("New"))
    title = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one(
        'project.project', string="Job", required=True, index=True, tracking=True,
        domain="[('is_construction_job', '=', True)]")
    partner_id = fields.Many2one(related='project_id.partner_id', string="Client")
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    date = fields.Date(default=fields.Date.context_today, required=True)
    origin = fields.Selection([
        ('client', 'Client Request'),
        ('design', 'Design Change'),
        ('latent', 'Latent Condition'),
        ('provisional', 'Provisional Sum / Prime Cost Adjustment'),
        ('authority', 'Authority Requirement'),
        ('other', 'Other'),
    ], default='client', required=True)
    description = fields.Html()
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, tracking=True, copy=False)
    amount = fields.Monetary(
        string="Price (excl. GST)", currency_field='currency_id', tracking=True,
        help="Amount added to (or deducted from, if negative) the contract sum.")
    cost_estimate = fields.Monetary(
        string="Cost Estimate", currency_field='currency_id',
        help="Expected cost to the builder; added to the job budget on approval.")
    cost_code_id = fields.Many2one('construction.cost.code', string="Budget Cost Code")
    margin = fields.Monetary(compute='_compute_margin', currency_field='currency_id')
    time_extension_days = fields.Integer(string="Extension of Time (days)", tracking=True)
    submitted_date = fields.Date(readonly=True, copy=False)
    approved_date = fields.Date(readonly=True, copy=False)
    approved_by = fields.Char(string="Approved By (Client)", copy=False)
    client_reference = fields.Char(string="Client Instruction Ref.")
    rejection_reason = fields.Char(copy=False)
    contract_item_id = fields.Many2one('construction.contract.item', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', self.env._("New")) == self.env._("New"):
                vals['name'] = self.env['ir.sequence'].next_by_code('construction.variation') or self.env._("New")
        return super().create(vals_list)

    @api.depends('amount', 'cost_estimate')
    def _compute_margin(self):
        for variation in self:
            variation.margin = variation.amount - variation.cost_estimate

    def action_submit(self):
        self.write({'state': 'submitted', 'submitted_date': fields.Date.context_today(self)})

    def action_approve(self):
        for variation in self:
            if variation.state not in ('draft', 'submitted'):
                raise UserError(self.env._("Only draft or submitted variations can be approved."))
            if variation.cost_estimate and not variation.cost_code_id:
                raise UserError(self.env._("Set a budget cost code on %s to load its cost estimate into the budget.", variation.name))
            variation.contract_item_id = self.env['construction.contract.item'].create({
                'project_id': variation.project_id.id,
                'sequence': 1000,
                'name': f"{variation.name} {variation.title}",
                'cost_code_id': variation.cost_code_id.id,
                'amount': variation.amount,
                'variation_id': variation.id,
            })
            if variation.cost_estimate:
                self.env['construction.budget.line']._add_budget_adjustment(
                    variation.project_id, variation.cost_code_id, variation.cost_estimate)
            variation.write({'state': 'approved', 'approved_date': fields.Date.context_today(variation)})

    def action_reject(self):
        self.state = 'rejected'

    def action_cancel(self):
        for variation in self:
            if variation.state == 'approved':
                raise UserError(self.env._(
                    "%s is approved. Raise a new (negative) variation instead of cancelling it.", variation.name))
        self.state = 'cancelled'

    def action_reset_draft(self):
        self.state = 'draft'
