#This node is an Obj level node to manage all SupaExports in your file
#Basically a hub to see all your exports and easily reexport them

import hou

def reload(kwargs):
    #Reload the node to find and add all SupaExport nodes
    
    _node = kwargs['node']
    
    #get all Export nodes
    nodes = hou.sopNodeTypeCategory().nodeType('SupaExport::1.0').instances()
    
    #update list to add all nodes
    _node.parm('exports_list').set(len(nodes))
    
    for i,node in enumerate(nodes):
        #This is a 'fake' kwargs with the target node as 'node' item to be able to call the nodes reload() function from its python module
        to_node_kwargs = {}
        to_node_kwargs['node'] = node
        node.type().hdaModule().reload(to_node_kwargs)
    
        #Add all parameters from the node 
        _node.parm('export_name_'+str(i+1)).set(node.parm('export_name').eval())
        _node.parm('export_name'+str(i+1)).set(node.parm('export_name').eval())
        _node.parm('export_node'+str(i+1)).set(node.path())
        export_path = node.parm('export_path').unexpandedString().replace('$F4','\$F4')
        _node.parm('export_path'+str(i+1)).set(export_path)
    
        if node.parm('hide_warning').eval():
            _node.parm('file_found'+str(i+1)).set('No File found')
        else:
            _node.parm('file_found'+str(i+1)).set(export_path.split('/')[-1]+'        '+node.parm('warningMessage3').evalAsString())

        _node.parm('render_frames'+str(i+1)).deleteAllKeyframes()
        _node.parm('render_frames'+str(i+1)).set(node.parm('export_frames').eval())
        
        #This will fail if parm doesn't contain an expression in which case just get the direct value
        try:
            _node.parm('single_frame'+str(i+1)).setExpression(node.parm('single_frame').expression())
        except hou.OperationFailed:
            _node.parm('single_frame'+str(i+1)).deleteAllKeyframes()
            _node.parm('single_frame'+str(i+1)).set(node.parm('single_frame').eval())

        try:
            _node.parm('multi_frame'+str(i+1)+'x').setExpression(node.parm('multi_frame_x').expression())
        except hou.OperationFailed:
            _node.parm('multi_frame'+str(i+1)+'x').deleteAllKeyframes()
            _node.parm('multi_frame'+str(i+1)+'x').set(node.parm('multi_frame_x').eval())
            
        try:
            _node.parm('multi_frame'+str(i+1)+'y').setExpression(node.parm('multi_frame_y').expression())
        except hou.OperationFailed:
            _node.parm('multi_frame'+str(i+1)+'y').deleteAllKeyframes()
            _node.parm('multi_frame'+str(i+1)+'y').set(node.parm('multi_frame_y').eval())
            
            
            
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

def go_to_node(kwargs):
    #called from 'Go' button
    
    _node = kwargs['node']
    
    #Go to the referenced export node, very useful to check which node it is and change additional parameters
    node_path = _node.parm('export_node'+kwargs['script_multiparm_index']).eval()
    node = hou.node(node_path)
    go_to(node)

    
def open_folder(kwargs):
    #Opens the export folder of the node
    
    _node = kwargs['node']
    
    #Just press the nodes open folder button instead of re-implementing it from the file_path
    node_path = _node.parm('export_node'+kwargs['script_multiparm_index']).eval()
    node = hou.node(node_path)
    node.parm('open_folder').pressButton()
    
def change_frames(kwargs):
    #Callback when export frames are modified we want to update the Export nodes frames to
    #This is the single/frame range menu
    
    _node = kwargs['node']
    
    parm = _node.parm('render_frames'+kwargs['script_multiparm_index'])
    node_path = _node.parm('export_node'+kwargs['script_multiparm_index']).eval()
    
    node = hou.node(node_path)
    
    #Fail if not an expression then just get values
    try:
        node.parm('export_frames').setExpression(parm.expression())
    except hou.OperationFailed:
        node.parm('export_frames').deleteAllKeyframes()
        node.parm('export_frames').set(parm.eval())
        
    #Reload the node to in turn reload sub nodes in case where export type is a vdb
    #then frame range has $F4 in export_path so if the path has changed update it
    reload(kwargs)
        
