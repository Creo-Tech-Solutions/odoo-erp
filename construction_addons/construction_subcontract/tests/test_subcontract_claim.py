from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.construction.tests.common import ConstructionTestCommon


@tagged('post_install', '-at_install')
class TestSubcontractClaim(ConstructionTestCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.job = cls._win_estimate()
        cls.sparky = cls.env['res.partner'].create({
            'name': 'Sparky Electrical Pty Ltd',
            'is_subcontractor': True,
            'public_liability_expiry': '2099-12-31',
            'workers_comp_expiry': '2099-12-31',
        })
        cls.subcontract = cls._create_confirmed_po(
            cls.job, cls.code_electrical, 50000, partner=cls.sparky,
            is_subcontract=True, subcontract_retention_percent=10.0, subcontract_retention_cap_percent=5.0)

    def test_subcontract_claim_to_bill(self):
        self.job.invalidate_recordset()
        self.assertEqual(self.job.committed_cost, 50000)
        self.assertEqual(self.job.subcontract_count, 1)
        self.assertEqual(self.sparky.subcontractor_compliance, 'compliant')

        claim = self.env['construction.subcontract.claim'].create({'order_id': self.subcontract.id})
        claim.line_ids.percent_complete = 40
        self.assertEqual(claim.this_period_gross, 20000)
        self.assertEqual(claim.retention_this_claim, 2000)
        self.assertEqual(claim.net_payable, 18000)
        claim.action_approve()
        claim.action_create_bill()
        bill = claim.bill_id
        self.assertEqual(bill.move_type, 'in_invoice')
        self.assertEqual(bill.amount_untaxed, 18000)
        bill.invoice_date = '2026-03-31'
        bill.action_post()
        self.assertAlmostEqual(self.subcontract.order_line.qty_invoiced, 0.4)

        # Actual cost is gross (retention is still owed to the subcontractor)
        electrical = self.job.budget_line_ids.filtered(lambda l: l.cost_code_id == self.code_electrical)
        self.assertEqual(electrical.actual_cost, 20000)
        self.assertEqual(electrical.committed_cost, 50000)

        # Second claim: retention capped at 5% of 50k = 2.5k
        claim2 = self.env['construction.subcontract.claim'].create({'order_id': self.subcontract.id})
        self.assertEqual(claim2.previous_gross, 20000)
        claim2.line_ids.percent_complete = 80
        self.assertEqual(claim2.retention_to_date, 2500)
        self.assertEqual(claim2.retention_this_claim, 500)
        self.assertEqual(claim2.net_payable, 19500)

    def test_expired_insurance_blocks_payment(self):
        self.sparky.public_liability_expiry = '2020-01-01'
        claim = self.env['construction.subcontract.claim'].create({'order_id': self.subcontract.id})
        claim.line_ids.percent_complete = 10
        with self.assertRaises(UserError):
            claim.action_approve()
