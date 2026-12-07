{
    'name': 'Construction ERP - Sample Data',
    'version': '1.0.0',
    'category': 'Construction',
    'summary': 'Realistic sample jobs, claims, subcontracts and site records for demos',
    'description': """
Loads a worked example so every screen has data:

* Nguyen Residence: a two-storey new home under construction. Won estimate,
  budget, variations, two progress claims, three subcontracts with claims,
  material purchases, timesheets, site diaries, RFIs, defects and a near miss
* Harbour Townhouses: six townhouses at practical completion with retention
  held and defects liability items
* Coastal Council Amenities Block: submitted tender; Bayview Duplex: lost tender
""",
    'depends': ['construction_erp'],
    'post_init_hook': '_construction_demo_post_init',
    'author': 'Creo Tech Solutions',
    'license': 'LGPL-3',
}
