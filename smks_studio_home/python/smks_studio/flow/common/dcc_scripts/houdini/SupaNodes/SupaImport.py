"""
Script for the SupaImport node in houdini, interactions with the node has callbacks to these functions that update the node.
"""

import os

from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
from smks_studio.flow.burrow.project.asset import MayaLayoutActor, MayaGPUActor
from smks_studio.flow.burrow.project.asset.rig import MayaGPUCacheActor
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct
from smks_studio.flow.burrow.products.maya.baked import CameraBaked, MayaActorAnimBaked

from smks_studio.flow.burrow.project.asset import CameraAsset, PropTask, SetTask, CharTask


import hou 

_TYPES = ['ASSETS','PROPS','CAM','CHARS','OTHER']

def reload(kwargs):
    #Reload all the inputs from kabaret (keeps custom inputs)

    _node = kwargs['node']
    
    #to make sure there is only one instance of SupaImport in the scene
    instances = _node.type().instances()
    if len(instances)>1:
        if instances[0] != _node:
            _node.parm('main_node').set(0)
        else:
            _node.parm('main_node').set(1)
    else:
        _node.parm('main_node').set(1)
    #When main_node toggle is 0, the node will only display an error message and a button to destroy itself and go to the main node
    
    
    existing_input_nodes=[]
    existing_kabaret_inputs = []

    #go through every input, if it's output node was deleted or renamed, remove the input
    #and populate lists for later use
    for _type in _TYPES:
        for i in range(_node.parm(_type+'_imports_list').eval()):
            node_path = _node.parm(_type+'_node_path_'+str(i+1)).eval()
            node = hou.node(node_path)
            #make sure there isn't an input without a node
            if node is None:
                _node.parm(_type+'_imports_list').removeMultiParmInstance(i)
            else:
                existing_input_nodes.append(node.parent())
                if _node.parm(_type+'_is_custom_input_'+str(i+1)).eval() == 0:
                    existing_kabaret_inputs.append((_type,str(i+1)))

    #Cleanup to make sure there aren't any objects that shouldn't be there (dont't have an input in interface)
    for _type in _TYPES:
        node = _node.node(_type)
        for child in node.children():
            if child not in existing_input_nodes:
                child.destroy()


    #Check if we are in an Fx task         
    InFxTask = False
    from smks_studio.flow.common.dcc_scripts.houdini.process.startup import _SESSION
    kc = _SESSION.kabaret_context
    if not kc is None:
        FxWork = kc._work
        if not FxWork is None:
            InFxTask = True
            FxTask = FxWork._task
    
    
    #Warning message when out of pipeline
    if not InFxTask:
        _node.parm('show_no_fx_task_message').set(1)

    else:        
        _node.parm('show_no_fx_task_message').set(0)
        
        #load all inputs from kabaret tasks (except blast) MayaAnimBaked cameras etc...
        #already existing kabaret input ==> do nothing/update ?
        #new kabaret input ==> add it
        #kabaret input that isn't in inputs anymore ==> switch it to custom input
        
        # from smks_studio.flow.burrow.work_files.houdini > __init__.py > HoudiniFxWork > ingest_input()
        inputs = sorted(FxTask.inputs.mapped_items(), key=FxWork.get_input_priority)
        
        
        
        for input in inputs:
        
            category = "OTHER"
            
            name = FxWork.get_name_from_input(input)
            
            if isinstance(input, ProductRefInput):

                input = input.product.get()
                
                asset_from = input.asset_from.get()
                
                if isinstance(asset_from,CameraAsset):
                    category = "CAM"
                elif isinstance(asset_from,PropTask):
                    category = "PROPS"
                elif isinstance(asset_from,SetTask):
                    category = "ASSETS"
                elif isinstance(asset_from,CharTask):
                    category = "CHARS"
                
            # Checking if it is a Gpu Cache
            if type(input) is AssetActorInput:
                actor = input.actor.get_actor()
                if isinstance(actor, MayaGPUCacheActor):
                    input = actor

                elif isinstance(actor, MayaLayoutActor):
                    # Here we get the Gpu Cache and connect it to the its related node imported from actor layout baked
                    #gpu = input.actor.get_actor(MayaGPUCacheActor.type_name())
                    input = actor
                    #alembic_node = utils.import_alembic_archive(gpu.get_direct_read_path(), name=name,
                    #                                            obj_node=self.layout_archive)

                    #actor_layout_node = utils.get_node(name + "_locator")

                    #alembic_node.setInput(0, actor_layout_node)

            file_path = input.get_direct_read_path()
            ext = os.path.splitext(file_path)[-1]
            
            #Check for camera in alembic
            if file_path.split('.')[-1]=='abc':
                import _alembic_hom_extensions as abc
                archive = abc.alembicGetSceneHierarchy(file_path, '')
                flat = flatten(archive)[1::2]
                if 'camera' in flat:
                    category = "CAM"
                abc.alembicClearArchiveCache()
                
                
            #If an existing kabaret input has the same name and file ignore this input (continue)
            input_already_exists = False
            for k_in in existing_kabaret_inputs:
                t = k_in[0]
                i = k_in[1]
                n = _node.parm(t+'_name'+i).eval()
                fp = _node.parm(t+'_file_'+i).eval()
                if name == n and file_path == fp:
                    input_already_exists = True
                    #remove from the list to keep only kabaret inputs that aren't in the inputs anymore
                    existing_kabaret_inputs.remove(k_in)
                    break
            if input_already_exists:
                continue
            
            #add the input 
            add_input(kwargs,category,name,file_path)
        
    #Kabaret inputs in the node that weren't found in Kabaret task are changed to custom inputs
    #If not in FxTask, all kabaret inputs are transformed into custom inputs
    for k_in in existing_kabaret_inputs:
        t = k_in[0]
        i = k_in[1]
        n = _node.parm(t+'_name'+i).eval()
        _node.parm(t+'_is_custom_input_'+i).set(1)
        hou.ui.displayMessage('Input '+n+' was not found in kabaret, it has been changed to a custom input meaning you can delete it if you wish',severity = hou.severityType.Warning, close_choice= 0, title = 'Kabaret input not found')

    reload_viz(kwargs)
    
