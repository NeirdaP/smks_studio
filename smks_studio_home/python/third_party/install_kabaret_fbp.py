# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import sys
import os
from smks_studio.utils.python import load_source_as_module

package_path = os.path.join(os.path.dirname(__file__), "kabaret.flow_button_pages", "python")
module_path = os.path.join(package_path, "kabaret", "__init__.py")
load_source_as_module(module_path, "kabaret_flow_button_pages")

module_path = os.path.join(package_path, "kabaret", "flow_button_pages", "__init__.py")
load_source_as_module(module_path, "kabaret.flow_button_pages")
