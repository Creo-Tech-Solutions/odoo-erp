from odoo import fields, models

RETENTION_ACCOUNTS = {
    'receivable': ('CX1250', "Retentions Receivable (Construction)", 'asset_current'),
    'payable': ('CX2250', "Retentions Held - Subcontractors", 'liability_current'),
}


class ResCompany(models.Model):
    _inherit = 'res.company'

    construction_retention_receivable_account_id = fields.Many2one(
        'account.account', string="Retention Receivable Account", check_company=True,
        help="Retention withheld by clients on progress claims.")
    construction_retention_payable_account_id = fields.Many2one(
        'account.account', string="Retention Payable Account", check_company=True,
        help="Retention withheld from subcontractor claims.")

    def _construction_get_retention_account(self, kind):
        """ Return the retention account of ``kind`` ('receivable' or 'payable'), creating it on first use. """
        self.ensure_one()
        field_name = f'construction_retention_{kind}_account_id'
        account = self[field_name]
        if account:
            return account
        code, name, account_type = RETENTION_ACCOUNTS[kind]
        Account = self.env['account.account'].sudo().with_company(self)
        account = Account.search([('code', '=', code), ('company_ids', 'in', self.root_id.id)], limit=1)
        if not account:
            account = Account.create({
                'code': code,
                'name': name,
                'account_type': account_type,
                'reconcile': True,
                'company_ids': [fields.Command.link(self.root_id.id)],
            })
        self.sudo()[field_name] = account
        return account