#Flatten nested tuples for alembic archive : (name,type,(child_name,type,(grandchild_name,type,...),other_child_name,type,(...)))
#https://stackoverflow.com/a/47179851
def flatten(data):
    if isinstance(data, tuple):
        if len(data) == 0:
            return ()
        else:
            return flatten(data[0]) + flatten(data[1:])
    else:
        return (data,)
    

def reload_viz(kwargs):

    _node = kwargs['node']

    #recook the VIZ to display the imported file
    try:
        _node.node('./VIZ/VIZ/CAM_VIZ').cook(force=True)
    #This will fail if the node has an error (ex: file can't be read) but we still want to update the parms
    except hou.OperationFailed:
        pass
        
    #recook the VIZ to display the imported file
    try:
        _node.node('./VIZ/VIZ/VIZ').cook(force=True)
    #This will fail if the node has an error (ex: file can't be read) but we still want to update the parms
    except hou.OperationFailed:
        pass
        
    #Small bug sometimes inputs don't show, issue with the file node
    for type in _TYPES:
        for i in range(_node.parm(type+'_imports_list').eval()):
            node_path = _node.parm(type+'_node_path_'+str(i+1)).eval()
            node = hou.node(node_path[3:]+'_file')
            if not node is None:
                node.cook(force=True)
                node.parm('reload').pressButton()
           
