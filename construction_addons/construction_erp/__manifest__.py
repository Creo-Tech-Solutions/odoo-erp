{
    'name': 'Construction ERP',
    'version': '1.0.0',
    'category': 'Construction',
    'sequence': 0,
    'summary': 'Complete ERP profile for builders and contractors',
    'description': """
Construction ERP profile
========================
Installing this module turns a blank Odoo database into a construction ERP:

* Installs jobs & job costing, estimating, head contracts & progress claims,
  subcontracts, and site management
* Opens on the Jobs board for every user, instead of Discuss
* Turns off the OdooBot onboarding chat

This is the "tailored ERP" pattern: one profile module per client type that
selects the modules and defaults for that client.
""",
    'depends': [
        'construction',
        'construction_contract',
        'construction_subcontract',
        'construction_site',
    ],
    'post_init_hook': '_construction_erp_post_init',
    'application': True,
    'author': 'Creo Tech Solutions',
    'license': 'LGPL-3',
}
