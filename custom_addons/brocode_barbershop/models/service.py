from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class Service(models.Model):
    _name = 'brocode.service'
    _description = 'Service Catalog'
    _order = 'name asc, id asc'
    _rec_name = 'name'

    name = fields.Char(string='Service Name', required=True, index=True)
    description = fields.Text(string='Description & Procedures')
    duration_minutes = fields.Integer(string='Duration (Minutes)', required=True, default=45)
    price = fields.Float(string='Official Price (IDR)', required=True, digits=(12, 2))
    is_active = fields.Boolean(string='Active', default=True, index=True)

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Service name must be unique!'),
    ]

    @api.constrains('duration_minutes', 'price')
    def _check_service_values(self):
        for record in self:
            if record.duration_minutes <= 0:
                raise ValidationError(_("Service duration must be a positive integer (> 0)."))
            if record.price < 0:
                raise ValidationError(_("Service price cannot be negative (>= 0)."))

    def get_service_details(self):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description or '',
            'duration_minutes': self.duration_minutes,
            'price': self.price,
            'is_active': self.is_active,
        }

    def getServiceDetails(self):
        return self.get_service_details()

    def calculate_service_price(self, quantity=1):
        self.ensure_one()
        return float(self.price) * max(1, int(quantity))

    def calculateServicePrice(self, quantity=1):
        return self.calculate_service_price(quantity=quantity)
