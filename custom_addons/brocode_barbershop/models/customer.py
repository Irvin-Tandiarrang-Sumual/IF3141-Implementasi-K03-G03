import re

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

PHONE_REGEX = re.compile(r'^(08|628)\d{8,12}$')

class Customer(models.Model):
    _name = 'brocode.customer'
    _description = 'Customer Profile Master Data'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'registered_at desc, id desc'
    _rec_name = 'name'

    name = fields.Char(string='Full Name', required=True, tracking=True, index=True)
    phone_number = fields.Char(string='WhatsApp Number', required=True, tracking=True, index=True)
    email = fields.Char(string='Email Address')
    user_id = fields.Many2one(comodel_name='res.users', string='Related User Account', index=True)
    preferred_barber_id = fields.Many2one(
        comodel_name='brocode.barber',
        string='Preferred Barber',
        tracking=True,
    )
    style_preferences = fields.Text(string='Haircut & Styling Preferences', tracking=True)
    total_visits = fields.Integer(string='Total Visits', compute='_compute_total_visits', store=True)
    registered_at = fields.Datetime(string='Registered At', default=fields.Datetime.now, readonly=True)

    reservation_ids = fields.One2many(comodel_name='brocode.reservation', inverse_name='customer_id', string='Reservations')

    _sql_constraints = [
        ('phone_number_unique', 'unique(phone_number)', 'This WhatsApp number is already registered for another customer!'),
    ]

    @api.depends('reservation_ids.reservation_status')
    def _compute_total_visits(self):
        completed_reservations = self.env['brocode.reservation']._read_group(
            domain=[
                ('customer_id', 'in', self.ids),
                ('reservation_status', '=', 'Completed')
            ],
            groupby=['customer_id'],
            aggregates=['__count']
        )
        visit_map = {customer.id: count for customer, count in completed_reservations}
        for record in self:
            record.total_visits = visit_map.get(record.id, 0)

    @api.constrains('phone_number')
    def _check_phone_number_format(self):
        for record in self:
            if not record.phone_number:
                continue
            cleaned_phone = re.sub(r'[\s\-+]', '', record.phone_number)
            if not PHONE_REGEX.match(cleaned_phone):
                raise ValidationError(_("Invalid WhatsApp number format. The number must start with '08' or '628' and contain 10-14 digits."))

    def action_view_reservations(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reservations - %s') % self.name,
            'res_model': 'brocode.reservation',
            'view_mode': 'list,calendar,form',
            'domain': [('customer_id', '=', self.id)],
            'context': {'default_customer_id': self.id},
        }

    def update_preferences(self, style_preferences=None, preferred_barber_id=None):
        self.ensure_one()
        vals: dict[str, object] = {}
        if style_preferences is not None:
            vals['style_preferences'] = style_preferences.strip()
        if preferred_barber_id:
            barber = self.env['brocode.barber'].browse(int(preferred_barber_id))
            if not barber.exists():
                raise ValidationError(_("Selected barber does not exist."))
            vals['preferred_barber_id'] = barber.id
        if vals:
            self.write(vals)
        return self

    @api.model
    def register_customer(self, name, phone_number, email=None, style_preferences=None):
        cleaned_phone = re.sub(r'[\s\-+]', '', str(phone_number or ''))
        existing = self.search([('phone_number', '=', cleaned_phone)], limit=1)
        if existing:
            return existing
        vals = {
            'name': name,
            'phone_number': cleaned_phone,
        }
        if email:
            vals['email'] = email
        if style_preferences:
            vals['style_preferences'] = style_preferences
        return self.create(vals)

    @api.model
    def registerCustomer(self, name, phone_number, email=None, style_preferences=None):
        return self.register_customer(name, phone_number, email=email, style_preferences=style_preferences)

    def increment_visit_count(self):
        for record in self:
            record.total_visits += 1
        return True

    def incrementVisitCount(self):
        return self.increment_visit_count()
