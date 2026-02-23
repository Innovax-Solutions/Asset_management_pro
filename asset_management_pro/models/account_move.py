# -*- coding: utf-8 -*-
from odoo import models, fields

class AccountMove(models.Model):
    _inherit = 'account.move'

    asset_id = fields.Many2one('asset.management', string='Asset', copy=False,
                               ondelete='set null')
