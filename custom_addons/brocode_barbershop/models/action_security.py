from odoo import _, models
from odoo.exceptions import AccessError


def _check_action_groups(env, groups):
    if not groups:
        return
    if env.uid == 1:
        return
    user = env.user
    if getattr(user, '_is_superuser', lambda: False)():
        return
    if user.has_group('base.group_system'):
        return
    if not (groups & user.groups_id):
        raise AccessError(_("Access denied."))


class IrActionsActWindow(models.Model):
    _inherit = 'ir.actions.act_window'

    def _get_action_dict(self):
        self.ensure_one()
        _check_action_groups(self.env, self.groups_id)
        return super()._get_action_dict()


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    def _pre_render_qweb_pdf(self, report_ref, res_ids=None, data=None):
        report_sudo = self._get_report(report_ref)
        if report_sudo:
            _check_action_groups(self.env, report_sudo.groups_id)
        return super()._pre_render_qweb_pdf(report_ref, res_ids=res_ids, data=data)
