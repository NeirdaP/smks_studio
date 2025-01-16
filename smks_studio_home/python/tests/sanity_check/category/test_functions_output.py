"""
Test all functions of sanity_check_output
"""
from unittest.mock import Mock

from tests.sanity_check.category.CustomTestCase import CustomTestCase
from tests.sanity_check.category.maya_script_help_to_test import *
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *


class TestSanityCheckOutput(CustomTestCase):

    def tearDown(self) -> None:
        """
        Clean the maya scene between every test
        """
        clean_maya_scene()

    def test_set_output_fnc(self):
        """
        Test set_out_put_fnc : 2 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.functions_output import sets_output_fnc
        import maya.cmds as cmds

        cmds.sets(n='test_output')
        self.assertEqual(sets_output_fnc(self.SET_LIST).state, State.VALID,
                         "The set output is not find")

        self.SET_LIST.mandatory_sets = ["test"]
        self.assertEquals(sets_output_fnc(self.SET_LIST).state, State.BLOCKING,
                          "The wrong set output doesn't return blocking message")
        self.SET_LIST.mandatory_sets = ["test_output"]

    def test_sets_output_content_fnc(self):
        """
        Test sets_output_content_fnc : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.functions_output import \
            sets_output_content_fnc
        import pymel.core as pm

        self.assertEquals(sets_output_content_fnc(self.SET_LIST).state, State.ERROR,
                          "Test : The set output doesn't exist")

        test_set = pm.sets(n='test_output')
        self.assertEquals(sets_output_content_fnc(self.SET_LIST).state, State.BLOCKING,
                          "Test : The set output is empty")

        curve = pm.nurbsSquare()
        pm.sets(test_set, add=curve)
        self.assertEquals(sets_output_content_fnc(self.SET_LIST).state, State.WARNING,
                          "Test : The set output exist and doesn't contain a mesh")

        cube = pm.polyCube()[0]
        pm.sets(test_set, add=cube)
        self.assertEquals(sets_output_content_fnc(self.SET_LIST).state, State.VALID,
                          "Test : The set output exist and contains at least one mesh")

    def test_bake_output_content_fnc(self):
        """
        Test bake_output_content_fnc : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.functions_output import \
            no_joint_in_bake_output_fnc
        import pymel.core as pm
        self.assertEquals(no_joint_in_bake_output_fnc(self.SET_LIST).state,
                          State.ERROR, "Test : The bake output doesn't exist")

        test_set = pm.sets(n='test_output')
        self.assertEquals(no_joint_in_bake_output_fnc(self.SET_LIST).state,
                          State.VALID, "Test : The bake output doesn't contain joint")

        test_joint = pm.joint()
        pm.sets(test_set, add=test_joint)
        self.assertEquals(no_joint_in_bake_output_fnc(self.SET_LIST).state,
                          State.WARNING, "Test : The bake output exist and contains a joint")

        clean_maya_scene()
        create_set_with_a_joint()
        self.assertEquals(no_joint_in_bake_output_fnc(self.SET_LIST).state,
                          State.WARNING, "Test : The bake output exist and contains a joint")

    def test_is_a_mesh(self):
        """
        Test is_a_mesh : 2 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.functions_output import is_a_mesh
        import maya.cmds as cmds
        cmds.polyCube(n="cube_test")
        self.assertFalse(is_a_mesh("cube_test"), "It's not a mesh")
        self.assertTrue(is_a_mesh("cube_testShape"), "It's a mesh")

    def test_get_set_output_content(self):
        """
        Test get_set_output_content : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.functions_output import \
            get_set_output_content
        self.assertEquals(get_set_output_content(self.SET_LIST).state, State.ERROR,
                          "Set output empty")

        create_simple_set_output()
        self.assertEquals(get_set_output_content(self.SET_LIST).state, State.VALID,
                          "There is one shape")
        self.assertEquals(len(get_set_output_content(self.SET_LIST).found_items), 1,
                          "There is one shape")
        self.assertEquals(get_set_output_content(self.SET_LIST, mode="shapes").state, State.VALID,
                          "There is one shape")
        self.assertEquals(len(get_set_output_content(self.SET_LIST, mode="shapes").found_items), 1,
                          "There is one shape")
        self.assertEquals(get_set_output_content(self.SET_LIST, mode="transforms").state,
                          State.VALID,
                          "There is one transform")
        self.assertEquals(len(get_set_output_content(self.SET_LIST, mode="transforms").found_items),
                          1,
                          "There is one transform")

    def test_rendering_mesh(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_output import rendering_mesh_fnc
        create_simple_set_output("cube_msh")
        result = rendering_mesh_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.VALID, result.found_items)

        clean_maya_scene()
        cmds.polyCube(n="tree")
        cmds.polyCube(n="cube_msh")
        cmds.sets("tree", n='test_output')
        cmds.sets("cube_msh", n='test_output')
        result = rendering_mesh_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.WARNING, result.found_items)

        clean_maya_scene()
        cmds.polyCube(n="name_msh")
        result = rendering_mesh_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.WARNING, result.message)

    def test_other_mesh(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_output import geometry_meshes_fnc
        create_simple_set_output("cube")
        result = geometry_meshes_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.VALID, result.found_items)
        cmds.polyCube(n="cube_geo")
        result = geometry_meshes_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.VALID, result.found_items)

        clean_maya_scene()
        create_simple_set_output("cube_geo")
        result = geometry_meshes_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.WARNING, result.found_items)

        clean_maya_scene()
        cmds.polyCube(n="name_geo")
        result = geometry_meshes_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.VALID, result.message)

    def test_meshes_suffix(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_output import meshes_suffix_fnc
        create_simple_set_output("cube_msh")
        result = meshes_suffix_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.VALID, result.found_items)
        cmds.polyCube(n="tree")
        result = meshes_suffix_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.VALID, result.found_items)
        clean_maya_scene()
        create_simple_set_output("tree")
        result = meshes_suffix_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.WARNING, result.found_items)
        clean_maya_scene()
        create_simple_set_output("cube_grp")
        result = meshes_suffix_fnc(self.SET_LIST)
        self.assertEquals(result.state, State.VALID, result.found_items)

