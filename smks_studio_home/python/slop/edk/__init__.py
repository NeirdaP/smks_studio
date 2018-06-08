'''

    slop.edk - slop extension developer kit
    
    This module is a namespace containing all one need to create 
    slop plugins:
    
    
    Entity, Param, ChoiceParam, BoolParam:
        The class Entity must be inherited to create plugin's entities.
        The Param, ChoiceParam and BoolParams are class descriptors to 
        use on your Entity subclasses to declare its parameters.
        See the examples to dig this out.
        
    EntityFactory:
        The entity factory is used to make entity types available to slop.
        You must inherit it and use your new factory's register() decorator (it is
        a class method) on each of your Entity subclasses.
        
        One plugin may declare several entity factories.
        Note that the name of the factory must be unique in all factories and
        will be presented to the user in the GUI.
        
        You plugin must register your factories with:
            plugins.add_entity_factory(my_kool_factory)
            plugins.add_entity_factory(my_other_factory)
            
            
    Value:
        This is the base class for opinions value. 
        You must inherit it and implement all you can in order for you value 
        to be savable/readable and optionally editable by editors.
        Your plugin must register your value types with:
            plugins.register_value_types(
                {
                    'name.space.to.my_value_type1': MyValueType,
                    'name.space.to.my_value_type2': MyOtherValueType,
                }
            )
            
    FileProtocol:
        This is the base class for all file protocol.
        You must inherit it to inject file path/url/content behavior.

        Your plugin must register your file protocoles with:
            plugins.register_file_protocols(
                [my_asset_protocol, my_preset_protocol]
            )
        
        Your classes will be instantiated when needed.
        
        BEWARE that protocol order matters: 
        the last one added will be ask to handle the url first.

    cmd and cmd_collection sub modules:
        Those modules let you define and group new commands.
        See slop.cmds.io for a simple example of command implementation.
        
        Your plugin must register your command with:
            plugins.get_cmd_collection().add_cmds('my_plugin', MyPluginCommandGroup)
        
        If your plugin must declare sub command groups, see how the slop.cmds.item module
        declares the item group and the item.current sub group.

    gui.GuiPlugin
        This class must be inherited to create a GUI plugin.
        The GUI plugin's install() method will be called when appropriate.
        Your subclass can override this method to alter anything in the GUI, but 
        it MUST call the base implementation!
        
        

'''

from ..model.entities import EntityFactory, Entity, Param, ChoiceParam, BoolParam
from ..model.values import Value
from ..model.file_protocol import FileProtocol
