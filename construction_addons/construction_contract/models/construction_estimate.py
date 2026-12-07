from collections import defaultdict

from odoo import models


class ConstructionEstimate(models.Model):
    _inherit = 'construction.estimate'

    def _apply_won_estimate_to_contract(self):
        """ Build the schedule of values (claimable breakdown) from the estimate sell price per cost code. """
        super()._apply_won_estimate_to_contract()
        sell_by_code = defaultdict(float)
        for line in self.line_ids.filtered(lambda l: not l.display_type):
            sell_by_code[line.cost_code_id] += line.sell_total
        Item = self.env['construction.contract.item']
        Item.search([('project_id', '=', self.project_id.id), ('variation_id', '=', False)]).unlink()
        Item.create([{
            'project_id': self.project_id.id,
            'cost_code_id': cost_code.id,
            'sequence': int(''.join(filter(str.isdigit, cost_code.code or '')) or 10),
            'name': cost_code.name if cost_code else self.title,
            'amount': amount,
        } for cost_code, amount in sorted(sell_by_code.items(), key=lambda kv: kv[0].code or '')])
