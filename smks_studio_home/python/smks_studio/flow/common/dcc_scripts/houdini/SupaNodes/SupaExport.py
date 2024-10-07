import os
import hou

def update_file_extension(kwargs):
    #Update the file extension message after the name (ex: .abc)

    _node = kwargs['node']

    #If update type is vdb and we are doing multiple frames also add $F4 before extension to be sure to export one file per frame
    file_per_frame = ''
    if _node.parm('export_frames').eval()==1 and _node.parm('export_type').eval()==2:
        #\$F4 otherwise it is expanded to the actual frame number (ex: 0001.vdb instead of .$F4.vdb)
        file_per_frame = '.\$F4'
        
    _node.parm('file_extension').set(file_per_frame + _node.parm('export_type').menuItems()[_node.parm('export_type').eval()])

def vdb_resample_update_name(kwargs):
    #When vdb's menu item is selected, add it to the name field

    _node = kwargs['node']
    _parm = kwargs['parm']
    
    id = kwargs['script_multiparm_index']
    _node.parm('vdb_to_resample_name'+str(id)).deleteAllKeyframes()
    _node.parm('vdb_to_resample_name'+str(id)).set(_parm.menuItems()[_parm.eval()])
    _parm.deleteAllKeyframes()
    #Reset to 0 (an unused menuItem) otherwise it's a toggle menu so selecting the same vdb in another field woudln't work it would unselect the item from the menu
    _parm.set(0)
    
def attrib_convert_update_name(kwargs):
    #When an attrib is selected from the attrib menu update the field next to it
    
    _node = kwargs['node']
    _parm = kwargs['parm']
    
    id = kwargs['script_multiparm_index']
    _node.parm('attrib_to_arnold_name_'+str(id)).deleteAllKeyframes()
    _node.parm('attrib_to_arnold_name_'+str(id)).set(_parm.menuItems()[_parm.eval()])
    _parm.deleteAllKeyframes()
    _parm.set(0)
    
def update_export_path(kwargs):
    #Update the final export path a string that is always to disabled so it can't be edited by the user
    #Called through different callbacks, example changing the name field will update the path
    
    _node = kwargs['node']
    
    #Get name file extension and $F4 if we want a file per frame (vdb frame range export)
    export_name = _node.parm('export_name').evalAsString()
    file_extension = _node.parm('export_type').menuItems()[_node.parm('export_type').eval()]

    #Check if we are in an Fx task         
    InFxTask = False
    from smks_studio.flow.common.dcc_scripts.houdini.process.startup import _SESSION
    kc = _SESSION.kabaret_context
    if not kc is None:
        FxWork = kc._work
        if not FxWork is None:
            InFxTask = True
            FxTask = FxWork._task
    
    base_name = ''
            
    #out of pipeline case (example launched from App Launcher)
    if not InFxTask:
        fx_task_message = 'No Fx Task found'
        #If user specified a custom dir and it is valid, use this directory for exports
        if os.path.isdir(_node.parm('custom_dir').eval()) and _node.parm('use_custom_dir').eval():
            path = _node.parm('custom_dir').eval() + '/'
        else:
            #If no custom dir then use this default path for exports
            DefaultPath = os.getenv('USERPROFILE')+'/NoProject/OUTPUTS/'
            path = DefaultPath
    else:
        base_name = FxTask.get_default_product_name() + '_'
        fx_task_message = 'Fx Task found'
        #If user specified a custom dir and it is valid, use this directory for exports
        if os.path.isdir(_node.parm('custom_dir').eval()) and _node.parm('use_custom_dir').eval():
            path = _node.parm('custom_dir').eval() + '/'
        else:
            outputs = FxTask.outputs
            path = os.path.join(outputs.path_dirname(),outputs.path_basename()) + '/'
            
    file_per_frame = ''
    pre_folder = ''
    
    if file_extension=='.vdb' and _node.parm('export_frames').eval()==1:
        file_per_frame='.$F4'
        pre_folder =base_name+_node.parm('export_name').eval()+'_VDB_sequence/'
        base_name = ''

    #Set export path and messsage
    #variables can be empty example no pre_folder when not a vdb sequence
    #or no base_name if not in a kabaret task
    #path : base output folder, pre_folder: folder for vdb_sequences, base_name : base name for kabaret outputs, export_name : export name, file_per_frame: $F4 for vdb seuquence, file_extension : file extension
    _node.parm('export_path').set(path+pre_folder+base_name+export_name+file_per_frame+file_extension)
    _node.parm('in_fx_task').set(fx_task_message+', exporting to '+path)
            
    #check if a file already exists at the new path and if so display overwrite warning
    check_existing_file(kwargs)
    
