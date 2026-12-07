from odoo import fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    site_diary_count = fields.Integer(compute='_compute_site_counts')
    open_rfi_count = fields.Integer(compute='_compute_site_counts')
    open_defect_count = fields.Integer(compute='_compute_site_counts')
    incident_count = fields.Integer(compute='_compute_site_counts')

    def _compute_site_counts(self):
        def count(model, domain):
            return dict(self.env[model]._read_group(domain + [('project_id', 'in', self.ids)], ['project_id'], ['__count']))
        diaries = count('construction.site.diary', [])
        rfis = count('construction.rfi', [('state', 'in', ('draft', 'open'))])
        defects = count('construction.defect', [('stage', '!=', 'closed')])
        incidents = count('construction.safety.incident', [])
        for project in self:
            project.site_diary_count = diaries.get(project, 0)
            project.open_rfi_count = rfis.get(project, 0)
            project.open_defect_count = defects.get(project, 0)
            project.incident_count = incidents.get(project, 0)

    def _action_site_records(self, xmlid):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(xmlid)
        action['domain'] = [('project_id', '=', self.id)]
        action['context'] = {'default_project_id': self.id}
        return action

    def action_view_site_diaries(self):
        return self._action_site_records('construction_site.construction_site_diary_action')

    def action_view_rfis(self):
        return self._action_site_records('construction_site.construction_rfi_action')

    def action_view_defects(self):
        return self._action_site_records('construction_site.construction_defect_action')

    def action_view_incidents(self):
        return self._action_site_records('construction_site.construction_safety_incident_action')
