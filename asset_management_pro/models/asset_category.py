# -*- coding: utf-8 -*-
from odoo import models, fields

class AssetCategory(models.Model):
    _name = 'asset.category'
    _description = 'Asset Category'

    name = fields.Char(string='Category Name', required=True)
    description = fields.Text(string='Description')
    depreciation_rate = fields.Float(string='Depreciation Rate (%)', default=20.0)
    depreciation_method = fields.Selection([
        ('straight_line', 'Straight Line'),
        ('declining', 'Declining Balance'),
        ('sum_of_years', 'Sum of Years Digits'),
    ], string='Depreciation Method', default='straight_line', required=True)
    useful_life_years = fields.Integer(string='Useful Life (Years)', default=5)
    salvage_value_pct = fields.Float(string='Salvage Value (%)', default=0.0,
        help='Percentage of purchase value retained at end of useful life')

    # Accounting
    asset_account_id = fields.Many2one('account.account', string='Asset Account',
        domain="[('account_type', 'in', ['asset_fixed', 'asset_non_current'])]")
    depreciation_account_id = fields.Many2one('account.account',
        string='Depreciation Account',
        domain="[('account_type', '=', 'expense')]")
    accumulated_depreciation_account_id = fields.Many2one('account.account',
        string='Accumulated Depreciation Account',
        domain="[('account_type', 'in', ['asset_fixed', 'asset_non_current'])]")