def export_name_change(kwargs):

    _parm = kwargs['parm']
    
    #make sure name doesn't contain illegal characters since it will be used in export path
    if any(c in '!"#$%&()*+,-/:;<=>?@[\]^`{|}~ '+"'" for c in _parm.evalAsString()) or _parm.evalAsString() == '':
        _parm.deleteAllKeyframes()
        _parm.set('invalid_export_name')
        
    #update export path when name is changed/updated
    update_export_path(kwargs)
    
    
def export_type_change(kwargs):
    update_file_extension(kwargs)
    update_export_path(kwargs)
    
def change_frames(kwargs):
    #This can change path and extension if we are in vdb and go from single frame to multi then we need to add $F4
    update_export_path(kwargs)
    update_file_extension(kwargs)


def export(kwargs,in_background=False):
    #Save to disk or save to disk in background is pressed
    
    _node = kwargs['node']

    #when saving to disk in background the scene must be saved (to launch the save in background thread)
    #since we modify things before the button is pressed, even if the user saves, the scene is always unsaved
    #and therefore background save cannot be executed, so we check if the scene here is saved
    #if it is the we resave after making our modifications else we leave it unsaved so the user will 
    #get the error message telling them to save before a save to disk in backgound
    is_saved = not hou.hipFile.hasUnsavedChanges()
    
    
    export_type = _node.parm('export_type').eval()
    
    #Get the export node depending on export type
    if export_type==0:
        node = _node.node('ABC_EXPORT')
    elif export_type==1:
        node = _node.node('USD_NET/USD_EXPORT')
    elif export_type==2:
        node = _node.node('VDB_EXPORT')
        
    #These don't reference parameters and are modified like this since ROP nodes used for export
    #don't evaluate frames in the same way so if a parm in this node was $F and evaluated to 45
    #the Rop node would reference $F but eval it as 1 and export the wrong frame
    if _node.parm('export_frames').eval() == 0:
        #for single frame export set start and end to the same frame
        node.parm('f1').set(_node.parm('single_frame').eval())
        node.parm('f2').set(_node.parm('single_frame').eval())
    elif _node.parm('export_frames').eval() == 1:
        node.parm('f1').set(_node.parm('multi_frame_x').eval())
        node.parm('f2').set(_node.parm('multi_frame_y').eval())
        
    #Check if we are in an Fx task         
    InFxTask = False
    from smks_studio.flow.common.dcc_scripts.houdini.process.startup import _SESSION
    kc = _SESSION.kabaret_context
    if not kc is None:
        FxWork = kc._work
        if not FxWork is None:
            InFxTask = True
            FxTask = FxWork._task
    
    if InFxTask and _node.parm('use_custom_dir').eval()==0:
        #if in a task and not using a custom dir then add the output to task
        FxTask.outputs.path_ensure_exists()
        
        add_output_to_task(FxTask,_node)

    exec_parm = 'execute'
    if in_background:
        exec_parm += 'background'
        #this is were we resave if the user had also saved
        if is_saved:
            hou.hipFile.save()

    node.parm(exec_parm).pressButton()
        
    #Update if the file was found since it was just added
    #Won't work in background since file is still being exported (unless it was a very fast export)
    check_existing_file(kwargs)
    
def add_output_to_task(FxTask,_node):
    name = FxTask.get_default_product_name() + '_' + _node.parm('export_name').eval()
    if _node.parm('export_type').eval() == 2 and _node.parm('export_frames').eval() == 1:
        name = FxTask.get_default_product_name() + '_' + _node.parm('export_name').eval() + '_VDB_sequence'

    if _node.parm('export_type').eval()==0:
        from smks_studio.flow.burrow.products.houdini.export import HoudiniAlembicExport
        obj_type = HoudiniAlembicExport
    elif _node.parm('export_type').eval()==1:
        from smks_studio.flow.burrow.products.houdini.export import HoudiniUSDExport
        obj_type = HoudiniUSDExport 
    elif _node.parm('export_type').eval()==2:
        if _node.parm('export_frames').eval()==1:
            from smks_studio.flow.burrow.products.houdini.export import HoudiniVDBSequenceExport
            obj_type = HoudiniVDBSequenceExport
        elif _node.parm('export_frames').eval() == 0:
            from smks_studio.flow.burrow.products.houdini.export import HoudiniVDBExport
            obj_type = HoudiniVDBExport
        
    #Only create output if it doesn't already exist
    output = get_output_from_name(FxTask, name)
    if output is None:    
        output = FxTask.outputs.direct_add_product(name, obj_type)

    return output.file_path()

