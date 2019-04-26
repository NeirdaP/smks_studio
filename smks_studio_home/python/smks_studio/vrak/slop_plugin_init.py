'''

    This file install the SLOP SMKS plugins.

    The 'plugins' name is define by SLOP before executing this file. 
'''

from smks_studio.vrak.entities import get_factories
from smks_studio.vrak.td import gui as td_gui
from smks_studio.vrak import gui
import smks_studio.vrak.gui.icons


def install():
    global plugins
    # --- Install the entity plugin
    for factory in get_factories():
        plugins.add_entity_factory(factory)

    # --- Install the Gui Plugin
    if plugins.has_gui():
        for factory in get_factories():
            plugins.resources().add_folder(factory.name, smks_studio.vrak.gui.icons.__file__)

        plugins.add_gui_plugin(gui.SmksVrakGuiPlugin())
        td_gui.install_to(plugins.has_gui(), plugins)


install()
