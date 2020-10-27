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