def get_output_from_name(FxTask, name):
    for item in FxTask.outputs.mapped_items():
        if item.name() == name:
            return item
    return None
    
def remove_output_from_task(FxTask,_node):
    #Removes the output from task and returns list of files to delete
    if _node.parm('export_type').eval() == 2 and _node.parm('export_frames').eval()==1:
        name = FxTask.get_default_product_name() + '_' + _node.parm('export_name').eval() + '_VDB_sequence'
        output = get_output_from_name(FxTask, name)
        if output is None:
            return []
        folder = output.file_path()
        FxTask.outputs.remove(output.name())
        files = []
        if os.path.isdir(folder):
            for file in os.listdir(folder):
                if file[:-9] == _node.parm('export_name').eval() and int(file[-8:-4]) >= _node.parm('multi_frame_x').eval() and int(file[-8:-4]) <= _node.parm('multi_frame_y').eval():
                    files.append(os.path.join(folder, file))
            files.append(folder)
            return files
        return []

    else:
        base_name = FxTask.get_default_product_name() + '_'
        name = base_name + _node.parm('export_name').eval()
        output = get_output_from_name(FxTask,name)
        if output is None:
            return []
        file = output.file_path()
        FxTask.outputs.remove(output.name())
        return [file]

def check_existing_file(kwargs):
    #Check if the file we are exporting to already exists, if so a little warning is added with the file size
    
    _node = kwargs['node']
    
    #if file path has $F4 we are in a vdb multi frame so we replace it with the first frame of the sequence
    file_path = _node.parm('export_path').unexpandedString().replace('$F4',str(_node.parm('multi_frame_x').eval()).zfill(4))
    file_path = hou.expandString(file_path)
    if os.path.exists(file_path):
        _node.parm('hide_warning').set(0)
        _node.parm('warningMessage1').set(">  "+file_path+"  <")
        _node.parm('warningMessage2').set("File already exists, exporting will overwrite this file")
        _node.parm('warningMessage3').set("file size : "+str(round(os.stat(file_path).st_size/(1024*1024),2))+' MB') 
    else:
        _node.parm('hide_warning').set(1)
        
        
def reload(kwargs):
    #Here reload is only for when the node is created it makes the name the parent node name (ex: geo1)
    #And updates the export path
    
    _node = kwargs['node']
    
    if _node.parm('export_name').eval()=="":
        _node.parm('export_name').deleteAllKeyframes()
        _node.parm('export_name').set(kwargs['node'].parent().name())

    update_export_path(kwargs)
    
def reload_attribs(kwargs):
    #Reloads the geo's attributes displayed in the cleanup>clean attributes section

    _node = kwargs['node']
    
    #Input geo's attributes
    geo = _node.node('IN').geometry()
    #Get only the attribute labels
    attribs = geo.generateAttribMenu()[0::2]
    _node.parm('base_attribs').set('     '.join(attribs))
    
    #After cleanup geo's attributes (cleaned)
    geo = _node.node('CLEANED_ATTRIBS').geometry()
    #Get only the attribute labels
    attribs = geo.generateAttribMenu()[0::2]
    _node.parm('cleaned_attribs').set('     '.join(attribs))
    
def reload_vdbs(kwargs):
    #Reload the Vdb's in input to clean Vdb fields
    
    _node = kwargs['node']
    
    geo = _node.node('IN').geometry()
    vdbs = []
    
    #Check each prim for vdb prims
    for prim in geo.iterPrims():
        if prim.type() != hou.primType.VDB:
            continue
        name = prim.attribValue('name')
        vdbs.append(name)
    _node.parm('base_vdbs').set('     '.join(vdbs))
    
    #Same for geo after being cleaned (remaining Vdbs)
    geo = _node.node('CLEANED_VDBS').geometry()
    vdbs = []
    for prim in geo.iterPrims():
        if prim.type() != hou.primType.VDB:
            continue
        name = prim.attribValue('name')
        vdbs.append(name)
    _node.parm('cleaned_vdbs').set('     '.join(vdbs))
    

