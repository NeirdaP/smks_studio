'''

    This file install the SLOP SMKS plugins.

    The 'plugins' name is define by SLOP before executing this file. 
'''

from smks_studio.vrak.entities import get_factories
from smks_studio.vrak.import_from_project import import_from_project

#--- to de-stress PyDev:
plugins = plugins #@UndefinedVariable (defined by slop plugin loader)


#--- Install the entity plugin
for factory in get_factories():
    plugins.add_entity_factory(factory) 

if 0:
    # one day we should adapt those stuff from neopipe...
    plugins.register_file_protocols([
        file_protocols.NamedFileProtocol,
        file_protocols.NeoPipeFileProtocol,
    ])

#--- Install the Gui Plugin
if plugins.has_gui():
    # Declare the resources folders:
    # (the resource name must match the factory name)
    import smks_studio.vrak.gui.icons
    for factory in get_factories():
        plugins.resources().add_folder(factory.name, smks_studio.vrak.gui.icons.__file__)

    from smks_studio.vrak import gui
    
    plugins.add_gui_plugin(gui.SmksVrakGuiPlugin())

try:
    project_vrak_gui = import_from_project('project_vrak_gui', do_reload=True, raise_on_fail=True)
except:
    print('Warning: smks_studio.vrak: could not import "project_vrak_gui" module')
else:
    project_vrak_gui.install_to(plugins.has_gui(), plugins)

try:
    project_vrak_wizard = import_from_project('project_vrak_wizard', do_reload=True, raise_on_fail=True)
except Exception as err:
    print('Warning: smks_studio.vrak: could not import "project_vrak_wizard" module (%s)' % (err,))
else:
    project_vrak_wizard.install_to(plugins)