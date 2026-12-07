from odoo import api, fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    subcontract_count = fields.Integer(compute='_compute_subcontract_count')

    def _compute_subcontract_count(self):
        counts = dict(self.env['purchase.order']._read_group(
            [('construction_job_id', 'in', self.ids), ('is_subcontract', '=', True)],
            ['construction_job_id'], ['__count']))
        for project in self:
            project.subcontract_count = counts.get(project, 0)

    def action_view_subcontracts(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('construction_subcontract.construction_subcontract_action')
        action['domain'] = [('is_subcontract', '=', True), ('construction_job_id', '=', self.id)]
        action['context'] = {'default_is_subcontract': True, 'default_construction_job_id': self.id}
        return action
