from datetime import timedelta

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_subcontractor = fields.Boolean(string="Subcontractor")
    trade_cost_code_ids = fields.Many2many('construction.cost.code', string="Trades")
    contractor_licence_number = fields.Char(string="Contractor Licence No.")
    contractor_licence_expiry = fields.Date(string="Licence Expiry")
    public_liability_expiry = fields.Date(string="Public Liability Expiry")
    workers_comp_expiry = fields.Date(string="Workers' Comp Expiry")
    subcontractor_compliance = fields.Selection([
        ('compliant', 'Compliant'),
        ('expiring', 'Expiring Soon'),
        ('expired', 'Expired / Missing'),
    ], compute='_compute_subcontractor_compliance', string="Compliance")

    @api.depends('is_subcontractor', 'contractor_licence_expiry', 'public_liability_expiry', 'workers_comp_expiry')
    def _compute_subcontractor_compliance(self):
        today = fields.Date.context_today(self)
        soon = today + timedelta(days=30)
        for partner in self:
            if not partner.is_subcontractor:
                partner.subcontractor_compliance = False
                continue
            dates = [partner.public_liability_expiry, partner.workers_comp_expiry]
            if partner.contractor_licence_number:
                dates.append(partner.contractor_licence_expiry)
            if any(not d or d < today for d in dates):
                partner.subcontractor_compliance = 'expired'
            elif any(d < soon for d in dates):
                partner.subcontractor_compliance = 'expiring'
            else:
                partner.subcontractor_compliance = 'compliant'