def camera_frustum_check(kwargs):
    #Callback when camera object for camera frustum is changes, check if it's a valid camera
    
    _node = kwargs['node']
    _parm = kwargs['parm']
    
    #node() will fail if the field isn't a valid node
    try:
        node = _node.node(_parm.eval())
        #Not a valid camera node
        if node.type()!=hou.nodeType(hou.objNodeTypeCategory(),'cam'):
            _parm.deleteAllKeyframes()
            _parm.set('not a camera object')
            _node.parm('cam_for_frustum_link').set('')
            return
        #an invisible parameter is used when the path is valid
        _node.parm('cam_for_frustum_link').set(_parm.eval())
    except:
        _parm.deleteAllKeyframes()
        _parm.set('not a node')
        _node.parm('cam_for_frustum_link').set('')
        return
    
def copy_path(kwargs):
    #copy output path

    _node = kwargs['node']

    text = _node.parm('export_path').unexpandedString()
    #if path contains $F4 we use the first frame of the sequence
    text = text.replace('$F4',str(_node.parm('multi_frame_x').eval()).zfill(4))
    text = hou.expandString(text)
    hou.ui.copyTextToClipboard(text)

def open_folder(kwargs):
    #Open outputs folder
    
    _node = kwargs['node']
    
    dir = '/'.join(_node.parm('export_path').evalAsString().replace('\\','/').split('/')[:-1])+'/'
    dir = os.path.realpath(dir)
    #opens folder
    os.startfile(dir)

def delete_output(kwargs):
    #Delete an outputs files

    _node = kwargs['node']
    
    #Display confirmation
    if not hou.ui.displayMessage("Are you sure you want to delete this output : "+_node.parm('export_name').eval()+" ?",buttons=('Delete','Cancel'),severity = hou.severityType.Warning, default_choice = 1,close_choice = 1,title = 'Delete Output')==0:
        return
        
    #Check if we are in an Fx task         
    InFxTask = False
    from smks_studio.flow.common.dcc_scripts.houdini.process.startup import _SESSION
    kc = _SESSION.kabaret_context
    if not kc is None:
        FxWork = kc._work
        if not FxWork is None:
            InFxTask = True
            FxTask = FxWork._task
            
    if InFxTask and _node.parm('use_custom_dir').eval()==0:
        #if in a task and not using a custom dir then remove the output from task
        files = remove_output_from_task(FxTask , _node)
        for file in files:
            if os.path.exists(file) and file[-4:] in ['.usd','.vdb','.abc'] and _node.parm('export_name').eval() in file:
                os.remove(file)
        if len(files)>1:
            #Remove the folder (last item of paths if output was a vdb sequence)
            os.rmdir(files[-1])
            
        if len(files) != 0:
            check_existing_file(kwargs)
            return
        
    path = _node.parm('export_path').unexpandedString()
    #File list for each frame
    if '$F4.vdb' in path:
        files = []
        dir = '/'.join(_node.parm('export_path').evalAsString().split('/')[:-1])+'/'
        realDir = os.path.realpath(dir)
        for file in os.listdir(realDir):
            if dir + file[:-8] == path.replace('$F4.vdb','') and int(file[-8:-4]) >= _node.parm('multi_frame_x').eval() and int(file[-8:-4]) <= _node.parm('multi_frame_y').eval():
                files.append(dir + file)
                
    #Or single file
    else:
        files = [hou.expandString(path)]

    for file in files:
        #double check we are deleting the right thing
        if os.path.exists(file) and file[-4:] in ['.usd','.vdb','.abc'] and _node.parm('export_name').eval() in file:
            os.remove(file)
            
                
    #Update the file already exists message (normally it should be removed if files were deleted)
    check_existing_file(kwargs)

def unlock_hda(kwargs):
    #Unlockd the hda, could be useful if the user wants to change something inside the node,
    #the actual export nodes are already edditable by default
    kwargs['node'].allowEditingOfContents()

    
    