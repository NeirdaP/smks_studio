# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from . import utils
from . import substitution


try:
    import maya.cmds as cmds
    import maya.mel as mel
except ImportError:
    logging.getLogger("kabaret.smks_studio.maya").warning("Cannot import cmds ! You should use this module in Maya")
    cmds = None
    mel = None
"""
def force_vray_in_maya_env():
    import os

    vray_for_maya = "I:/bin/_OFFICIALVRAY/vray_adv_43003_maya2018_x64/maya_vray/plug-ins"
    maya_env = os.getenv('MAYA_PLUG_IN_PATH')
    maya_env = '%s;%s' % (maya_env, vray_for_maya)

    preset_vray_path = "I:/bin/_OFFICIALVRAY/vray_adv_43000_maya2018_x64/maya_vray/scripts"
    preset_path = os.getenv("MAYA_PRESET_PATH")
    preset_path = '%s;%s' % (preset_path, preset_vray_path)

    os.environ['MAYA_PLUG_IN_PATH'] = maya_env
    os.environ['MAYA_PRESET_PATH'] = preset_path

"""
def ensure_vray_loaded(messager, force=False):
    messager('Ensuring VRAY plugins is loaded.')

    if not cmds.pluginInfo('vrayformaya', loaded=True, q=True):
        messager('  -> Loading VRAY...')
        if not force:
            cmds.loadPlugin('vrayformaya')
        else:
            # Force v-ray path
            try:
                cmds.loadPlugin('vrayformaya')
            except RuntimeError as e:
                # force_vray_in_maya_env() Didn't work anyway Todo: Make it work for Frutti Veggi Maybe Steeve have the answer
                cmds.loadPlugin('vrayformaya')
    else:
        messager('  -> Already loaded.')



def apply_vray_settings(settings, messager=None):
    w = settings.get('width', -1)
    h = settings.get('height', -1)

    if w != -1:
        cmds.setAttr("vraySettings.width", w)
    if h != -1:
        cmds.setAttr("vraySettings.height", h)

    calculated_dar = w / (h * 1.0)
    cmds.setAttr("vraySettings.aspectRatio", calculated_dar)
    cmds.setAttr('vraySettings.imageFormatStr', 'exr', type="string")
    if 'aces' in settings.get('rendering_color_space', '').lower():
        cmds.setAttr("vraySettings.rgbColorSpace", 2)


def create_global_render_layer(layer_name, messager=None):
    messager = messager or utils.print_message

    messager('Creating Global Render Layer %r' % layer_name)

    if int(cmds.about(version=True)) > 2015:
        import maya.app.renderSetup.model.renderSetup as renderSetup
        import maya.app.renderSetup.model.selector as selector

        rs = renderSetup.instance()

        rl = rs.createRenderLayer(layer_name)

        c = rl.createCollection("All")

        c.getSelector().setPattern('*')
        c.getSelector().setFilterType(selector.Filters.kAll)  # ("All")

        rs.switchToLayer(rl)
    else:
        cmds.createRenderLayer(g=True, name=layer_name, makeCurrent=True)
        cmds.editRenderLayerAdjustment('defaultRenderGlobals.currentRenderer', layer=layer_name)


def activate_vray(messager=None):
    messager = messager or utils.print_message
    
    messager('loading VRay')
    try:
        cmds.loadPlugin('vrayformaya.mll', quiet=True)
        cmds.setAttr('defaultRenderGlobals.currentRenderer', "vray", type="string")
        mel.eval('vrayCreateVRaySettingsNode();')
        messager('VRay loaded')
    except Exception as err:
        import traceback
        traceback.print_exc()
        messager('Error Loading VRay: %s' % (err,))


def init_lighting_scene(maya_settings, lighting_scene, first, last, inputs,
                        replacements_namespaces, messager):
    messager = messager or utils.print_message

    utils.open_new_scene(lighting_scene, maya_settings, messager)

    if not os.path.isfile(lighting_scene):
        utils.save_scene()

    activate_vray(messager)
    create_global_render_layer('VRAK', messager)
    utils.apply_maya_settings(maya_settings, messager)
    apply_vray_settings(maya_settings, messager)
    utils.set_range(first, last, messager)

    for input in inputs:
        path = input["path"]
        namespace = input.get("namespace")
        if input.get("as_reference", True):
            utils.add_reference(path, namespace=namespace or '', messager=messager)
        else:
            utils.import_file(path, namespace=namespace or '', messager=messager)

    visited = set()
    for to_replace_namespace, replacer_namespace in replacements_namespaces:
        substitution.process_replacement_by_attr(to_replace_namespace, replacer_namespace,
                                         False, visited, False, True,
                                         messager=messager, handle_lo_to_hi=True)
    utils.set_range(first, last, messager)
    utils.save_scene(lighting_scene, messager)


def render_vray(output, width, height, format='png'):
    vray = cmds.ls('vraySettings')[0]
    cmds.undoInfo(openChunk=True)

    cmds.setAttr('%s.fileNamePrefix' % vray, output, type="string")
    cmds.setAttr('%s.imageFormatStr' % vray, format, type="string")
    name = cmds.createNode('VRaySettingsNode', name='vraySettings')
    cmds.setAttr("defaultRenderGlobals.ren", 'vray', type='string')
    cmds.setAttr(name + ".height", width)
    cmds.setAttr(name + ".width", height)
    cmds.setAttr(name + ".globopt_geom_displacement", 1)
    cmds.setAttr(name + ".globopt_render_viewport_subdivision", 1)
    cmds.setAttr(name + ".ddisplac_maxSubdivs", 64)
    cmds.undoInfo(closeChunk=True)
    try:
        cmds.vrend()
    except Exception:
        pass
    cmds.undo()

