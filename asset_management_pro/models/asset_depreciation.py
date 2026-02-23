# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import UserError
from datetime import date

class AssetDepreciation(models.Model):
    _name = 'asset.depreciation'
    _description = 'Asset Depreciation'
    _order = 'date asc'
    _inherit = ['mail.thread']

    asset_id = fields.Many2one('asset.management', string='Asset',
                               required=True, ondelete='cascade')
    date = fields.Date(string='Depreciation Date', required=True)
    amount = fields.Float(string='Depreciation Amount', required=True)
    method = fields.Selection([
        ('straight_line', 'Straight Line'),
        ('declining', 'Declining Balance'),
        ('sum_of_years', 'Sum of Years Digits'),
        ('manual', 'Manual'),
    ], string='Method', default='manual')
    remaining_value = fields.Float(string='Remaining Value',
                                   compute='_compute_remaining_value', store=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),
    ], string='Status', default='draft', tracking=True)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True)
    note = fields.Char(string='Note')

    @api.depends('asset_id', 'asset_id.purchase_value',
                 'asset_id.depreciation_ids.amount',
                 'asset_id.depreciation_ids.state', 'amount')
    def _compute_remaining_value(self):
        for rec in self:
            if not rec.asset_id:
                rec.remaining_value = 0.0
                continue
            prior = self.search([
                ('asset_id', '=', rec.asset_id.id),
                ('state', '=', 'posted'),
                ('id', '<=', rec.id),
            ])
            rec.remaining_value = rec.asset_id.purchase_value - sum(prior.mapped('amount'))

    def action_post(self):
        for rec in self:
            if rec.state == 'posted':
                raise UserError('This depreciation line is already posted.')
            rec._create_journal_entry()
            rec.state = 'posted'

    def action_reset_draft(self):
        for rec in self:
            if rec.move_id:
                rec.move_id.button_draft()
                rec.move_id.button_cancel()
                rec.move_id = False
            rec.state = 'draft'

    def _create_journal_entry(self):
        for rec in self:
            cat = rec.asset_id.category_id
            if not cat or not cat.depreciation_account_id \
                    or not cat.accumulated_depreciation_account_id:
                continue
            journal = self.env['account.journal'].search(
                [('type', '=', 'general')], limit=1)
            if not journal:
                continue
            move = self.env['account.move'].create({
                'journal_id': journal.id,
                'date': rec.date,
                'asset_id': rec.asset_id.id,
                'ref': f'Depreciation: {rec.asset_id.name} [{rec.asset_id.asset_code}]',
                'line_ids': [
                    (0, 0, {
                        'account_id': cat.depreciation_account_id.id,
                        'debit': rec.amount,
                        'credit': 0.0,
                        'name': f'Depreciation - {rec.asset_id.name}',
                    }),
                    (0, 0, {
                        'account_id': cat.accumulated_depreciation_account_id.id,
                        'debit': 0.0,
                        'credit': rec.amount,
                        'name': f'Acc. Depreciation - {rec.asset_id.name}',
                    }),
                ],
            })
            move.action_post()
            rec.move_id = move.id
