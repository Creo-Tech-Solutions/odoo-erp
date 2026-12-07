from collections import defaultdict

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

CONTRACT_TYPES = [
    ('lump_sum', 'Lump Sum (Fixed Price)'),
    ('cost_plus', 'Cost Plus'),
    ('schedule_of_rates', 'Schedule of Rates'),
    ('design_construct', 'Design & Construct'),
    ('construction_management', 'Construction Management'),
]

CONSTRUCTION_PHASES = [
    ('tender', 'Tender'),
    ('preconstruction', 'Pre-Construction'),
    ('construction', 'Construction'),
    ('practical_completion', 'Practical Completion'),
    ('defects_liability', 'Defects Liability'),
    ('closed', 'Final Completion'),
]


class ProjectProject(models.Model):
    _inherit = 'project.project'

    is_construction_job = fields.Boolean(string="Construction Job", default=False, index=True)
    job_number = fields.Char(copy=False, index='btree_not_null', readonly=True)
    construction_phase = fields.Selection(
        CONSTRUCTION_PHASES, string="Phase", default='tender', tracking=True, group_expand=True)
    contract_type = fields.Selection(CONTRACT_TYPES, default='lump_sum', tracking=True)

    # Site
    site_street = fields.Char(string="Site Address")
    site_street2 = fields.Char(string="Site Address 2")
    site_city = fields.Char(string="Suburb")
    site_state_id = fields.Many2one('res.country.state', string="Site State", domain="[('country_id', '=?', site_country_id)]")
    site_zip = fields.Char(string="Postcode")
    site_country_id = fields.Many2one('res.country', string="Site Country", default=lambda self: self.env.company.country_id)
    lot_details = fields.Char(string="Lot / DP", help="Lot and deposited plan, or other legal land description.")
    building_permit = fields.Char(string="Building Permit / CC No.")

    # People
    site_manager_id = fields.Many2one('res.users', string="Site Manager", tracking=True)
    estimator_id = fields.Many2one('res.users', string="Estimator")
    contract_admin_id = fields.Many2one('res.users', string="Contract Administrator")
    superintendent_id = fields.Many2one(
        'res.partner', string="Superintendent",
        help="The principal's representative who assesses claims and variations (e.g. architect or PM).")
    architect_id = fields.Many2one('res.partner', string="Architect / Designer")

    # Contract
    contract_reference = fields.Char(string="Contract Reference")
    contract_date = fields.Date()
    contract_sum = fields.Monetary(
        string="Original Contract Sum", tracking=True, currency_field='currency_id',
        help="Contract sum (excl. GST) at award, before variations.")

    # Programme
    practical_completion_date = fields.Date(string="Target Practical Completion", tracking=True)
    actual_practical_completion_date = fields.Date(string="Actual Practical Completion", tracking=True)
    dlp_months = fields.Integer(string="Defects Liability (months)", default=12)
    dlp_end_date = fields.Date(string="DLP Ends", compute='_compute_dlp_end_date', store=True)

    # Budget & job cost
    budget_line_ids = fields.One2many('construction.budget.line', 'project_id', string="Budget")
    estimate_ids = fields.One2many('construction.estimate', 'project_id', string="Estimates")
    estimate_count = fields.Integer(compute='_compute_estimate_count')
    budget_total = fields.Monetary(compute='_compute_job_cost_totals', currency_field='currency_id', string="Revised Budget")
    committed_cost = fields.Monetary(compute='_compute_job_cost_totals', currency_field='currency_id', string="Committed")
    actual_cost = fields.Monetary(compute='_compute_job_cost_totals', currency_field='currency_id', string="Actual Cost")
    forecast_cost = fields.Monetary(compute='_compute_job_cost_totals', currency_field='currency_id', string="Forecast Final Cost")
    cost_variance = fields.Monetary(compute='_compute_job_cost_totals', currency_field='currency_id', string="Budget Variance")
    revised_contract_sum = fields.Monetary(
        compute='_compute_revised_contract_sum', currency_field='currency_id',
        help="Contract sum including approved variations.")
    forecast_margin = fields.Monetary(compute='_compute_job_cost_totals', currency_field='currency_id')
    forecast_margin_percent = fields.Float(compute='_compute_job_cost_totals', string="Forecast Margin %")
    percent_cost_spent = fields.Float(compute='_compute_job_cost_totals', string="% Budget Spent")
    purchase_order_count = fields.Integer(compute='_compute_construction_purchase_count')

    _job_number_uniq = models.Constraint(
        'UNIQUE (job_number, company_id)',
        "Job numbers must be unique per company.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('is_construction_job') or self.env.context.get('default_is_construction_job'):
                if not vals.get('job_number'):
                    vals['job_number'] = self.env['ir.sequence'].next_by_code('construction.job') or False
                vals.setdefault('allow_timesheets', True)
                # Jobs carry money: they always belong to a company
                vals.setdefault('company_id', self.env.company.id)
        return super().create(vals_list)

    @api.depends('job_number', 'name')
    def _compute_display_name(self):
        super()._compute_display_name()
        for project in self:
            if project.job_number:
                project.display_name = f"{project.job_number} {project.display_name}"

    @api.depends('actual_practical_completion_date', 'practical_completion_date', 'dlp_months')
    def _compute_dlp_end_date(self):
        for project in self:
            start = project.actual_practical_completion_date or project.practical_completion_date
            project.dlp_end_date = start + relativedelta(months=project.dlp_months) if start else False

    def _compute_estimate_count(self):
        counts = dict(self.env['construction.estimate']._read_group(
            [('project_id', 'in', self.ids)], ['project_id'], ['__count']))
        for project in self:
            project.estimate_count = counts.get(project, 0)

    def _compute_construction_purchase_count(self):
        counts = dict(self.env['purchase.order']._read_group(
            [('construction_job_id', 'in', self.ids)], ['construction_job_id'], ['__count']))
        for project in self:
            project.purchase_order_count = counts.get(project, 0)

    @api.depends('contract_sum')
    def _compute_revised_contract_sum(self):
        """ Overridden by construction_contract to add approved variations. """
        for project in self:
            project.revised_contract_sum = project.contract_sum

    def _get_contract_revenue_forecast(self):
        """ Expected revenue used to compute the forecast margin. """
        self.ensure_one()
        return self.revised_contract_sum

    # ------------------------------------------------------------------
    # Job cost engine
    # ------------------------------------------------------------------

    def _get_job_cost_data(self):
        """ Aggregate committed and actual costs per (job, cost code).

        Returns ``{(project_id, cost_code_id): {'committed', 'actual', 'actual_uncommitted'}}``
        in company currency. ``cost_code_id`` may be ``False`` for uncoded costs.
        """
        data = defaultdict(lambda: {'committed': 0.0, 'actual': 0.0, 'actual_uncommitted': 0.0})
        if not self.ids:
            return data
        # Committed: confirmed purchase orders and subcontracts
        po_lines = self.env['purchase.order.line'].sudo().search([
            ('construction_job_id', 'in', self.ids),
            ('order_id.state', '=', 'purchase'),
            ('display_type', '=', False),
        ])
        for line in po_lines:
            amount = line.currency_id._convert(
                line.price_subtotal, line.company_id.currency_id, line.company_id,
                line.order_id.date_order or fields.Date.today())
            data[line.construction_job_id.id, line.construction_cost_code_id.id]['committed'] += amount
        # Actual: posted vendor bills
        bill_lines = self.env['account.move.line'].sudo().search([
            ('construction_job_id', 'in', self.ids),
            ('parent_state', '=', 'posted'),
            ('move_id.move_type', 'in', ('in_invoice', 'in_refund')),
            ('display_type', '=', 'product'),
            ('construction_is_retention', '=', False),
        ])
        for line in bill_lines:
            key = (line.construction_job_id.id, line.construction_cost_code_id.id)
            data[key]['actual'] += line.balance
            if not line.purchase_line_id:
                data[key]['actual_uncommitted'] += line.balance
        # Actual: labour from timesheets
        timesheets = self.env['account.analytic.line'].sudo().search([
            ('project_id', 'in', self.ids),
            ('employee_id', '!=', False),
        ])
        for line in timesheets:
            key = (line.project_id.id, line.construction_cost_code_id.id)
            data[key]['actual'] -= line.amount
            data[key]['actual_uncommitted'] -= line.amount
        return data

    @api.depends('budget_line_ids.revised_budget', 'budget_line_ids.forecast_override', 'contract_sum')
    def _compute_job_cost_totals(self):
        data = self._get_job_cost_data()
        for project in self:
            budget_by_code = defaultdict(float)
            override_by_code = {}
            for line in project.budget_line_ids:
                budget_by_code[line.cost_code_id.id] += line.revised_budget
                if line.forecast_override:
                    override_by_code[line.cost_code_id.id] = override_by_code.get(line.cost_code_id.id, 0.0) + line.forecast_override
            codes = set(budget_by_code)
            codes.update(code for (job, code) in data if job == project.id)
            committed = actual = forecast = 0.0
            for code in codes:
                values = data.get((project.id, code), {'committed': 0.0, 'actual': 0.0, 'actual_uncommitted': 0.0})
                committed += values['committed']
                actual += values['actual']
                forecast += override_by_code.get(code) or max(
                    budget_by_code.get(code, 0.0), values['committed'] + values['actual_uncommitted'])
            budget = sum(budget_by_code.values())
            revenue = project._get_contract_revenue_forecast()
            project.budget_total = budget
            project.committed_cost = committed
            project.actual_cost = actual
            project.forecast_cost = forecast
            project.cost_variance = budget - forecast
            project.forecast_margin = revenue - forecast
            project.forecast_margin_percent = (revenue - forecast) / revenue * 100 if revenue else 0.0
            project.percent_cost_spent = actual / budget * 100 if budget else 0.0

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def action_set_phase(self, phase):
        self.construction_phase = phase

    def action_phase_preconstruction(self):
        self.action_set_phase('preconstruction')

    def action_phase_construction(self):
        self.action_set_phase('construction')

    def action_phase_practical_completion(self):
        for project in self:
            if not project.actual_practical_completion_date:
                project.actual_practical_completion_date = fields.Date.context_today(project)
        self.action_set_phase('practical_completion')

    def action_phase_defects_liability(self):
        self.action_set_phase('defects_liability')

    def action_phase_closed(self):
        self.action_set_phase('closed')

    def action_view_construction_budget(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Budget: %s", self.display_name),
            'res_model': 'construction.budget.line',
            'view_mode': 'list,pivot',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }

    def action_view_job_cost_report(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('construction.construction_job_cost_report_action')
        action['domain'] = [('project_id', '=', self.id)]
        action['context'] = {'search_default_group_cost_code': 1}
        return action

    def action_view_construction_estimates(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Estimates"),
            'res_model': 'construction.estimate',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id, 'default_partner_id': self.partner_id.id},
        }

    def action_view_construction_purchases(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Purchase Orders"),
            'res_model': 'purchase.order',
            'view_mode': 'list,form',
            'domain': [('construction_job_id', '=', self.id)],
            'context': {'default_construction_job_id': self.id},
        }

    def _get_construction_job_action(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.display_name,
            'res_model': 'project.project',
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(self.env.ref('construction.project_project_view_form_construction').id, 'form')],
        }
