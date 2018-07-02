'''

    This file is exefile'd by the application plugin manager.

    The 'plugins' name is define before executing this file and
    points to the plugin manager.

'''

from slop.model import values
from slop.model import entities

from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection

import slop.cmds.ctrl
import slop.cmds.io
import slop.cmds.item
import slop.cmds.property


#--- to de-stress PyDev:
plugins = plugins #@UndefinedVariable (defined by slop plugin loader)


#--- Install the entity factory
plugins.add_entity_factory(entities.DefaultEntityFactory())

#--- Register Value Types
plugins.register_value_types(values.get_value_types())

#--- Install Commands:
plugins.get_cmd_collection().add_cmds('ctrl', slop.cmds.ctrl.CtrlCmds)
plugins.get_cmd_collection().add_cmds('io', slop.cmds.io.IOCmds)
plugins.get_cmd_collection().add_cmds('item', slop.cmds.item.ItemCmds)
plugins.get_cmd_collection().add_cmds('property', slop.cmds.property.PropertyCmds)

#--- Install gui plugins
if plugins.has_gui():
    import slop.gui.widgets.value_editors
    plugins.register_value_editors(
        {
            'PythonValue':slop.gui.widgets.value_editors.PythonValueEditor,
            'Ref': slop.gui.widgets.value_editors.RefValueEditor,
            'RGB': slop.gui.widgets.value_editors.ColorPicker,
            'RGBA': slop.gui.widgets.value_editors.AColorPicker,
        }
    )
    plugins.set_default_value_editor_name('PythonValue')
    #plugins.add_gui_plugin(...)
    