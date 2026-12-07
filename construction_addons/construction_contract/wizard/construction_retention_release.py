from odoo import api, fields, models
from odoo.exceptions import UserError


class ConstructionRetentionRelease(models.TransientModel):
    _name = 'construction.retention.release'
    _description = 'Release Retention'

    project_id = fields.Many2one('project.project', required=True, readonly=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    retention_held = fields.Monetary(related='project_id.retention_held', currency_field='currency_id')
    release_type = fields.Selection([
        ('practical_completion', 'Practical Completion (first moiety)'),
        ('final', 'End of Defects Liability (balance)'),
    ], required=True, default='practical_completion')
    amount = fields.Monetary(currency_field='currency_id', compute='_compute_amount', store=True, readonly=False)
    date = fields.Date(default=fields.Date.context_today, required=True)

    @api.depends('release_type', 'retention_held')
    def _compute_amount(self):
        for wizard in self:
            held = wizard.retention_held
            wizard.amount = held / 2.0 if wizard.release_type == 'practical_completion' else held

    def action_release(self):
        self.ensure_one()
        if self.currency_id.compare_amounts(self.amount, 0.0) <= 0:
            raise UserError(self.env._("There is no retention to release."))
        if self.currency_id.compare_amounts(self.amount, self.retention_held) > 0:
            raise UserError(self.env._("You cannot release more retention than is held."))
        project = self.project_id
        label = dict(self._fields['release_type']._description_selection(self.env))[self.release_type]
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': project.partner_id.id,
            'company_id': (project.company_id or self.env.company).id,
            'invoice_date': self.date,
            'ref': self.env._("%s - Retention release", project.job_number or project.name),
            'invoice_line_ids': [fields.Command.create({
                'name': self.env._("Release of retention: %s", label),
                'quantity': 1.0,
                'price_unit': self.amount,
                'account_id': (project.company_id or self.env.company)._construction_get_retention_account('receivable').id,
                'tax_ids': [fields.Command.clear()],
                'construction_job_id': project.id,
                'construction_is_retention': True,
            })],
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': invoice.id,
            'view_mode': 'form',
        }