def add_input(kwargs,type,name,file,custom=False):
    #Load in a new input, adds it to interface (multiparm) and inside the node
    _node = kwargs['node']
    
    #Add a new entry in the types multiparm
    input_type_list =  _node.parm(type+'_imports_list')
    input_type_item_count = input_type_list.eval()
    input_type_list.set(input_type_item_count+1)

    #sets the new enty's name in the multiparm
    #_name_ is for collapsible tab name and _name is for inside the tab
    _node.parm(type+'_name_'+str(input_type_item_count+1)).set(name)
    _node.parm(type+'_name'+str(input_type_item_count+1)).set(name)

    #Invisible parm for custom inputs, shows a message and button to be able to remove the input
    #Also useful when reloading the node to find which inputs to keep
    if custom:
        _node.parm(type+'_is_custom_input_'+str(input_type_item_count+1)).set(1)

    file_parm = _node.parm(type+'_file_'+str(input_type_item_count+1))
    file_parm.set(file)
    
    #Camera inputs are different as they need to be loaded through an alembic archive
    if type=='CAM':
        imports_node = _node.node('./'+type)
        abc_archive = imports_node.createNode('alembicarchive',name,force_valid_node_name=True)
        #for scale
        abc_archive.setInput(0,imports_node.indirectInputs()[0])
        abc_archive.parm('fileName').set(file)
        abc_archive.parm('buildSubnet').set(0)
        abc_archive.parm('buildHierarchy').pressButton()
        imports_node.layoutChildren()
        out_node = None
        for node in abc_archive.children():
            if node.type() == hou.nodeType(hou.objNodeTypeCategory(),'cam'):
                #Not using name but parents name to make sure it's a legal name
                node.setName('IN_'+abc_archive.name())
                out_node = node
        
        #If the alembic archive doesn't have a camera node
        if out_node is None:
            hou.ui.displayMessage('Error with camera input, no camera found in alembic, adding default camera',title='Error',severity=hou.severityType.Warning)
            DefaultCam = abc_archive.createNode('cam','DefaultCamera')
            abc_archive.layoutChildren()
            out_node = DefaultCam

        reload_viz(kwargs)
        
        #set the node path parm
        _node.parm(type+'_node_path_'+str(input_type_item_count+1)).set(out_node.path())
            
        #update the info section parm (only file size for a camera)
        file_size = str(round(os.stat(file).st_size/(1024*1024),2))
        _node.parm(type+'_info_file_size_'+str(input_type_item_count+1)).set(file_size+' MB')

        #Show only the folder of the newly added input, only for a custom input
        if custom:
            #close all collapsible folders
            close_all_folders(kwargs)
            #open collapsible folders
            _node.parm(type+'_imports').set(1)
            _node.parm(type+'_show_'+str(input_type_item_count+1)).set(1)
            
        return
        
        
        
    #Create the nodes to actually load the input
    imports_node = _node.node('./'+type)
    geo_node = imports_node.createNode('subnet',name,force_valid_node_name=True)
    imports_node.layoutChildren()
    #we need alembic or usd import to load animated files correctly (File node doesn't work)
    
    ext = file.split('.')[-1]
    
    if ext == 'abc':
        file_node = geo_node.createNode('alembic',name+'_file',force_valid_node_name=True)
        file_node.parm('fileName').set(file)
    elif ext == 'usd':
        file_node = geo_node.createNode('usdimport',name+'_file',force_valid_node_name=True)
        file_node.parm('filepath1').set(file)
    else:
        file_node = geo_node.createNode('file',name+'_file',force_valid_node_name=True)
        file_node.parm('file').set(file)

    convert_node = geo_node.createNode('convert','convert_to_geo',force_valid_node_name=True)
    convert_node.setGenericFlag(hou.nodeFlag.DisplayComment,True)
    convert_node.setComment('You can add your own nodes like this one to modify the import, the IN_... is what will be loaded by SupaLoadImport and VIZ_... is what will be shown by this node')
    convert_node.setInput(0,file_node)
    #convert to geo is off by deafault
    convert_node.bypass(1)
    #viz to hide the node
    switch_node = geo_node.createNode('switch','hide',force_valid_node_name=True)
    null_node = geo_node.createNode('null','null',force_valid_node_name=True)
    switch_node.setInput(0,convert_node)
    switch_node.setInput(1,null_node)
    out_node = geo_node.createNode('null','IN_'+name,force_valid_node_name=True)
    out_node.setInput(0,convert_node)
    viz_node = geo_node.createNode('null','VIZ_'+name,force_valid_node_name=True)
    viz_node.setInput(0,switch_node)
    geo_node.layoutChildren()
    
    
    reload_viz(kwargs)
        
    #set the node path parm
    _node.parm(type+'_node_path_'+str(input_type_item_count+1)).set(out_node.path())
        
    #update the info section parm (file size, point amount, and prim amount)
    update_input_info(kwargs,file,out_node,type,input_type_item_count+1)
    
    #Show only the folder of the newly added input, only for a custom input
    if custom:
        #close all collapsible folders
        close_all_folders(kwargs)
        #open collapsible folders
        _node.parm(type+'_imports').set(1)
        _node.parm(type+'_show_'+str(input_type_item_count+1)).set(1)
    
