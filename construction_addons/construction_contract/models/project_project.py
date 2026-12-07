from datetime import timedelta

from odoo import api, fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    contract_item_ids = fields.One2many('construction.contract.item', 'project_id', string="Schedule of Values")
    variation_ids = fields.One2many('construction.variation', 'project_id', string="Variations")
    progress_claim_ids = fields.One2many('construction.progress.claim', 'project_id', string="Progress Claims")
    variation_count = fields.Integer(compute='_compute_contract_figures')
    progress_claim_count = fields.Integer(compute='_compute_contract_figures')

    retention_percent = fields.Float(
        string="Retention per Claim %", default=10.0,
        help="Percentage of each claim withheld by the client as retention.")
    retention_cap_percent = fields.Float(
        string="Retention Cap %", default=5.0,
        help="Maximum total retention, as a percentage of the revised contract sum.")
    claim_payment_days = fields.Integer(
        string="Payment Terms (days)", default=15,
        help="Days after a payment claim is served until payment is due.")
    claim_day_of_month = fields.Integer(
        string="Claim Day of Month", default=25,
        help="Reference date for monthly progress claims.")

    approved_variation_amount = fields.Monetary(compute='_compute_contract_figures', currency_field='currency_id', string="Approved Variations")
    pending_variation_amount = fields.Monetary(compute='_compute_contract_figures', currency_field='currency_id', string="Pending Variations")
    extension_of_time_days = fields.Integer(compute='_compute_contract_figures', string="Approved EOT (days)")
    adjusted_completion_date = fields.Date(compute='_compute_contract_figures', string="Adjusted Practical Completion")
    claimed_to_date = fields.Monetary(compute='_compute_contract_figures', currency_field='currency_id', string="Claimed to Date (Gross)")
    certified_to_date = fields.Monetary(compute='_compute_contract_figures', currency_field='currency_id', string="Certified to Date")
    retention_held = fields.Monetary(compute='_compute_contract_figures', currency_field='currency_id', string="Retention Held by Client")
    retention_released = fields.Monetary(compute='_compute_contract_figures', currency_field='currency_id')
    percent_claimed = fields.Float(compute='_compute_contract_figures', string="% Claimed")
    remaining_to_claim = fields.Monetary(compute='_compute_contract_figures', currency_field='currency_id')

    @api.depends('contract_sum', 'variation_ids.state', 'variation_ids.amount')
    def _compute_revised_contract_sum(self):
        for project in self:
            approved = project.variation_ids.filtered(lambda v: v.state == 'approved')
            project.revised_contract_sum = project.contract_sum + sum(approved.mapped('amount'))

    @api.depends('variation_ids.state', 'variation_ids.amount', 'variation_ids.time_extension_days',
                 'progress_claim_ids.state', 'progress_claim_ids.gross_to_date', 'progress_claim_ids.retention_to_date',
                 'practical_completion_date', 'revised_contract_sum')
    def _compute_contract_figures(self):
        release_lines = self.env['account.move.line'].sudo()._read_group([
            ('construction_job_id', 'in', self.ids),
            ('construction_is_retention', '=', True),
            ('move_id.move_type', '=', 'out_invoice'),
            ('parent_state', '=', 'posted'),
            ('price_subtotal', '>', 0),
        ], ['construction_job_id'], ['price_subtotal:sum'])
        released_by_job = dict(release_lines)
        for project in self:
            variations = project.variation_ids
            approved = variations.filtered(lambda v: v.state == 'approved')
            pending = variations.filtered(lambda v: v.state in ('draft', 'submitted'))
            claims = project.progress_claim_ids.filtered(lambda c: c.state not in ('draft', 'cancelled'))
            last_claim = claims.sorted('claim_number')[-1:]
            project.variation_count = len(variations)
            project.progress_claim_count = len(project.progress_claim_ids)
            project.approved_variation_amount = sum(approved.mapped('amount'))
            project.pending_variation_amount = sum(pending.mapped('amount'))
            project.extension_of_time_days = sum(approved.mapped('time_extension_days'))
            project.adjusted_completion_date = (
                project.practical_completion_date + timedelta(days=project.extension_of_time_days)
                if project.practical_completion_date else False)
            project.claimed_to_date = last_claim.gross_to_date
            project.certified_to_date = sum(claims.filtered(lambda c: c.state in ('certified', 'invoiced')).mapped('certified_amount'))
            released = released_by_job.get(project, 0.0)
            project.retention_released = released
            last_certified = claims.filtered(lambda c: c.state in ('certified', 'invoiced')).sorted('claim_number')[-1:]
            project.retention_held = last_certified.retention_to_date - released
            project.percent_claimed = (
                project.claimed_to_date / project.revised_contract_sum * 100 if project.revised_contract_sum else 0.0)
            project.remaining_to_claim = project.revised_contract_sum - project.claimed_to_date

    def action_view_variations(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Variations"),
            'res_model': 'construction.variation',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }

    def action_view_progress_claims(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Progress Claims"),
            'res_model': 'construction.progress.claim',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }

    def action_new_progress_claim(self):
        self.ensure_one()
        claim = self.env['construction.progress.claim'].create({'project_id': self.id})
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'construction.progress.claim',
            'res_id': claim.id,
            'view_mode': 'form',
        }

    def action_open_retention_release(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Release Retention"),
            'res_model': 'construction.retention.release',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_project_id': self.id},
        }
