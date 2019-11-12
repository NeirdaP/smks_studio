'''

    SupamonkS Maya Organ Pipe userSetup.py
    
    Cross Production core initialization for all Maya versions.

All code (c)2011 supamonks studio inc. all rights reserved
'''

import os
import sys
import logging

#
#
#   MAYA WILL NOT REPORT ERRORS HERE. YOU MUST CATCH AND REPORT EXCEPTIONS YOURSELF!
#
#
try:
    logging.debug("Initialize Organ Embedded")
    try:
        import smks_studio
    except ImportError:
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
            sys.path.append(smks_studio_home)

    import smks_studio.flow.organ.organ_procs.maya.startup
    smks_studio.flow.organ.organ_procs.maya.startup.generic_init()

except Exception as err:
    import traceback

    errors = [
        'Error execution smks userSetup file',
        '----------------------------',
        traceback.format_exc(),
        '----------------------------',
        'Organ Pipe not installed correctly!'
    ]
    logging.error('\n'.join(errors))
