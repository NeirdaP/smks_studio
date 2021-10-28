'''

    smks_studio.flow.common.dcc_scripts.nuke.meny.py:
    
    initialization of nuke for gui
    This file is executed (not imported!) at each launch of nuke gui.

'''

import smks_studio.flow.common.dcc_scripts.nuke.config.ui as ui_config

try:
    ui_config.generic_init()
except:
    import traceback
    traceback.print_exc()
