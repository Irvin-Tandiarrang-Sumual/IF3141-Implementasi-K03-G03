import base64
import os

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


DEFAULTS = {
    'company_name': 'BROCODE BARBERSHOP',
    'portal_announcement': '',
    'min_booking_advance_hours': 2,
    'slot_lock_duration_minutes': 5,
    'max_reschedule_allowed': 1,
    'slot_duration_minutes': 45,
    'default_seating_capacity': 4,
    'default_min_barber_quota': 4,
    'default_operating_hours': '10:00 - 21:00 WIB',
    'default_opening_hour': 9.5,
    'default_closing_hour': 21.0,
    'closing_overtime_hour': 21.5,
    'procurement_cutoff_day': 25,
    'default_safety_stock': 5,
    'petty_cash_max_limit': 2000000.0,
    'max_failed_login_attempts': 5,
    'account_lock_duration_minutes': 15,
}


class SystemConfig(models.Model):
    _name = 'brocode.system.config'
    _description = 'Brocode Barbershop System Configuration'
    _inherit = ['mail.thread']
    _rec_name = 'name'

    name = fields.Char(string='Configuration Profile', default='Brocode Barbershop System Policy', required=True, readonly=True)

    # Branding & Portal
    company_name = fields.Char(
        string='Company / Brand Name',
        default=DEFAULTS['company_name'],
        required=True,
        tracking=True,
    )
    brand_logo = fields.Binary(
        string='Company / Brand Logo',
        attachment=True,
        help='Displayed on Odoo Login screen, App header, Customer Portal, and Executive PDF Reports.',
    )
    portal_announcement = fields.Char(
        string='Customer Portal Banner Announcement',
        default='',
        tracking=True,
        help='Optional announcement shown at the top of the public Customer Booking Portal.',
    )

    # Reservation & Scheduling Rules (FR-01 to FR-05)
    min_booking_advance_hours = fields.Integer(
        string='Min. Advance Booking / Cancel / Reschedule (Hours)',
        default=DEFAULTS['min_booking_advance_hours'],
        required=True,
        tracking=True,
    )
    slot_lock_duration_minutes = fields.Integer(
        string='Slot Lock Timeout Duration (Minutes)',
        default=DEFAULTS['slot_lock_duration_minutes'],
        required=True,
        tracking=True,
    )
    max_reschedule_allowed = fields.Integer(
        string='Max. Self-Service Reschedules per Booking',
        default=DEFAULTS['max_reschedule_allowed'],
        required=True,
        tracking=True,
    )
    slot_duration_minutes = fields.Integer(
        string='Default Time Slot Interval (Minutes)',
        default=DEFAULTS['slot_duration_minutes'],
        required=True,
        tracking=True,
    )

    # Store Operations & Branch Defaults (FR-07, FR-13)
    default_seating_capacity = fields.Integer(
        string='Default New Branch Seating Capacity',
        default=DEFAULTS['default_seating_capacity'],
        required=True,
        tracking=True,
    )
    default_min_barber_quota = fields.Integer(
        string='Default Min. Active Barber Quota',
        default=DEFAULTS['default_min_barber_quota'],
        required=True,
        tracking=True,
    )
    default_operating_hours = fields.Char(
        string='Default Branch Operating Hours',
        default=DEFAULTS['default_operating_hours'],
        required=True,
        tracking=True,
    )
    default_opening_hour = fields.Float(
        string='Standard Pre-Opening Hour (WIB)',
        default=DEFAULTS['default_opening_hour'],
        required=True,
        tracking=True,
    )
    default_closing_hour = fields.Float(
        string='Standard Store Closing Hour (WIB)',
        default=DEFAULTS['default_closing_hour'],
        required=True,
        tracking=True,
    )
    closing_overtime_hour = fields.Float(
        string='Overtime Closing Threshold (WIB)',
        default=DEFAULTS['closing_overtime_hour'],
        required=True,
        tracking=True,
        help='Closing past this hour automatically flags ClosedOvertime and requires overtime justification notes.',
    )

    # Procurement & Finance Rules (FR-08, FR-11)
    procurement_cutoff_day = fields.Integer(
        string='Monthly Routine PO Cut-Off Day (1-31)',
        default=DEFAULTS['procurement_cutoff_day'],
        required=True,
        tracking=True,
    )
    default_safety_stock = fields.Integer(
        string='Default Inventory Safety Stock',
        default=DEFAULTS['default_safety_stock'],
        required=True,
        tracking=True,
    )
    petty_cash_max_limit = fields.Float(
        string='Petty Cash Single Claim Soft Limit (IDR)',
        default=DEFAULTS['petty_cash_max_limit'],
        required=True,
        digits=(12, 2),
        tracking=True,
    )

    # Security & Access Control Rules (FR-18)
    max_failed_login_attempts = fields.Integer(
        string='Max. Consecutive Failed Logins Before Lockout',
        default=DEFAULTS['max_failed_login_attempts'],
        required=True,
        tracking=True,
    )
    account_lock_duration_minutes = fields.Integer(
        string='Account Lockout Duration (Minutes)',
        default=DEFAULTS['account_lock_duration_minutes'],
        required=True,
        tracking=True,
    )

    @api.constrains(
        'min_booking_advance_hours',
        'slot_lock_duration_minutes',
        'max_reschedule_allowed',
        'slot_duration_minutes',
        'default_seating_capacity',
        'default_min_barber_quota',
        'default_opening_hour',
        'default_closing_hour',
        'closing_overtime_hour',
        'procurement_cutoff_day',
        'default_safety_stock',
        'petty_cash_max_limit',
        'max_failed_login_attempts',
        'account_lock_duration_minutes',
    )
    def _check_config_values(self):
        for rec in self:
            if rec.min_booking_advance_hours < 0:
                raise ValidationError(_("Minimum advance booking hours cannot be negative."))
            if rec.slot_lock_duration_minutes <= 0:
                raise ValidationError(_("Slot lock duration must be greater than 0 minutes."))
            if rec.max_reschedule_allowed < 0:
                raise ValidationError(_("Maximum reschedule allowance cannot be negative."))
            if rec.slot_duration_minutes < 15 or rec.slot_duration_minutes > 240:
                raise ValidationError(_("Slot duration interval must be between 15 and 240 minutes."))
            if rec.default_seating_capacity <= 0 or rec.default_min_barber_quota <= 0:
                raise ValidationError(_("Default seating capacity and minimum barber quota must be positive integers."))
            if not (0.0 <= rec.default_opening_hour < rec.default_closing_hour <= 24.0):
                raise ValidationError(_("Standard opening hour must be earlier than closing hour (within 00:00 - 24:00)."))
            if not (rec.default_closing_hour <= rec.closing_overtime_hour <= 24.0):
                raise ValidationError(_("Overtime threshold hour must be greater than or equal to closing hour (<= 24:00)."))
            if not (1 <= rec.procurement_cutoff_day <= 31):
                raise ValidationError(_("Procurement cut-off day must be between 1 and 31."))
            if rec.default_safety_stock < 0 or rec.petty_cash_max_limit <= 0:
                raise ValidationError(_("Safety stock must be >= 0 and petty cash limit must be > 0."))
            if rec.max_failed_login_attempts < 1 or rec.account_lock_duration_minutes < 1:
                raise ValidationError(_("Max failed login attempts and lock duration must be at least 1."))

    def unlink(self):
        raise UserError(_("System Configuration profile cannot be deleted. Please edit its parameters instead."))

    @api.model
    def _load_default_logo_b64(self):
        addon_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        logo_path = os.path.join(addon_dir, 'static', 'src', 'img', 'brocode_logo.jpg')
        if os.path.isfile(logo_path):
            with open(logo_path, 'rb') as fh:
                return base64.b64encode(fh.read())
        return False

    def _sync_company_branding(self, logo_b64=None, company_name=None):
        if 'res.company' not in self.env:
            return
        company = None
        if hasattr(self.env, 'ref'):
            company = self.env.ref('base.main_company', raise_if_not_found=False)
        if not company:
            company = self.env['res.company'].sudo().search([], limit=1)
        if not company:
            return
        vals = {}
        if logo_b64:
            vals['logo'] = logo_b64
            if hasattr(company, '_fields') and 'favicon' in company._fields:
                vals['favicon'] = logo_b64
        if company_name:
            vals['name'] = company_name
        if vals:
            company.sudo().write(vals)

    @api.model
    def _apply_company_branding(self):
        default_logo = self._load_default_logo_b64()
        config = self.sudo().search([], limit=1)
        if not config:
            config = self.sudo().create({
                'name': 'Brocode Barbershop System Policy',
                'company_name': DEFAULTS['company_name'],
                'brand_logo': default_logo,
            })
        elif not config.brand_logo and default_logo:
            super(SystemConfig, config).write({'brand_logo': default_logo})
        effective_logo = config.brand_logo or default_logo
        self._sync_company_branding(
            logo_b64=effective_logo,
            company_name=config.company_name or DEFAULTS['company_name'],
        )
        return True

    def write(self, vals):
        res = super().write(vals)
        if 'brand_logo' in vals or 'company_name' in vals:
            for rec in self:
                rec._sync_company_branding(
                    logo_b64=rec.brand_logo if 'brand_logo' in vals else None,
                    company_name=rec.company_name if 'company_name' in vals else None,
                )
        changed = ', '.join(sorted(vals.keys()))
        if changed and 'brocode.audit.log' in self.env:
            for rec in self:
                self.env['brocode.audit.log'].log_event(
                    action_type='general_audit',
                    model_name='brocode.system.config',
                    record_ref=rec.name,
                    details=f"System configuration updated by {self.env.user.name}. Modified parameters: {changed}",
                    res_id=rec.id,
                )
        return res

    @api.model
    def get_config(self):
        config = self.sudo().search([], limit=1)
        if not config:
            return dict(DEFAULTS)
        return {
            'company_name': config.company_name or DEFAULTS['company_name'],
            'portal_announcement': config.portal_announcement or '',
            'min_booking_advance_hours': config.min_booking_advance_hours if config.min_booking_advance_hours is not None else DEFAULTS['min_booking_advance_hours'],
            'slot_lock_duration_minutes': config.slot_lock_duration_minutes or DEFAULTS['slot_lock_duration_minutes'],
            'max_reschedule_allowed': config.max_reschedule_allowed if config.max_reschedule_allowed is not None else DEFAULTS['max_reschedule_allowed'],
            'slot_duration_minutes': config.slot_duration_minutes or DEFAULTS['slot_duration_minutes'],
            'default_seating_capacity': config.default_seating_capacity or DEFAULTS['default_seating_capacity'],
            'default_min_barber_quota': config.default_min_barber_quota or DEFAULTS['default_min_barber_quota'],
            'default_operating_hours': config.default_operating_hours or DEFAULTS['default_operating_hours'],
            'default_opening_hour': config.default_opening_hour if config.default_opening_hour is not None else DEFAULTS['default_opening_hour'],
            'default_closing_hour': config.default_closing_hour if config.default_closing_hour is not None else DEFAULTS['default_closing_hour'],
            'closing_overtime_hour': config.closing_overtime_hour if config.closing_overtime_hour is not None else DEFAULTS['closing_overtime_hour'],
            'procurement_cutoff_day': config.procurement_cutoff_day or DEFAULTS['procurement_cutoff_day'],
            'default_safety_stock': config.default_safety_stock if config.default_safety_stock is not None else DEFAULTS['default_safety_stock'],
            'petty_cash_max_limit': config.petty_cash_max_limit or DEFAULTS['petty_cash_max_limit'],
            'max_failed_login_attempts': config.max_failed_login_attempts or DEFAULTS['max_failed_login_attempts'],
            'account_lock_duration_minutes': config.account_lock_duration_minutes or DEFAULTS['account_lock_duration_minutes'],
        }

    def action_reset_defaults(self):
        self.write(dict(DEFAULTS))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Defaults Restored'),
                'message': _('All Brocode Barbershop system policies have been restored to factory defaults.'),
                'type': 'info',
                'sticky': False,
            },
        }
