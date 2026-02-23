{
    'name': 'Asset Management Pro',
    'version': '2.0',
    'summary': 'Production-grade Asset Management with depreciation scheduling, approval workflows, location tracking, and accounting integration',
    'category': 'Operations',
    'author': 'Ashu',
    'license': 'LGPL-3',

    'depends': [
        'base',
        'hr',
        'mail',
        'account',
    ],

    # NOTE: Uninstall asset_management_fixed before installing this module
    # to avoid view conflicts

    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/category_views.xml',
        'report/asset_label_report.xml',
        'views/asset_views.xml',
        'views/asset_search.xml',
        'views/transfer_views.xml',
        'views/maintenance_views.xml',
        'views/depreciation_views.xml',
        'views/menu.xml',
    ],

    'installable': True,
    'application': True,
    'auto_install': False,
}
