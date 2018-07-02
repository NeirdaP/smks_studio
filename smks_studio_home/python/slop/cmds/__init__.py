'''

    slop.cmds
    
    This package defines all the default commands available in a slop application.
    The commands are registered to the app by the plugin: slop.app.default_plugin_init
    
    Subpackages:
        ctrl    : all the GUI specific commands. Mostly introspective and not script friendly...
        io      : application new, open, save commands.
        item    : scene items access: activate, change_kind, rename, duplicate, execute, set_preset, etc...
        item.current: history of the current item path: get, set, prev, next, etc...

    The cmds are available thru the app's cmds attribute and their successive namespace.
    NB: the namespace tends to follow the python package names must its is not mandatory:
        current_item_path = app.cmds.item.current.get()
        app.cmds.item.desactivate(current_item_path, [])
        

'''