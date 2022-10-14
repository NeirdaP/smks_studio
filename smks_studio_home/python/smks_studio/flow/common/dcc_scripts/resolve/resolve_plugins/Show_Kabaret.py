from smks_studio.flow.common.dcc_scripts.resolve.gui.kabaret_gui import show_kabaret_context
from smks_studio.flow.common.dcc_scripts.resolve import utils

utils.Resolve = resolve  # local variable provided by Resolve
utils.Fusion = fusion  # local variable provided by Resolve


show_kabaret_context()
