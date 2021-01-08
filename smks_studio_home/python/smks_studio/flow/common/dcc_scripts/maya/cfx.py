# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging

from . import utils

try:
    import maya.cmds as cmds
    import maya.mel as mel
except ImportError:
    logging.getLogger("kabaret.smks_studio.maya").warning("Cannot import cmds ! You should use this module in Maya")
    cmds = None
    mel = None


def init_nucleus_initial_states(start, messager=None):
    messager = messager or utils.print_message

    messager("Init initial nucleus states")
    nucleus = cmds.ls(type='nucleus')
    for n in nucleus:
        cmds.setAttr('%s.startFrame' % (n,), start)


def create_cfx_export_sets(asset_namespaces, messager):
    '''
    Creates a set CFX_EXPORT_* for each given namespace (<asset>_id<i>)
    if it does not exists yet in the current scene.
    Fills it with the group named like the namespace.

    (those sets will later be bake in shape attributes in order for the CFX cook to remove all
    shape not used by this (asset namespaced) cook.
    '''
    messager('Fetching Bake range from playbackOptions.')

    for namespace in asset_namespaces:
        set_name = 'CFX_EXPORT_' + namespace
        try:
            utils.assert_selection_set_exists(set_name, messager)
        except:
            object = cmds.referenceQuery("%sRN" % namespace, nodes=True)[0]
            messager('Creating set %r for %s' % (set_name, object))
            cmds.select(cmds.ls(object, transforms=True), add=True)
            cmds.sets(name=set_name)
        else:
            messager('Set %r already exists, skipping...' % (set_name,))


