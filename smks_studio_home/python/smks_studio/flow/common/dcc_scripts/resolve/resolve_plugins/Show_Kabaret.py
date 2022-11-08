from smks_studio.utils.python.install_env import install_python_environment

try:
    import kabaret
    import six
except ImportError:
    install_python_environment()

from smks_studio.flow.common.dcc_scripts.resolve.process.kabaret_session import show_kabaret_context
from smks_studio.flow.common.dcc_scripts.resolve.gui import kabaret_gui
from smks_studio.flow.common.dcc_scripts.resolve import utils


utils.Resolve = resolve  # local variable provided by Resolve
utils.Fusion = fusion  # local variable provided by Resolve
try:
    current_page = resolve.GetCurrentPage()
    resolve.OpenPage("fusion")
    resolve.OpenPage(current_page)
    utils.Composition = fusion.GetCurrentComp()  # local variable provided by Resolve
except NameError:
    utils.Composition = None

show_kabaret_context()
kabaret_gui.APP.exec_()
