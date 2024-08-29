import hou


def reload(kwargs):
    
    _node = kwargs['node']

    nodes = hou.nodeType(hou.objNodeTypeCategory(),'SupaImport::1.0').instances()
    if len(nodes) < 1:
        _node.parm('main_node_found').set(0)
        _node.parm('unload_all').pressButton()
        return

    main_node = nodes[0]
    
    _node.parm('main_node_found').set(1)
    _node.parm('found_supaImport_node').set(main_node.path())
    
def create_supaImport(kwargs):
    hou.node('/obj').createNode('SupaImport::1.0','SupaImport',force_valid_node_name=True)
    reload(kwargs)
    
def go_to_main_node(kwargs):

    _node = kwargs['node']
    main_node = hou.node(_node.parm('found_supaImport_node').eval())

    go_to(main_node)
    
def go_to(node):
    #Goes to a node by finding the editor pane setting it to the parent zooms out and zooms in to the node as well as selecting it
    editor = hou.ui.paneTabOfType(hou.paneTabType.NetworkEditor)
    editor.cd(node.parent().path())
    #editor.setVisibleBounds(editor.itemRect(node),0.0,max_scale=250.0,set_center_when_scale_rejected=True)
    #print(editor.itemRect(node))
    x = editor.itemRect(node)
    x.expand(hou.Vector2(5,5))
    editor.setVisibleBounds(x,set_center_when_scale_rejected=True)
    editor.setVisibleBounds(editor.itemRect(node), 0.4,set_center_when_scale_rejected=True)
    hou.clearAllSelected()
    node.setSelected(True)
    
    
def load_import(kwargs):
    
    _node = kwargs['node']
    _parm = kwargs['parm']
    main_node = hou.node(_node.parm('found_supaImport_node').eval())
    
    value = _parm.menuItems()[_parm.eval()]
    
    current_loaded_count = _node.parm('loaded_import_list').eval()
    
    if value[:7]=='__ALL__':
        #Import all of a certain type only returns a string (ex : __ALL__ASSETS) see menu scripts
        import_type = value[7:]
        
        to_load = []
        for i in range(main_node.parm(import_type+'_imports_list').eval()):
            to_load.append(import_type+"_"+str(i+1))
            
        if len(to_load)==0:
            with hou.undos.disabler():
                _parm.set(0)
            return
            
        #check if all items are already loaded
        all_items = []
        for i in range(current_loaded_count):
            all_items.append(_node.parm('ref_'+str(i+1)).eval())
        
        #every input of this type has already been loaded
        if all(item in all_items for item in to_load):
            choice = hou.ui.displayCustomConfirmation('all '+import_type+' inputs are already loaded, do you want to unload them all or keep them loaded ?',buttons=('Unload all '+import_type+' inputs','Keep  all '+import_type+' inputs loaded'),severity = hou.severityType.Warning,default_choice=1,close_choice=1,title='All inputs already loaded',suppress=hou.confirmType.SiblingChannelGroups)
            if choice == 0:
                already_deleted = 0
                for i,item in enumerate(all_items):
                    if item in to_load:
                        _node.parm('loaded_import_list').removeMultiParmInstance(i-already_deleted)
                        already_deleted += 1
            update_output_string(_node)
            with hou.undos.disabler():
                _parm.set(0)
            return
            
        for item in to_load:
            if item not in all_items:
                add_item(_node,item)
        update_output_string(_node)
        with hou.undos.disabler():
            _parm.set(0)
        return
    
    import_type = value.split('_')[0]
    multiparm_index = int(value.split('_')[1])
    
    import_name = main_node.parm(import_type+'_name'+str(multiparm_index)).eval()
    
    #check if an item is already loaded
    for i in range(current_loaded_count):
        ref = _node.parm('ref_'+str(i+1)).eval()
        if ref == value:
            choice = hou.ui.displayCustomConfirmation(import_name+' is already loaded, do you want to unload it or keep it loaded ?',buttons=('Unload '+import_name,'Keep '+import_name+' loaded'),severity = hou.severityType.Warning, default_choice=1 ,close_choice = 1, title='Input already loaded')
            if choice == 0:
                _node.parm('loaded_import_list').removeMultiParmInstance(i)
                update_output_string(_node)
            with hou.undos.disabler():
                _parm.set(0)
            return

    add_item(_node,value)
    
    update_output_string(_node)
    with hou.undos.disabler():
        _parm.set(0)
    
    
def add_item(_node,value):

    main_node = hou.node(_node.parm('found_supaImport_node').eval())

    import_type = value.split('_')[0]
    multiparm_index = int(value.split('_')[1])
    
    

    current_loaded_count = _node.parm('loaded_import_list').eval()
    _node.parm('loaded_import_list').set(current_loaded_count + 1)
    
    _node.parm('ref_'+str(current_loaded_count+1)).set(value)

    _node.parm('import_type_'+str(current_loaded_count+1)).set(import_type)
    
    _node.parm('import_node_'+str(current_loaded_count+1)).set(main_node.parm(import_type+'_node_path_'+str(multiparm_index)).eval())
    
    import_name = main_node.parm(import_type+'_name'+str(multiparm_index)).eval()
    _node.parm('import_name_'+str(current_loaded_count+1)).set(import_name)
    
def go_to_input_node(kwargs):
    
    _node = kwargs['node']
    
    path = _node.parm('import_node_'+kwargs['script_multiparm_index']).eval()
    node = hou.node(path)
    go_to(node)
    

def update_output_string(_node):
    
    _node.setComment('')
    _node.parm('OUT').set('')
    for i in range(_node.parm('loaded_import_list').eval()):
        name = _node.parm('import_name_'+str(i+1)).eval()
        _node.appendComment('    '+name)
        node_path = _node.parm('import_node_'+str(i+1)).eval()
        current = _node.parm('OUT').eval()
        _node.parm('OUT').set(current+' '+node_path)
    

def unload_all(kwargs):

    _node = kwargs['node']
    
    _node.parm('loaded_import_list').set(0)
    update_output_string(_node)
    
def unload_import(kwargs):

    _node = kwargs['node']
    
    _node.parm('loaded_import_list').removeMultiParmInstance(int(kwargs['script_multiparm_index'])-1)
    
    update_output_string(_node)
    
    
def load_config(_node,items):
    #Called from SupaImport node when creating a SupaLoadImport to tell it what to load
    
    #no need to check for already existing since this is called on a newly created node
    for item in items:
        add_item(_node,item)
    
    update_output_string(_node)
    
    
    
    