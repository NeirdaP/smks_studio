"""
All maya script needed for sanity check unit test
"""


def clean_maya_scene():
    """
    Delete all element in maya scene
    """
    import maya.cmds as cmds
    cmds.select(all=True)
    cmds.delete()


def create_set_with_a_joint():
    """
    Create a set with a group with a joint
    """
    import pymel.core as pm
    test_set = pm.sets(n='test_output')
    test_joint = pm.joint()
    group_test = pm.group(test_joint)
    pm.sets(test_set, add=group_test)
