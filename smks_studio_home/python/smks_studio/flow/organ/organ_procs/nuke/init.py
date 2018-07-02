'''

    smks_studio.flow.organ.organ_procs.nuke.init.py:
    
    initialization of nuke for batch and gui
    This file is executed (not imported!) at each launch of nuke.

'''

print("Not implemented !")
# import smks_studio.flow.organ.organ_procs.nuke.config.batch as batch_config
# batch_config.generic_init()

#import os, sys
#
#smks_admin_path = os.environ.get('SMKS_ADMIN_PATH')
#if smks_admin_path:
#    print 'Using SMKS_ADMIN_PATH', smks_admin_path
#    sys.path.insert(0, smks_admin_path)
#    
#    # Activate all auto_activated projects:
#    import auto_activate
#    
#    # Activate this project:
#    import smks_admin.dev_project
#    smks_admin.dev_project.DevProject.get('SupaNuke').activate()
#
#    # Now we can configure nuke
#    import smks_nuke.config.batch
#    smks_nuke.config.batch.generic_init()
#
#else:
#    raise Exception('SMKS_ADMIN_PATH not found in environment. Cannot activate SupaNuke Dev Proj.')
#