def change_convert_geo(kwargs):
    #Convert geo toggle callback to bypass the convert node
    
    _node = kwargs['node']
    #this function should only be called through a 'convert_geo' toggles callback so we can
    #use it's parameter to determine it's type and multiparm index 
    _parm = kwargs['parm']

    #find the inputs main node from the parm
    out_node = hou.node(_node.parm(_parm.name().replace('convert_to_geo','node_path')).eval())
    #update the main nodes input (the convert node)
    out_node.inputs()[0].bypass(1-_parm.eval())
    
    #Update the info point and prim count
    geo = out_node.geometry()
    points = len(geo.points())
    prims = len(geo.prims())
    packed =''
    if geo.containsPrimType(hou.primType.PackedGeometry) or geo.containsPrimType(hou.primType.PackedPrim):
        packed = ' (Packed geo)' 
    
    _node.parm(_parm.name().replace('convert_to_geo','info_points')).set(str(points)+packed)
    _node.parm(_parm.name().replace('convert_to_geo','info_prims')).set(str(prims)+packed)
    
def toggle_show_input(kwargs):
    #Hide an input only called from show_node toggle callback
    
    _node = kwargs['node']
    _parm = kwargs['parm']
    
    #if this input is a CAM then hiding it is different
    if _parm.name().split('_')[0] == "CAM":
        cam_node = hou.node(_node.parm(_parm.name().replace('show_node','node_path')).eval())
        cam_node.parm('iconscale').set(_parm.eval())
        reload_viz(kwargs)
        return
        
    #change the switch to hide or show
    out_node = hou.node(_node.parm(_parm.name().replace('show_node','node_path')).eval())
    hide_node = out_node.node('../hide')
    hide_node.parm('input').set(1-_parm.eval())
    
    reload_viz(kwargs)
    

def update_input_info(kwargs,file,out_node,type,multiparm_index):
    #Updates the info section on an input
    
    _node = kwargs['node']
    
    #file size
    if os.path.isfile(file):
        file_size = str(round(os.stat(file).st_size/(1024*1024),2))
        _node.parm(type+'_info_file_size_'+str(multiparm_index)).set(file_size+' MB')
    #if it's a file sequence
    else:
        _node.parm(type+'_info_file_size_'+str(multiparm_index)).set('Unknown')
    
    #point and prim count
    geo = out_node.geometry()
    if geo is None:
        _node.parm(type+'_info_points_'+str(multiparm_index)).set('error')
        _node.parm(type+'_info_prims_'+str(multiparm_index)).set('error')
        return
    points = len(geo.points())
    prims = len(geo.prims())
    packed =''
    if geo.containsPrimType(hou.primType.PackedGeometry) or geo.containsPrimType(hou.primType.PackedPrim):
        packed = ' (Packed geo)' 
        
    _node.parm(type+'_info_points_'+str(multiparm_index)).set(str(points)+packed)
    _node.parm(type+'_info_prims_'+str(multiparm_index)).set(str(prims)+packed)
    
def close_all_folders(kwargs):
    #checks every multiparm list and closes folders
    
    _node = kwargs['node']
    
    for type in _TYPES:
        for i in range(_node.parm(type+'_imports_list').eval()):
            subFolder = _node.parm(type+'_show_'+str(i+1)).set(0)
        main_folder = _node.parm(type+'_imports') 
        main_folder.set(0)
        
