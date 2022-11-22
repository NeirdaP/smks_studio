# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from . import utils
from .utils import cmds

VRAY_SELECTION_SET_PREFIX = "vray_sel_"


def init_shad_render(maya_settings, setup_scene, shad_render_scene, messager=None):
    messager = messager or utils.print_message

    utils.open_new_scene(shad_render_scene, maya_settings, messager)
    utils.add_reference(setup_scene, namespace='Setup', messager=messager)
    utils.save_scene()


def repath_texture(new_texture_folder_path, messager):
    file_nodes = cmds.ls(type='file')
    textures = dict()

    for root, folders, files in os.walk(new_texture_folder_path):
        for file in files:
            textures[os.path.splitext(file)[0]] = os.path.join(root, file).replace('\\', '/')

    for node in file_nodes:
        old_path = cmds.getAttr(node + '.fileTextureName')
        basename = os.path.basename(old_path)
        new_path = textures.get(os.path.splitext(basename)[0])
        if new_path:
            messager("Repath from %s to %s" % (old_path, new_path))
            cmds.setAttr(node + '.fileTextureName', new_path, type='string')


def broken_textures_path():
    from smks_studio.utils.file import compute_smart_path
    file_nodes = cmds.ls(type='file')
    textures = []

    for node in file_nodes:
        file_attr = node + '.fileTextureName'
        path = compute_smart_path(cmds.getAttr(file_attr))
        if not os.path.exists(path):
            textures.append((file_attr, path))
    return textures


def textures_path():
    file_nodes = cmds.ls(type='file')
    textures = []

    for node in file_nodes:
        file_attr = node + '.fileTextureName'
        textures.append((file_attr, cmds.getAttr(file_attr)))
    return textures


def bake_vray_selection(messager=None):
    """
    Check all selection set corresponding to VRAY_SELECTION_SET_PREFIX and set vray
    attributes to select their contents easily in vray/vrak
    """
    if messager is None:
        messager = utils.print_message()

    for maya_set in utils.ls(sets=True):
        set_name = maya_set.rsplit(':', 1)[-1]
        if set_name.startswith(VRAY_SELECTION_SET_PREFIX):
            value = set_name.replace(VRAY_SELECTION_SET_PREFIX, '')
            utils.set_vray_selection_attributes(utils.filter_set_content(maya_set), dict({value: "sel"}),
                                                messager)
