from odoo import Command
from odoo.tests import tagged

from .common import ConstructionTestCommon


@tagged('post_install', '-at_install')
class TestJobCosting(ConstructionTestCommon):

    def test_estimate_totals(self):
        self.assertEqual(self.estimate.cost_total, 150000)
        self.assertEqual(self.estimate.sell_total, 180000)
        self.assertAlmostEqual(self.estimate.margin_percent, 30000 / 180000 * 100)

    def test_won_estimate_creates_job_and_budget(self):
        job = self._win_estimate()
        self.assertTrue(job.is_construction_job)
        self.assertTrue(job.job_number.startswith('JOB-'))
        self.assertEqual(job.partner_id, self.client)
        self.assertEqual(job.contract_sum, 180000)
        self.assertEqual(job.construction_phase, 'preconstruction')
        budget = {line.cost_code_id: line.original_budget for line in job.budget_line_ids}
        self.assertEqual(budget, {self.code_concrete: 40000, self.code_framing: 60000, self.code_electrical: 50000})
        self.assertEqual(job.budget_total, 150000)

    def test_committed_actual_and_forecast(self):
        job = self._win_estimate()
        order = self._create_confirmed_po(job, self.code_electrical, 52000)
        self.assertEqual(order.order_line.construction_job_id, job)
        job.invalidate_recordset()
        self.assertEqual(job.committed_cost, 52000)
        electrical = job.budget_line_ids.filtered(lambda l: l.cost_code_id == self.code_electrical)
        # Commitment exceeds the budget: forecast follows the commitment
        self.assertEqual(electrical.forecast_cost, 52000)
        self.assertEqual(electrical.variance, -2000)

        # Bill the PO: actual cost recorded against the job and cost code
        order.action_create_invoice()
        bill = order.invoice_ids
        bill.invoice_date = '2026-01-31'
        self.assertEqual(bill.invoice_line_ids.construction_job_id, job)
        self.assertEqual(bill.invoice_line_ids.construction_cost_code_id, self.code_electrical)
        bill.action_post()
        job.invalidate_recordset()
        electrical.invalidate_recordset()
        self.assertEqual(electrical.actual_cost, 52000)
        # Billing a commitment does not double count the forecast
        self.assertEqual(electrical.forecast_cost, 52000)

        # A direct bill without PO is uncommitted actual cost
        direct = self.env['account.move'].create({
            'move_type': 'in_invoice',
            'partner_id': self.partner_b.id,
            'invoice_date': '2026-01-31',
            'invoice_line_ids': [Command.create({
                'name': 'Concrete pump hire', 'quantity': 1, 'price_unit': 45000,
                'construction_job_id': job.id, 'construction_cost_code_id': self.code_concrete.id,
            })],
        })
        direct.action_post()
        concrete = job.budget_line_ids.filtered(lambda l: l.cost_code_id == self.code_concrete)
        concrete.invalidate_recordset()
        self.assertEqual(concrete.actual_cost, 45000)
        self.assertEqual(concrete.forecast_cost, 45000)
        self.assertEqual(concrete.variance, -5000)

        job.invalidate_recordset()
        self.assertEqual(job.actual_cost, 97000)
        # 40k->45k concrete, 60k framing, 50k->52k electrical
        self.assertEqual(job.forecast_cost, 157000)
        self.assertEqual(job.forecast_margin, 180000 - 157000)

        report = self.env['construction.job.cost.report'].search([('project_id', '=', job.id)])
        self.assertEqual(sum(report.mapped('budget')), 150000)
        self.assertEqual(sum(report.mapped('committed')), 52000)
        self.assertEqual(sum(report.mapped('actual')), 97000)

    def test_timesheet_labour_cost(self):
        job = self._win_estimate()
        employee = self.env['hr.employee'].sudo().create({'name': 'Site Carpenter', 'hourly_cost': 80})
        task = self.env['project.task'].create({
            'name': 'Frame level 1', 'project_id': job.id, 'construction_cost_code_id': self.code_framing.id,
        })
        line = self.env['account.analytic.line'].create({
            'name': 'Framing', 'project_id': job.id, 'task_id': task.id, 'employee_id': employee.id, 'unit_amount': 10,
        })
        self.assertEqual(line.construction_cost_code_id, self.code_framing)
        framing = job.budget_line_ids.filtered(lambda l: l.cost_code_id == self.code_framing)
        self.assertEqual(framing.actual_cost, 800)
