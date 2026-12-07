{
    'name': 'Construction Subcontracts',
    'version': '1.0.0',
    'category': 'Construction',
    'sequence': 3,
    'summary': 'Subcontract agreements, subcontractor claims, retention held and compliance',
    'description': """
Subcontractor management
========================
* Subcontracts are purchase orders flagged as subcontracts: their value is a
  commitment against the job budget by cost code
* Subcontractor progress claims: % complete per subcontract item, previous
  claims, retention withheld (with cap), payment schedule and vendor bill
* Retention held from subcontractors posted to a retention payable account
* Subcontractor compliance: licence, public liability and workers'
  compensation insurance expiry; claims cannot be approved while expired
""",
    'depends': ['construction'],
    'data': [
        'security/ir.access.csv',
        'views/res_partner_views.xml',
        'views/purchase_order_views.xml',
        'views/construction_subcontract_claim_views.xml',
        'views/project_project_views.xml',
    ],
    'author': 'Creo Tech Solutions',
    'license': 'LGPL-3',
}
