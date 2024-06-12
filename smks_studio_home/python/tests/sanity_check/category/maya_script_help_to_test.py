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


def create_simple_set_output(name="cube_test"):
    """
    Create a set "test_output" with a cube "cube_test" inside
    """
    import maya.cmds as cmds
    cmds.polyCube(n=name)
    cmds.sets(name, n='test_output')


def create_platonic_set_output():
    """
    Create a set "test_output" with a polygone "platonic_test" inside
    """
    import maya.cmds as cmds
    platonic_test = cmds.polyPlatonic()
    cmds.sets(platonic_test, n='test_output')


def create_sphere_set_output():
    """
    Create a set "test_output" with a polygone "platonic_test" inside
    """
    import maya.cmds as cmds
    cmds.polySphere(n='sphere_test')
    cmds.sets('sphere_test', n='test_output')


def create_cone_set_output():
    """
    Create a set "test_output" with a polygone "platonic_test" inside
    """
    import maya.cmds as cmds
    cmds.polyCone(n='cone_test')
    cmds.sets('cone_test', n='test_output')


def create_joint():
    import maya.cmds as cmds
    cmds.circle(n="test_anim")
    cmds.sets('test_anim', n='test_output')


def create_shaders():
    import maya.cmds as cmds
    cmds.loadPlugin('mtoa')
    cmds.shadingNode('aiStandardSurface', name='arnold', asShader=True)
    cmds.shadingNode('lambert', name='lambert', asShader=True)
    cmds.sets(name='shadingEngine', empty=True, renderable=True, noSurfaceShader=True)
