'''

    This file install the SLOP VRAK plugins.

    The 'plugins' name is define by SLOP before executing this file. 
'''

import vrak.entities
import vrak.cmds

import vrak.scene


#--- to de-stress PyDev:
plugins = plugins #@UndefinedVariable (defined by slop plugin loader)

#--- Init the VRAK Scene:
vrak.scene.Scene(plugins.app())

#--- Install the entity plugin
for factory in vrak.entities.get_factories():
    plugins.add_entity_factory(factory) 

#--- Register Value Types
plugins.register_value_types(vrak.entities.get_value_types())

#--- Install Commands:
plugins.get_cmd_collection().add_cmds('vrak', vrak.cmds.VrakCmds)

#--- Install the Gui Plugin
if plugins.has_gui():
    
    # Declare the resources folders:
    # (nb: the VRAK and VRay resources name are so to match the entity factory names)
    import vrak.gui.icons.vrak
    plugins.resources().add_folder('VRAK Shaders', vrak.gui.icons.vrak.__file__)
    plugins.resources().add_folder('VRAK Renders', vrak.gui.icons.vrak.__file__)
    plugins.resources().add_folder('VRAK Tools', vrak.gui.icons.vrak.__file__)
    import vrak.gui.icons.vray
    plugins.resources().add_folder('VRay', vrak.gui.icons.vray.__file__)
    import vrak.gui.icons.gui
    plugins.resources().add_folder('vrak.gui', vrak.gui.icons.gui.__file__)
    import vrak.gui.icons.vsl
    plugins.resources().add_folder('VSL', vrak.gui.icons.vsl.__file__)
    # Add the Vrak ToolBar plugin
    plugins.add_gui_plugin(vrak.gui.VRAKGuiPlugin())
    
    # Add Vrak value editors
    from vrak.gui.value_editors import color_pickers, file
    plugins.register_value_editors({
        'VRAK_Color_picker': vrak.gui.value_editors.color_pickers.ColorPicker,
        'VRAK_AColor_picker': vrak.gui.value_editors.color_pickers.AColorPicker,
        'VRAK_FileDialog': vrak.gui.value_editors.file.FileDialog,
        'VRAK_FolderDialog': vrak.gui.value_editors.file.FolderDialog
    })
