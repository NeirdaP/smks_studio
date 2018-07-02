'''

    SupamonkS Maya Organ Pipe userSetup.py
    
    Cross Production core initialization for all Maya versions.

All code (c)2011 supamonks studio inc. all rights reserved
'''

import os, sys

#
#
#   MAYA WILL NOT REPORT ERRORS HERE. YOU MUST CATCH AND REPORT EXCEPTIONS YOURSELF!
#
#
try:

    print('Initializing smks_studio Maya Organ Pipe')

    try:
        smks_studio_home = os.environ['SMKS_STUDIO_HOME']
    except KeyError:
        raise Exception('Could not find SMKS_STUDIO_HOME environment variable.')
    else:
        if not os.path.exists(smks_studio_home):
            raise Exception(
                'Invalid SMKS_STUDIO_HOME environment variable value,'
                ' path %r does not exists.' % (smks_studio_home,)
            )
        if smks_studio_home not in sys.path:
            print('Using SMKS_STUDIO_HOME:', smks_studio_home)
            sys.path.append(smks_studio_home)
            import smks_studio
            
    import smks_studio.flow.organ.organ_procs.maya.startup
    smks_studio.flow.organ.organ_procs.maya.startup.generic_init()

except Exception as err:
    print('Error execution smks_studio.flow.organ.organ_procs.maya.userSetup file')
    print('----------------------------')
    import traceback
    traceback.print_exc()
    print('----------------------------')
    print('Organ Pipe not installed correctly!')
