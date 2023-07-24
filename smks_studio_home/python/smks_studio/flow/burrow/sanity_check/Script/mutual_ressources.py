from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output \
    import get_set_output_content, get_optional_sets_output_content

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None

from smks_studio.flow.common.dcc_scripts.maya import utils