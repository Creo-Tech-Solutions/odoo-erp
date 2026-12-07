from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.construction.tests.common import ConstructionTestCommon


@tagged('post_install', '-at_install')
class TestProgressClaim(ConstructionTestCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.job = cls._win_estimate()
        cls.job.write({'retention_percent': 10.0, 'retention_cap_percent': 5.0, 'claim_payment_days': 15})

    def _claim(self, percents):
        claim = self.env['construction.progress.claim'].create({'project_id': self.job.id, 'claim_date': '2026-03-25'})
        for line in claim.line_ids:
            if line.contract_item_id.cost_code_id in percents:
                line.percent_complete = percents[line.contract_item_id.cost_code_id]
        return claim

    def test_schedule_of_values_from_estimate(self):
        items = self.job.contract_item_ids
        self.assertEqual(len(items), 3)
        self.assertEqual(sum(items.mapped('amount')), 180000)
        self.assertEqual(items.filtered(lambda i: i.cost_code_id == self.code_concrete).amount, 48000)

    def test_variation_approval(self):
        variation = self.env['construction.variation'].create({
            'project_id': self.job.id, 'title': 'Upgrade switchboard', 'amount': 12000,
            'cost_estimate': 9000, 'cost_code_id': self.code_electrical.id, 'time_extension_days': 5,
        })
        self.job.practical_completion_date = '2026-09-30'
        variation.action_submit()
        variation.action_approve()
        self.assertEqual(self.job.revised_contract_sum, 192000)
        self.assertEqual(self.job.approved_variation_amount, 12000)
        self.assertEqual(self.job.extension_of_time_days, 5)
        self.assertEqual(str(self.job.adjusted_completion_date), '2026-10-05')
        self.assertEqual(variation.contract_item_id.amount, 12000)
        electrical = self.job.budget_line_ids.filtered(lambda l: l.cost_code_id == self.code_electrical)
        self.assertEqual(electrical.revised_budget, 59000)
        with self.assertRaises(UserError):
            variation.action_cancel()

    def test_claims_retention_and_invoice(self):
        # Claim 1: concrete 100% (48k) + framing 25% (18k) = 66k gross, retention 10% = 6.6k
        claim1 = self._claim({self.code_concrete: 100, self.code_framing: 25})
        self.assertEqual(claim1.name, f"{self.job.job_number} / PC01")
        self.assertEqual(claim1.this_period_gross, 66000)
        self.assertEqual(claim1.retention_this_claim, 6600)
        self.assertEqual(claim1.net_claim, 59400)
        self.assertEqual(str(claim1.due_date), '2026-04-09')
        claim1.action_submit()
        claim1.action_certify()
        self.assertEqual(claim1.certified_amount, 59400)
        claim1.action_create_invoice()
        invoice = claim1.invoice_id
        self.assertEqual(invoice.move_type, 'out_invoice')
        self.assertEqual(invoice.amount_untaxed, 59400)
        retention_line = invoice.invoice_line_ids.filtered('construction_is_retention')
        self.assertEqual(retention_line.price_subtotal, -6600)
        self.assertFalse(retention_line.tax_ids)
        self.assertEqual(retention_line.account_id, self.env.company.construction_retention_receivable_account_id)
        invoice.action_post()

        # Only one draft claim at a time
        claim2 = self._claim({self.code_concrete: 100, self.code_framing: 100, self.code_electrical: 50})
        with self.assertRaises(UserError):
            self.env['construction.progress.claim'].create({'project_id': self.job.id})

        # Claim 2: to date 48k + 72k + 30k = 150k; retention capped at 5% of 180k = 9k
        self.assertEqual(claim2.previous_gross, 66000)
        self.assertEqual(claim2.this_period_gross, 84000)
        self.assertEqual(claim2.retention_to_date, 9000)
        self.assertEqual(claim2.retention_this_claim, 2400)
        self.assertEqual(claim2.net_claim, 81600)

        # Superintendent schedules less than claimed: adjustment line on the invoice
        claim2.action_submit()
        claim2.certified_amount = 80000
        claim2.action_certify()
        claim2.action_create_invoice()
        self.assertEqual(claim2.invoice_id.amount_untaxed, 80000)
        claim2.invoice_id.action_post()

        self.job.invalidate_recordset()
        self.assertEqual(self.job.claimed_to_date, 150000)
        self.assertEqual(self.job.retention_held, 9000)
        self.assertEqual(self.job.certified_to_date, 139400)

        # Retention release at practical completion: half of 9k
        wizard = self.env['construction.retention.release'].with_context(default_project_id=self.job.id).create({})
        self.assertEqual(wizard.amount, 4500)
        action = wizard.action_release()
        release = self.env['account.move'].browse(action['res_id'])
        release.action_post()
        self.job.invalidate_recordset()
        self.assertEqual(self.job.retention_released, 4500)
        self.assertEqual(self.job.retention_held, 4500)

    def test_claim_cannot_exceed_100(self):
        claim = self._claim({self.code_concrete: 50})
        with self.assertRaises(ValidationError):
            claim.line_ids[0].percent_complete = 120
