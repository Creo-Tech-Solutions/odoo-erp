{
    'name': 'Construction Site Management',
    'version': '1.0.0',
    'category': 'Construction',
    'sequence': 4,
    'summary': 'Site diaries, RFIs, defects, WHS incidents and toolbox talks',
    'description': """
Field and site records
======================
* Daily site diary: weather, labour on site by trade, plant, deliveries,
  visitors, delays (hours lost), work performed
* RFIs (requests for information) to architects/engineers with due dates,
  responses, and cost/time impact flags
* Defects and punch list items assigned to subcontractors, with location,
  photos and inspection workflow
* WHS incident register (injury, near miss, property damage, environmental)
  including notifiable incident flag
* Toolbox talks with attendance
""",
    'depends': ['construction'],
    'data': [
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'views/construction_site_diary_views.xml',
        'views/construction_rfi_views.xml',
        'views/construction_defect_views.xml',
        'views/construction_safety_incident_views.xml',
        'views/construction_toolbox_talk_views.xml',
        'views/project_project_views.xml',
    ],
    'author': 'Creo Tech Solutions',
    'license': 'LGPL-3',
}