def change_single_frame(kwargs):
    #Callback when in single frame mode and frame is changed

    _node = kwargs['node']

    parm = _node.parm('single_frame'+kwargs['script_multiparm_index'])
    node_path = _node.parm('export_node'+kwargs['script_multiparm_index']).eval()
    node = hou.node(node_path)
    try:
        node.parm('single_frame').setExpression(parm.expression())
    except hou.OperationFailed:
        node.parm('single_frame').deleteAllKeyframes()
        node.parm('single_frame').set(parm.eval())
        
def change_multi_frame(kwargs):
    #Callback when in frame range mode and frames are changes
    
    _node = kwargs['node']
    
    #x (start_frame)
    
    parm = _node.parm('multi_frame'+kwargs['script_multiparm_index']+'x')
    node_path = _node.parm('export_node'+kwargs['script_multiparm_index']).eval()
    node = hou.node(node_path)
    try:
        node.parm('multi_frame_x').setExpression(parm.expression())
    except hou.OperationFailed:
        node.parm('multi_frame_x').deleteAllKeyframes()
        node.parm('multi_frame_x').set(parm.eval())
    #y (end_frame)
    
    parm = _node.parm('multi_frame'+kwargs['script_multiparm_index']+'y')
    try:
        node.parm('multi_frame_y').setExpression(parm.expression())
    except hou.OperationFailed:
        node.parm('multi_frame_y').deleteAllKeyframes()
        node.parm('multi_frame_y').set(parm.eval())
        
def render(kwargs,in_background = False):
    #Called when Save to disk is pressed (save to disk in backgroun with the in_backgorund argument)
    
    _node = kwargs['node']
    
    #when saving to disk in background the scene must be saved (to launch the save in background thread)
    #since we modify things before the button is pressed, even if the user saves, the scene is always unsaved
    #and therefore background save cannot be executed, so we check if the scene here is saved
    #if it is the we resave after making our modifications else we leave it unsaved so the user will 
    #get the error message telling them to save before a save to disk in backgound
    is_saved = not hou.hipFile.hasUnsavedChanges()
    
    #Update all the frames in case they were missed to be sure export is made with the correct parameters
    change_frames(kwargs)
    change_single_frame(kwargs)
    change_multi_frame(kwargs)

    node_path = _node.parm('export_node'+kwargs['script_multiparm_index']).eval()
    node = hou.node(node_path)
    
    #press the export nodes buttons directly to execute it's callback too
    if not in_background:
        node.parm('execute').pressButton()
    else:
        #here is where we save if the user had saved
        #the downside is that the actual export node will also do this so the scene will be
        #modified and saved twice which could be long for a large scene
        if is_saved:
            hou.hipFile.save()
        node.parm('executebackground').pressButton()
    
    #Reload to update the files and file sizes from the new imports
    #Doesn't work for save in background unless it was a fast export since of course the export is probably still exporting
    reload(kwargs)


def add_export_to_queue(kwargs):
    _node = kwargs['node']
    _parm = kwargs['parm']

    _node.parm('export_queue_node_'+kwargs['script_multiparm_index']).set(_parm.menuItems()[_parm.eval()])

    _node.parm('export_queue_item_display_'+kwargs['script_multiparm_index']).set(_parm.menuLabels()[_parm.eval()])

    _parm.set(0)

def render_exports_queue(kwargs):
    
    _node = kwargs['node']

    for i in range(_node.parm('export_queue').eval()):
        #This is always the first item since items are deleted from multiparm when they are rendered so the other items move up
        node_path = _node.parm('export_queue_node_1').eval()
        if node_path == '':
            _node.parm('export_queue').removeMultiParmInstance(0)
            continue
        for z in range(_node.parm('exports_list').eval()):
            if node_path == _node.parm('export_node'+str(z+1)).eval():
                _node.parm('execute'+str(z+1)).pressButton()
                break
        #Remove the parm anyways, even if no match was found
        _node.parm('export_queue').removeMultiParmInstance(0)