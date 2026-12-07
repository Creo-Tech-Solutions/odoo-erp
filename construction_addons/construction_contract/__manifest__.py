{
    'name': 'Construction Contracts & Progress Claims',
    'version': '1.0.0',
    'category': 'Construction',
    'sequence': 2,
    'summary': 'Head contract: schedule of values, variations, progress claims, retention',
    'description': """
Head contract administration
============================
* Schedule of values (contract breakdown) built from the winning estimate
* Variations: submit, approve or reject; approved variations adjust the
  contract sum, the claimable schedule, the job budget and the programme (EOT)
* Progress claims (payment claims under the Security of Payment Acts):
  percent complete per item, previous claims, retention with cap,
  payment schedule (certified amount) and due date
* Tax invoices generated from certified claims, retention posted to a
  retention receivable account
* Retention release at practical completion and at the end of the DLP
""",
    'depends': ['construction'],
    'data': [
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'data/product_data.xml',
        'views/construction_contract_item_views.xml',
        'views/construction_variation_views.xml',
        'views/construction_progress_claim_views.xml',
        'views/project_project_views.xml',
        'wizard/construction_retention_release_views.xml',
        'report/construction_progress_claim_reports.xml',
        'report/construction_progress_claim_templates.xml',
    ],
    'author': 'Creo Tech Solutions',
    'license': 'LGPL-3',
}