def add_custom_input(kwargs):
    #Add a custom input
    
    _node = kwargs['node']
    
    #Custom input name and file from input fields
    file_parm = _node.parm('custom_input_file')
    name_parm = _node.parm('custom_input_name')
    name = name_parm.evalAsString()
    if name == '':
        name = 'Unnamed'
    
    if '$F' in file_parm.unexpandedString():
        #If file has $F, it is a file sequence we want to expand the string but keep the $F
        file = file_parm.unexpandedString().replace('$F','§§')
        file = hou.expandString(file).replace('§§','$F')
    else:
        file = file_parm.evalAsString()

    
    file_parm.set('')
    #Check if file is legit, else display error
    if '$F' in file:
        if len([f for f in os.listdir(os.path.dirname(file)) if os.path.basename(file).split('$F')[0] in f])<1:
            hou.ui.displayMessage('Invalid file',severity=hou.severityType.Error,title='Error')
            return 
    else:
        if not os.path.isfile(file):
            hou.ui.displayMessage('Invalid file',severity=hou.severityType.Error,title='Error')
            return
        
    name_parm.set('')
    #get input type defined by the user from the menu
    input_type = _node.parm('custom_input_type').menuItems()[_node.parm('custom_input_type').eval()]
    
    abcHasCam = False
    #Check for camera in alembic
    if file.split('.')[-1]=='abc':
        import _alembic_hom_extensions as abc
        archive = abc.alembicGetSceneHierarchy(file, '')
        flat = flatten(archive)[1::2]
        if 'camera' in flat:
            abcHasCam = True
        abc.alembicClearArchiveCache()

    if abcHasCam and input_type != 'CAM':
        choice = hou.ui.displayCustomConfirmation('It seems that the input file alembic contains a camera, are you sure you want to import it as a '+input_type+' .',buttons=('Import as '+input_type,'Import as CAM'),default_choice = 1,close_choice=0,title = 'Is this a camera ?',suppress=  hou.confirmType.InactiveSnapMode)
        if choice == 1:
            input_type='CAM'
    
    
    
    add_input(kwargs,input_type,name,file,custom=True)
    
def delete_custom_input(kwargs):
    #Remove a custom input    

    _node = kwargs['node']
    _parm = kwargs['parm']

    type = _parm.name().split('_')[0]
    
    #Deleting nodes might fail if it's already been deleted by hand
    try:
        node_path = _node.parm(_parm.name().replace('delete_custom_input','node_path')).eval()
        hou.node(node_path).node('../').destroy()
    except:
        pass
        
    
    _node.parm(type+'_imports_list').removeMultiParmInstance(int(kwargs['script_multiparm_index'])-1)
        
def copy_input_path(kwargs):
    #called from copy path button
    
    _node = kwargs['node']
    _parm  = kwargs['parm']
    
    text = _node.parm(_parm.name().replace('copy_path','file')).evalAsString()
    hou.ui.copyTextToClipboard(text)
    

def go_to_main_node(kwargs):
    #Go to the main node and destroy this one, button showed when this is not the first instance of SupaImport
    
    _node= kwargs['node']
    
    type = _node.type()
    main_node = type.instances()[0]
    go_to(main_node)
    _node.destroy()
    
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

    _node = kwargs['node']
    _parm = kwargs['parm']

    path = _node.parm(_parm.name().replace('go_to_node','node_path')).eval()
    node = hou.node(path)
    go_to(node)



def copy_node_path(kwargs):
    
    _node = kwargs['node']
    _parm = kwargs['parm']

    path = _node.parm(_parm.name().replace('copy_node_path','node_path_')).eval()
    hou.ui.copyTextToClipboard(path)
    
def look_through_cam(kwargs):
    
    _node = kwargs['node']
    _parm = kwargs['parm']
    
    camera_node = hou.node(_node.parm(_parm.name().replace('look_through','node_path')).eval())
    viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
    viewport = viewer.curViewport()
    viewport.setCamera(camera_node)
       
