from odoo import api, fields, models


class ConstructionSafetyIncident(models.Model):
    _name = 'construction.safety.incident'
    _description = 'WHS Incident'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(string="Number", required=True, copy=False, readonly=True, default=lambda self: self.env._("New"))
    title = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one(
        'project.project', string="Job", required=True, index=True,
        domain="[('is_construction_job', '=', True)]")
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    date = fields.Datetime(string="Date & Time", required=True, default=fields.Datetime.now)
    incident_type = fields.Selection([
        ('injury', 'Injury / Illness'),
        ('near_miss', 'Near Miss'),
        ('property', 'Property / Plant Damage'),
        ('environmental', 'Environmental'),
        ('hazard', 'Hazard Observation'),
    ], required=True, default='near_miss', tracking=True)
    severity = fields.Selection([
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ], default='low', required=True, tracking=True)
    is_notifiable = fields.Boolean(
        string="Notifiable Incident", tracking=True,
        help="Death, serious injury/illness or dangerous incident that must be reported to the WHS regulator immediately.")
    regulator_reference = fields.Char(string="Regulator Notification Ref.")
    lost_time = fields.Boolean(string="Lost Time Injury")
    days_lost = fields.Integer()
    location = fields.Char()
    person_involved = fields.Char(string="Person(s) Involved")
    partner_id = fields.Many2one('res.partner', string="Employer / Subcontractor")
    reported_by_id = fields.Many2one('res.users', default=lambda self: self.env.user)
    description = fields.Html(required=True)
    immediate_action = fields.Html(string="Immediate Action Taken")
    root_cause = fields.Html(string="Investigation & Root Cause")
    corrective_action = fields.Html(string="Corrective / Preventive Actions")
    state = fields.Selection([
        ('reported', 'Reported'),
        ('investigating', 'Under Investigation'),
        ('closed', 'Closed'),
    ], default='reported', required=True, tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', self.env._("New")) == self.env._("New"):
                vals['name'] = self.env['ir.sequence'].next_by_code('construction.safety.incident') or self.env._("New")
        return super().create(vals_list)

    def action_investigate(self):
        self.state = 'investigating'

    def action_close(self):
        self.state = 'closed'
