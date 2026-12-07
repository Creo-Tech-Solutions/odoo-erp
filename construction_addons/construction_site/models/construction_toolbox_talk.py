from odoo import api, fields, models


class ConstructionToolboxTalk(models.Model):
    _name = 'construction.toolbox.talk'
    _description = 'Toolbox Talk'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char(string="Topic", required=True)
    project_id = fields.Many2one(
        'project.project', string="Job", required=True, index=True,
        domain="[('is_construction_job', '=', True)]")
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    date = fields.Date(default=fields.Date.context_today, required=True)
    presenter_id = fields.Many2one('res.users', default=lambda self: self.env.user)
    content = fields.Html(string="Discussion Points")
    attendee_ids = fields.One2many('construction.toolbox.talk.attendee', 'talk_id', string="Attendance")
    attendee_count = fields.Integer(compute='_compute_attendee_count', store=True)

    @api.depends('attendee_ids')
    def _compute_attendee_count(self):
        for talk in self:
            talk.attendee_count = len(talk.attendee_ids)


class ConstructionToolboxTalkAttendee(models.Model):
    _name = 'construction.toolbox.talk.attendee'
    _description = 'Toolbox Talk Attendee'
    _order = 'talk_id, id'

    talk_id = fields.Many2one('construction.toolbox.talk', required=True, index=True, ondelete='cascade')
    name = fields.Char(string="Worker", required=True)
    partner_id = fields.Many2one('res.partner', string="Company")
    signed = fields.Boolean(string="Signed On")