def reset_visibility(kwargs):

    _node = kwargs['node']
    
    isolated = not  _node.parm('isolated_node').eval()==''
    isolated_node = _node.parm('isolated_node').eval()
        
    for type in _TYPES:
        show_type = _node.parm(type+'_show').eval()
        for i in range(_node.parm(type+'_imports_list').eval()):
            show_input = _node.parm(type+'_show_node_'+str(i+1)).eval()
            input_node_path = _node.parm(type+'_node_path_'+str(i+1)).eval()
            if isolated:
                if input_node_path == isolated_node:
                    show(type,input_node_path)
                else:
                    hide(type,input_node_path)
            else:
                if show_type:
                    if show_input:
                        show(type,input_node_path)
                    else:
                        hide(type,input_node_path)
                else:
                    hide(type,input_node_path)
                    
    reload_viz(kwargs)
                    
def show(type,node):
    if type == 'CAM':
        hou.node(node).parm('iconscale').set(1)
    else:
        hou.node(node).node('../hide').parm('input').set(0)
        
def hide(type,node):
    if type == 'CAM':
        hou.node(node).parm('iconscale').set(0)
    else:
        hou.node(node).node('../hide').parm('input').set(1)
 

def remove_all_isolate_toggles(kwargs,exception = None):
    
    _node = kwargs['node']
    
    for type in _TYPES:
        for i in range(_node.parm(type+'_imports_list').eval()):
            parm = _node.parm(type+'_isolate_node_'+str(i+1))
            if not parm == exception:
                parm.set(0)

def isolate_input(kwargs):
    #For visibility : Isolate>Show type>show input
    
    _node = kwargs['node']
    _parm = kwargs['parm']
    
    if _parm.eval() == 0:
        _node.parm('isolated_node').set('')
        _node.parm('isolated_item').set('')
        reset_visibility(kwargs)
        return
    
    _node.parm('isolated_node').set(_node.parm(_parm.name().replace('isolate_node','node_path')).eval())
    _node.parm('isolated_item').set(_parm.name().split('_')[0]+' > '+_node.parm(_parm.name().replace('isolate_node','name')).eval())
    
    #Remove all other isolate toggles
    remove_all_isolate_toggles(kwargs,exception = _parm)
    
    reset_visibility(kwargs)

    
def remove_isolation(kwargs):
    
    _node = kwargs['node']
    
    remove_all_isolate_toggles(kwargs)

    _node.parm('isolated_node').set('')
    _node.parm('isolated_item').set('')
    reset_visibility(kwargs)
    
    
def load_whole_type_to_geo(kwargs):

    _node = kwargs['node']
    _parm = kwargs['parm']
    
    type = _parm.name().split('_')[0]

    new_geo = hou.node('/obj').createNode('geo','',force_valid_node_name=True)
    new_geo.moveToGoodPosition(move_unconnected = False)
    loader = new_geo.createNode('SupaLoadImport::1.0','Load_all_'+type,force_valid_node_name=True)
            
    items_to_load = [type+'_'+str(i+1) for i in range(_node.parm(type+'_imports_list').eval())]
    
    loader.type().hdaModule().load_config(loader,items_to_load)
    
    go_to(loader)
    
def load_input_to_geo(kwargs):

    _node = kwargs['node']
    _parm = kwargs['parm']
    
    type = _parm.name().split('_')[0]
    index = kwargs['script_multiparm_index']
    
    input_name = _node.parm(_parm.name().replace('new_geo','name')).eval()
    new_geo = hou.node('/obj').createNode('geo','',force_valid_node_name=True)
    new_geo.moveToGoodPosition(move_unconnected = False)
    loader = new_geo.createNode('SupaLoadImport::1.0','Load_'+input_name,force_valid_node_name=True)

    loader.type().hdaModule().load_config(loader,[type+'_'+index])
    
    go_to(loader)
