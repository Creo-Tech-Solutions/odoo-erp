from odoo import api, fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    action_id = fields.Many2one(default=lambda self: self._default_construction_home_action())

    @api.model
    def _default_construction_home_action(self):
        action = self.env.ref('construction.construction_job_action', raise_if_not_found=False)
        return action.id if action else False

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        if 'odoobot_state' in users._fields:
            users.filtered(lambda u: not u.share).odoobot_state = 'disabled'
        return users
