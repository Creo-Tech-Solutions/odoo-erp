from odoo import api, fields, models


class ConstructionSiteDiary(models.Model):
    _name = 'construction.site.diary'
    _description = 'Daily Site Diary'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    project_id = fields.Many2one(
        'project.project', string="Job", required=True, index=True,
        domain="[('is_construction_job', '=', True)]")
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    author_id = fields.Many2one('res.users', string="Completed By", default=lambda self: self.env.user, required=True)
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted')], default='draft', required=True, tracking=True)
    weather = fields.Selection([
        ('fine', 'Fine'),
        ('overcast', 'Overcast'),
        ('rain', 'Rain'),
        ('heavy_rain', 'Heavy Rain'),
        ('wind', 'High Wind'),
        ('heat', 'Extreme Heat'),
        ('storm', 'Storm'),
    ], default='fine')
    temperature_max = fields.Float(string="Max Temp (°C)")
    site_closed = fields.Boolean(string="Site Closed", help="No work possible today (wet weather, industrial action, etc.).")
    labour_line_ids = fields.One2many('construction.site.diary.labour', 'diary_id', string="Labour on Site")
    total_workers = fields.Integer(compute='_compute_totals', store=True, string="Workers on Site")
    total_hours = fields.Float(compute='_compute_totals', store=True, string="Labour Hours")
    work_performed = fields.Html()
    plant_on_site = fields.Text(string="Plant & Equipment")
    deliveries = fields.Text()
    visitors = fields.Text(string="Visitors & Inspections")
    delay_hours = fields.Float(string="Hours Lost")
    delay_cause = fields.Selection([
        ('weather', 'Weather'),
        ('client', 'Client / Principal'),
        ('design', 'Design / Information'),
        ('subcontractor', 'Subcontractor'),
        ('supply', 'Material Supply'),
        ('authority', 'Authority / Inspection'),
        ('industrial', 'Industrial Action'),
        ('other', 'Other'),
    ])
    delay_notes = fields.Text(string="Delay Details",
                              help="Record the facts: these entries support extension of time claims.")
    safety_notes = fields.Text(string="Safety Observations")
    photo_ids = fields.Many2many('ir.attachment', string="Photos")

    _project_date_uniq = models.Constraint(
        'UNIQUE (project_id, date)',
        "There is already a diary for this job on this date.",
    )

    @api.depends('labour_line_ids.headcount', 'labour_line_ids.hours')
    def _compute_totals(self):
        for diary in self:
            diary.total_workers = sum(diary.labour_line_ids.mapped('headcount'))
            diary.total_hours = sum(line.headcount * line.hours for line in diary.labour_line_ids)

    @api.depends('project_id', 'date')
    def _compute_display_name(self):
        for diary in self:
            diary.display_name = f"{diary.project_id.job_number or diary.project_id.name or ''} – {diary.date or ''}"

    def action_submit(self):
        self.state = 'submitted'

    def action_reset_draft(self):
        self.state = 'draft'


class ConstructionSiteDiaryLabour(models.Model):
    _name = 'construction.site.diary.labour'
    _description = 'Site Diary Labour'
    _order = 'diary_id, id'

    diary_id = fields.Many2one('construction.site.diary', required=True, index=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', string="Company", help="Leave empty for own workforce.")
    cost_code_id = fields.Many2one('construction.cost.code', string="Trade")
    headcount = fields.Integer(default=1)
    hours = fields.Float(string="Hours Each", default=8.0)
    activity = fields.Char()
