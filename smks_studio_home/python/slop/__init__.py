'''

    slop - Supamonks Layered Object Properties
    
    The slop package is used to describe and instantiate hierarchical objects
    and their properties using opinions.
    
    Opinions are stored in "stage" files that can be layered together.
    The result of the layers composition is a "scene" of "items" able to instantiate "entities".

    The entity types and their parameters' value types are provided thru the plugin system.
    
    On top of this model, slop provides an command based API and a generic GUI using those commands.
    You will need PyQt4 or PySide in order to use the GUI.
    The plugin system can be used to extend GUI.

    To run the slop GUI you can import the module
        slop.gui.standalone
    from the command line:
        python -m slop.gui.standalone
    
'''

