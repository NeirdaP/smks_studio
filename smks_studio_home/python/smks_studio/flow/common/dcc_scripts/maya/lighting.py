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

