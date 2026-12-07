from . import models


def _construction_erp_post_init(env):
    """ Land every internal user on the Jobs board and switch off the OdooBot onboarding chat. """
    action = env.ref('construction.construction_job_action')
    users = env['res.users'].with_context(active_test=False).search([('share', '=', False)])
    users.write({'action_id': action.id})
    if 'odoobot_state' in users._fields:
        users.write({'odoobot_state': 'disabled'})
