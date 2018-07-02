'''

    slop.app
    
    This package defines the slop run-time system, a.k.a the 'app'.
    
    An app must be created to use slop:
        It is responsible of the plugin management (lookup, instantiation, installation).
        It holds all the commands (controlers) available to alter the document (model).
        It also holds a list of views and forwards model event to them.

    As almost every aspect of the app can be extended by a plugin, it actually delegate
    almost everything to its plugin manager.
    
    The plugin manager uses the env var "SLOP_PLUGIN_PATH" to find python module that looks
    like slop plugin declaration.
    The env var must be a ';' separated list of path containing a file named "slop_plugin_init.py"
    Those file are called "plugins"
    
    Each plugin will be executed by slop with a variable "plugins" containing the plugin
    manager instance.
    It can then alter many aspect of the app by registering and/or setting stuffs upon it:
        plugins.set_resources() :       change the module used to find icons and other resources
        plugins.load_plugin():          load other (arbitrary) plugin files
        plugins.add_entity_factory():   register new entity factory (make the factory entity types available to the scene)
        plugins.register_value_types(): register new value types for entity params
        plugins.register_value_editors(): register value editor types (for GUI)
        plugins.register_file_protocols(): register or override file protocols 
        plugins.add_gui_plugin():       register a GUI plugin. Used to add toolbars, widgets etc...
        plugins.get_cmd_collection():   access a cmd collection to register, rename, duplicate, alter available cmds
    
    The app uses a plugin to create its default state: slop.app.default_plugin_init
    This file is a good example of how one can build his very own slop plugin.
    
    NB: There are two kind of app available in slop: 
        slop.app.script_app.ScriptApp   : An app without GUI you can use with a bare python.
        slop.gui.app.App                : An app using PyQt4 or PySide ad GUI. One of those two package must be available in you python.
    
    
'''
