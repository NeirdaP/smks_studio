'''

    smks_studio.flow.organ.organ_procs.nuke.meny.py:
    
    initialization of nuke for gui
    This file is executed (not imported!) at each launch of nuke gui.

'''

import smks_studio.flow.organ.organ_procs.nuke.config.ui as ui_config

try:
    ui_config.generic_init()
except:
    import traceback
    traceback.print_exc()
