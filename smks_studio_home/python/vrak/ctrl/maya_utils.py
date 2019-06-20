'''




'''

raise Exception('OBSOLETE MODULE '+__name__)

from slop.app.input import FormInput

from . import scenes
#from ..entities.vrak_entities import MayaShapesOverride, DirectionalLight

_last_render_eid = None

def get_maya_cmds():
    try:
        import maya.cmds
    except ImportError:
        import traceback
        traceback.print_exc()
        raise Exception('You must be in Maya to use this.')
    
    return maya.cmds

def get_maya_mel():
    try:
        import maya.mel
    except ImportError:
        import traceback
        traceback.print_exc()
        raise Exception('You must be in Maya to use this.')
    
    return maya.mel

#def import_selected(slop, inputs=None):
#    cmds = get_maya_cmds()
#    
#    if inputs is None:
#        inputs = FormInput('Import Selected')
#        inputs.add_field('Group Opinions', 'bool', True)
#        inputs.add_field('Group Name', 'string')
#        inputs.add_field('Import Shapes', 'bool', True)
#        inputs.add_field('Shapes Root', 'string', '_OBJS_')
#        inputs.add_field('Import Lights', 'bool', True)
#        inputs.add_field('Lights Root', 'string', '_LIGHTS_')
#        inputs.add_field('Import Cameras', 'bool', True)
#        inputs.add_field('Cameras Root', 'string', '_CAMS_')
#        inputs.add_button('Ok', 1)
#        inputs.add_button('Cancel', 0)
#        return inputs
#    
#    if not inputs.result:
#        return
#    
#    group_opinions = inputs.get_value('Group Opinions') and True or False
#    opinion_group = inputs.get_value('Group Name') or '' 
#    
#    selected = cmds.ls(sl=True, long=True)
#    nb = len(selected)
#    if not nb:
#        inputs = FormInput('Import Selected')
#        inputs.add_text('Nothing is selected in maya :/')
#        inputs.add_button('Ok', 0)
#        
#
#    do_shapes = inputs.get_value('Import Shapes') and True or False
#    shapes_root = inputs.get_value('Shapes Root')
#    do_lights = inputs.get_value('Import Lights') and True or False
#    lights_root = inputs.get_value('Lights Root')
#    do_cameras = inputs.get_value('Import Cameras') and True or False
#    cameras_root = inputs.get_value('Cameras Root')
#    
#    stage = slop.ctrl().session().stage()
#    if group_opinions:
#        root = stage.add_group(opinion_group)
#    else:
#        root = stage
#        
#    for path in selected:
#        if do_shapes:
#            children = cmds.listRelatives(
#                path, allDescendents=True, noIntermediate=True, 
#                fullPath=True, type='shape'
#            ) 
#            for child in children or []:
#                shape_path = child.strip('|').split('|')
#                item_path = '/'.join([shapes_root]+shape_path)
#                root.set_kind(item_path, MayaShapesOverride.get_kind_and_type()[0])
#                root.set(item_path, dag_path=child)
#                continue
#
#        if do_lights:
#            children = cmds.listRelatives(
#                path, allDescendents=True, noIntermediate=True, 
#                fullPath=True, type='light'
#            ) 
#            for child in children or []:
#                light_path = child.strip('|').split('|')
#                item_path = '/'.join([lights_root]+light_path)
#                root.set_kind(item_path, DirectionalLight.get_kind_and_type()[0])
#                root.set(item_path, dag_path=child)
#                continue
#        
#        if do_cameras:
#            children = cmds.listRelatives(
#                path, allDescendents=True, noIntermediate=True, 
#                fullPath=True, type='camera'
#            ) 
#            for child in children or []:
#                camera_path = child.strip('|').split('|')
#                item_path = '/'.join([cameras_root]+camera_path)
#                root.set_kind(item_path, DirectionalLight.get_kind_and_type()[0])
#                root.set(item_path, dag_path=child)
#                continue
        

