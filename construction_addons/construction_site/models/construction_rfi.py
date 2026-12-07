from odoo import api, fields, models


class ConstructionRfi(models.Model):
    _name = 'construction.rfi'
    _description = 'Request for Information'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string="Number", required=True, copy=False, readonly=True, default=lambda self: self.env._("New"))
    subject = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one(
        'project.project', string="Job", required=True, index=True,
        domain="[('is_construction_job', '=', True)]")
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('open', 'Issued'),
        ('answered', 'Answered'),
        ('closed', 'Closed'),
    ], default='draft', required=True, tracking=True)
    priority = fields.Selection([('0', 'Normal'), ('1', 'Urgent')], default='0')
    raised_by_id = fields.Many2one('res.users', default=lambda self: self.env.user, string="Raised By")
    assigned_partner_id = fields.Many2one('res.partner', string="Directed To", tracking=True,
                                          help="Architect, engineer or consultant expected to respond.")
    date_issued = fields.Date(readonly=True, copy=False)
    date_required = fields.Date(string="Response Required By", tracking=True)
    date_answered = fields.Date(readonly=True, copy=False)
    is_overdue = fields.Boolean(compute='_compute_is_overdue', search='_search_is_overdue')
    drawing_reference = fields.Char(string="Drawing / Spec Reference")
    cost_code_id = fields.Many2one('construction.cost.code', string="Trade")
    question = fields.Html(required=True)
    proposed_solution = fields.Html()
    answer = fields.Html(tracking=True)
    cost_impact = fields.Boolean(string="Potential Cost Impact")
    time_impact = fields.Boolean(string="Potential Time Impact")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', self.env._("New")) == self.env._("New"):
                vals['name'] = self.env['ir.sequence'].next_by_code('construction.rfi') or self.env._("New")
        return super().create(vals_list)

    @api.depends('date_required', 'state')
    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for rfi in self:
            rfi.is_overdue = rfi.state == 'open' and bool(rfi.date_required) and rfi.date_required < today

    def _search_is_overdue(self, operator, value):
        if operator != 'in':
            return NotImplemented
        return [('state', '=', 'open'), ('date_required', '<', fields.Date.context_today(self))]

    def action_issue(self):
        self.write({'state': 'open', 'date_issued': fields.Date.context_today(self)})

    def action_answer(self):
        self.write({'state': 'answered', 'date_answered': fields.Date.context_today(self)})

    def action_close(self):
        self.state = 'closed'

    def action_reopen(self):
        self.state = 'open'
