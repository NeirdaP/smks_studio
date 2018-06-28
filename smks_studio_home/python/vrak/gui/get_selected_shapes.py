'''


'''

from slop.app.input import Input


def get_selected_shapes(gui):
    try:
        import maya.cmds
    except:
        raise Exception('You must be in Maya to use maya.cmds')
    
    default_path = gui.app.cmds.item.current.get()+'/Selector'
    
    shapes = maya.cmds.filterExpand(selectionMask=12, fullPath=True) or []
    if not shapes:
        inputs = Input('Get Selected Shapes')
        inputs.add_text('No shape found under maya selection.')
        inputs.add_button('Ok', 0)
        gui.get_inputs(inputs)
        return
    
    inputs = Input('Get Selected Shapes')
    inputs.add_field('Shapes', 'select_list', shapes)
    inputs.add_field('Selector to Create', 'str', default_path)
    inputs.add_button('Get All', 1)
    inputs.add_button('Get Selected Only', 2)
    inputs.add_button('Cancel', 0)
    inputs = gui.get_inputs(inputs)
    if not inputs.result:
        return
    
    if inputs.result == 2:
        shapes = inputs.get_value('Shapes')
        if not shapes:
            inputs = Input('Get Selected Shapes')
            inputs.add_text('No shapes were selected in the list :/')
            inputs.add_button('Duh!', 0)
            gui.get_inputs(inputs)
            return
    
    path = inputs.get_value('Selector to Create')
    if not path or ' ' in path:
        inputs = Input('Get Selected Shapes')
        inputs.add_text('Invalid path for the Selector to create:\n'+path)
        inputs.add_button('Duh!', 0)
        gui.get_inputs(inputs)
        return
        
    print('Creating Selector for shapes:')
    for shape in shapes:
        print('  ', shape)

    gui.app.cmds.item.change_kind(path, [], '_wathever_', 'Selector')
    gui.app.cmds.item.set_properties(path, [], patterns=' '.join(shapes))
    gui.app.cmds.item.current.set(path)
    