#def setup_render(slop, inputs=None):
#    cmds = get_maya_cmds()
#    
#    if inputs is None:
#        # Check it's needed:
#        renderer = cmds.getAttr('defaultRenderGlobals.ren')
#        if renderer == 'vray':
#            names = cmds.ls(type='VRaySettingsNode')
#            if names:
#                if cmds.getAttr(names[0]+'.postTranslatePython').strip() == (
#                    'import vrak.ctrl.maya; vrak.ctrl.maya.postTranslatePython()'
#                ):
#                    inputs = FormInput('Setup VRAK Render')
#                    inputs.add_text('VRAK Render Already Active')
#                    inputs.add_button('Ok', 0)
#                    return inputs
#        # Needed, let's confirm
#        inputs = FormInput('Setup VRAK Render')
#        inputs.add_text('This will modify your render settings, continue?')
#        inputs.add_button('Ok', 1)
#        inputs.add_button('Cancel', 0)
#        return inputs
#    
#    if not inputs.result:
#        # Canceled 
#        return
#    
#    try:
#        cmds.setAttr('defaultRenderGlobals.ren', 'vray', type='string')
#    except:
#        inputs = FormInput('Setup Vrak Render')
#        inputs.add_text('Could not select VRay Renderer.\n\nPlease ensure the "vrayformaya" plugin is loaded.')
#        inputs.add_button('Cancel', 0)
#        return inputs
#
#    vray_settings_nodes = cmds.ls(type='VRaySettingsNode')
#    if vray_settings_nodes:
#        name = vray_settings_nodes[0]
#    else:
#        name = cmds.createNode('VRaySettingsNode', name='vraySettings')
#        
#    cmds.setAttr(
#        name+'.postTranslatePython', 
#        'import vrak.ctrl.maya_utils; vrak.ctrl.maya_utils.postTranslatePython()', 
#        type='string'
#    )
#    # Update ui can be done in mel: scrollField -edit -text "blabla" vrayPostTranslatePythonCallbackControl;
#    # or in python:
#    #if control( "vrayPostTranslatePythonCallbackControl", query=True, ex = True):
#    #    scrollField("vrayPostTranslatePythonCallbackControl", edit = True, text = toAdd)
 
def show_render_window(slop, inputs=None):
    mel = get_maya_mel()
    mel.eval('RenderViewWindow')
    
def render(slop, inputs=None):
    global _last_render_eid
    
    if not inputs:
        inputs = FormInput('Render')
        scene = scenes.current()
        if scene is None:
            inputs.add_text('No scene found :/')
            inputs.add_button('Ok', 0)
            return inputs
        renders = scene.get_render_eids()
        inputs.add_field('Select Render', 'select_one', renders)
        if _last_render_eid:
            inputs.add_button('Use Last One (%r)'%(_last_render_eid,), 1)
        inputs.add_button('Render Selected', 2)
        inputs.add_button('Cancel', 0)
        return inputs
        
    elif not inputs.result:
        return
    
    if inputs.result == 2:
        render_eid = inputs.get_value('Select Render')
        render = scenes.current().get_entity(render_eid)
    
        try:
            cmds = get_maya_cmds()
            vray_settings_nodes = cmds.ls(type='VRaySettingsNode')
            if vray_settings_nodes:
                name = vray_settings_nodes[0]
            else:
                name = cmds.createNode('VRaySettingsNode', name='vraySettings')
                
            cmds.setAttr(
                name+'.postTranslatePython', 
                'import vrak.ctrl.maya_utils; vrak.ctrl.maya_utils.postTranslatePython(%r)'%(render_eid,), 
                type='string'
            )
            # Update ui can be done in mel: scrollField -edit -text "blabla" vrayPostTranslatePythonCallbackControl;
            # or in python:
            #if control( "vrayPostTranslatePythonCallbackControl", query=True, ex = True):
            #    scrollField("vrayPostTranslatePythonCallbackControl", edit = True, text = toAdd)
            
        except Exception as err:
            inputs = FormInput('Render')
            inputs.add_text('Error while setting render entity:\n%s\n\nDid you Setup VRAK Render?'%(err,))
            inputs.add_button('Ok', 0)
            return inputs
        _last_render_eid = render_eid
    
    elif inputs.result == 1: 
        # use last, nothing to change in settings
        pass
    else:
        inputs = FormInput('Render')
        inputs.add_text('What the fuck is this answer???')
        inputs.add_button('Cancel', 0)
        return inputs
        
    mel = get_maya_mel()
    mel.eval('RenderIntoNewWindow')
    
def postTranslatePython(render_eid=None):
    try:
        print(scenes.current().cook(render_eid))
    except:
        import traceback
        print(80*'#')
        print('\tVRAK Cook Error:')
        traceback.print_exc()
        print(80*'#')
        raise
    
def XX_postTranslatePython(render_eid=None):
    print('VRAK Debug Render Starts')
    
    import vray #@UnresolvedImport from maya python
    import vray.utils #@UnresolvedImport from maya python
    
    from .vray_utils import print_scene
    #print_scene(vray, settings=True)#, name_filters=['light'])

    print('VRAK Debug Render Done')
    