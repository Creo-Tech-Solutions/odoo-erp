from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError


class ConstructionEstimate(models.Model):
    _name = 'construction.estimate'
    _description = 'Construction Estimate'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(string="Reference", required=True, copy=False, readonly=True, default=lambda self: self.env._("New"))
    title = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one(
        'project.project', string="Job", index='btree_not_null', tracking=True,
        domain="[('is_construction_job', '=', True)]")
    partner_id = fields.Many2one('res.partner', string="Client", tracking=True)
    estimator_id = fields.Many2one('res.users', string="Estimator", default=lambda self: self.env.user)
    date = fields.Date(default=fields.Date.context_today, required=True)
    tender_due_date = fields.Date(string="Tender Due")
    validity_days = fields.Integer(string="Valid For (days)", default=30)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('won', 'Won'),
        ('lost', 'Lost'),
    ], default='draft', required=True, tracking=True, copy=False)
    line_ids = fields.One2many('construction.estimate.line', 'estimate_id', string="Bill of Quantities", copy=True)
    default_markup = fields.Float(string="Default Markup %", default=15.0)
    inclusions = fields.Html()
    exclusions = fields.Html()
    notes = fields.Html(string="Assumptions & Notes")
    cost_total = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Total Cost")
    sell_total = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Tender Price")
    margin_total = fields.Monetary(compute='_compute_totals', store=True, currency_field='currency_id', string="Margin")
    margin_percent = fields.Float(compute='_compute_totals', store=True, string="Margin %")
    lost_reason = fields.Char()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', self.env._("New")) == self.env._("New"):
                vals['name'] = self.env['ir.sequence'].next_by_code('construction.estimate') or self.env._("New")
        return super().create(vals_list)

    @api.depends('line_ids.cost_total', 'line_ids.sell_total')
    def _compute_totals(self):
        for estimate in self:
            lines = estimate.line_ids.filtered(lambda l: not l.display_type)
            estimate.cost_total = sum(lines.mapped('cost_total'))
            estimate.sell_total = sum(lines.mapped('sell_total'))
            estimate.margin_total = estimate.sell_total - estimate.cost_total
            estimate.margin_percent = (
                estimate.margin_total / estimate.sell_total * 100 if estimate.sell_total else 0.0)

    @api.onchange('project_id')
    def _onchange_project_id(self):
        if self.project_id.partner_id:
            self.partner_id = self.project_id.partner_id

    def action_apply_default_markup(self):
        for estimate in self:
            estimate.line_ids.filtered(lambda l: not l.display_type).markup_percent = estimate.default_markup

    def action_submit(self):
        self.state = 'submitted'

    def action_mark_lost(self):
        self.state = 'lost'

    def action_reset_draft(self):
        self.state = 'draft'

    def action_mark_won(self):
        """ Win the tender: create the job if needed, load the budget and set the contract sum. """
        for estimate in self:
            if not estimate.line_ids.filtered(lambda l: not l.display_type):
                raise UserError(self.env._("Add at least one line to estimate %s before marking it as won.", estimate.name))
            if not estimate.project_id:
                estimate.project_id = self.env['project.project'].create(estimate._prepare_job_values())
            estimate._create_budget_from_estimate()
            estimate._apply_won_estimate_to_contract()
            estimate.state = 'won'
            estimate.project_id.construction_phase = 'preconstruction'
        if len(self) == 1:
            return self.project_id._get_construction_job_action()
        return True

    def _prepare_job_values(self):
        self.ensure_one()
        return {
            'name': self.title,
            'partner_id': self.partner_id.id,
            'is_construction_job': True,
            'company_id': self.company_id.id,
            'estimator_id': self.estimator_id.id,
        }

    def _create_budget_from_estimate(self):
        """ Load the estimate cost (grouped by cost code) into the job budget. """
        self.ensure_one()
        cost_by_code = defaultdict(float)
        for line in self.line_ids.filtered(lambda l: not l.display_type):
            cost_by_code[line.cost_code_id] += line.cost_total
        BudgetLine = self.env['construction.budget.line']
        for cost_code, cost in cost_by_code.items():
            if not cost_code:
                continue
            existing = BudgetLine.search([('project_id', '=', self.project_id.id), ('cost_code_id', '=', cost_code.id)], limit=1)
            if existing:
                existing.original_budget = cost
            else:
                BudgetLine.create({
                    'project_id': self.project_id.id,
                    'cost_code_id': cost_code.id,
                    'name': cost_code.name,
                    'sequence': int(''.join(filter(str.isdigit, cost_code.code)) or 10),
                    'original_budget': cost,
                })

    def _apply_won_estimate_to_contract(self):
        """ Hook: set the contract sum. Extended by construction_contract to build the schedule of values. """
        self.ensure_one()
        self.project_id.contract_sum = self.sell_total
