'''

    smks_studio.flow.organ.organ_procs.nuke.init.py:
    
    initialization of nuke for batch and gui
    This file is executed (not imported!) at each launch of nuke.

'''

import smks_studio.flow.organ.organ_procs.nuke.config.batch as batch_config
batch_config.generic_init()
