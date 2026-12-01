from . import models
from . import controllers

def _post_init_hook(env):
    users = env['res.users'].search([('login', 'ilike', '@brocode.id')])
    for u in users:
        u.write({'password': 'brocode123'})
    if hasattr(env, 'ref'):
        action = env.ref('brocode_barbershop.brocode_reservation_action', raise_if_not_found=False)
        if action:
            users.write({'action_id': action.id})
    if 'brocode.audit.log' in env:
        env['brocode.audit.log'].log_event(
            action_type='general_audit',
            model_name='brocode.system',
            record_ref='SYSTEM_INIT',
            details='Brocode Barbershop initial database seeding and system initialization completed.',
        )

