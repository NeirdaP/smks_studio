'''

    smks_studio.flow.common.dcc_scripts.nuke.init.py:
    
    initialization of nuke for batch and gui
    This file is executed (not imported!) at each launch of nuke.

'''

from .config import batch
batch.generic_init()
