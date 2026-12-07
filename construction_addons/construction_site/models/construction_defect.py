from odoo import api, fields, models


class ConstructionDefect(models.Model):
    _name = 'construction.defect'
    _description = 'Defect / Punch List Item'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, id desc'

    name = fields.Char(string="Number", required=True, copy=False, readonly=True, default=lambda self: self.env._("New"))
    title = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one(
        'project.project', string="Job", required=True, index=True,
        domain="[('is_construction_job', '=', True)]")
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    stage = fields.Selection([
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('ready', 'Ready for Inspection'),
        ('closed', 'Closed'),
    ], default='open', required=True, tracking=True, group_expand=True)
    defect_type = fields.Selection([
        ('punch', 'Pre-Handover Punch List'),
        ('dlp', 'Defects Liability Period'),
        ('qa', 'Quality / ITP Non-conformance'),
    ], default='punch', required=True)
    priority = fields.Selection([('0', 'Low'), ('1', 'Medium'), ('2', 'High'), ('3', 'Critical')], default='1')
    location = fields.Char(help="e.g. Level 1, Bathroom 2, north wall")
    cost_code_id = fields.Many2one('construction.cost.code', string="Trade")
    responsible_partner_id = fields.Many2one('res.partner', string="Responsible Subcontractor", tracking=True)
    user_id = fields.Many2one('res.users', string="Supervisor", default=lambda self: self.env.user)
    date_raised = fields.Date(default=fields.Date.context_today)
    date_due = fields.Date(string="Rectify By", tracking=True)
    date_closed = fields.Date(readonly=True, copy=False)
    description = fields.Html()
    image_before = fields.Image(string="Photo (Before)", max_width=1024, max_height=1024)
    image_after = fields.Image(string="Photo (After)", max_width=1024, max_height=1024)
    color = fields.Integer()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', self.env._("New")) == self.env._("New"):
                vals['name'] = self.env['ir.sequence'].next_by_code('construction.defect') or self.env._("New")
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('stage') == 'closed':
            vals['date_closed'] = fields.Date.context_today(self)
        elif 'stage' in vals:
            vals['date_closed'] = False
        return super().write(vals)

    def action_start(self):
        self.stage = 'in_progress'

    def action_ready(self):
        self.stage = 'ready'

    def action_close(self):
        self.stage = 'closed'

    def action_reopen(self):
        self.stage = 'open'
