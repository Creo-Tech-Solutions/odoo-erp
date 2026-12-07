from odoo import Command

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class ConstructionTestCommon(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.group_ids |= cls.env.ref('construction.group_construction_manager') \
            | cls.env.ref('purchase.group_purchase_manager')
        cls.code_concrete = cls.env.ref('construction.cost_code_05')
        cls.code_framing = cls.env.ref('construction.cost_code_09')
        cls.code_electrical = cls.env.ref('construction.cost_code_14')
        cls.client = cls.env['res.partner'].create({'name': 'Harbour Developments Pty Ltd'})
        cls.estimate = cls.env['construction.estimate'].create({
            'title': 'Townhouse Block A',
            'partner_id': cls.client.id,
            'default_markup': 20.0,
            'line_ids': [
                Command.create({'cost_code_id': cls.code_concrete.id, 'name': 'Slab', 'quantity': 100, 'unit_cost': 400, 'markup_percent': 20}),
                Command.create({'cost_code_id': cls.code_framing.id, 'name': 'Frame', 'quantity': 1, 'unit_cost': 60000, 'markup_percent': 20}),
                Command.create({'cost_code_id': cls.code_electrical.id, 'name': 'Electrical', 'quantity': 1, 'unit_cost': 50000, 'markup_percent': 20}),
            ],
        })
        cls.service_product = cls.env['product.product'].create({
            'name': 'Construction Services',
            'type': 'service',
            'purchase_method': 'purchase',
            'supplier_taxes_id': [Command.set(cls.company_data['default_tax_purchase'].ids)],
        })

    @classmethod
    def _win_estimate(cls):
        cls.estimate.action_mark_won()
        return cls.estimate.project_id

    @classmethod
    def _create_confirmed_po(cls, job, cost_code, amount, partner=None, **order_vals):
        order = cls.env['purchase.order'].create({
            'partner_id': (partner or cls.partner_b).id,
            'construction_job_id': job.id,
            'order_line': [Command.create({
                'product_id': cls.service_product.id,
                'name': cost_code.name,
                'product_qty': 1,
                'price_unit': amount,
                'construction_cost_code_id': cost_code.id,
            })],
            **order_vals,
        })
        order.button_confirm()
        return order
