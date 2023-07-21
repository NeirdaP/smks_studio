"""
Test all functions of sanity_check_output
"""
from unittest.mock import Mock

from tests.sanity_check.CustomTestCase import CustomTestCase
from tests.sanity_check.maya_script_help_to_test import clean_maya_scene, create_set_with_a_joint


class TestSetOutput(CustomTestCase):

    def tearDown(self) -> None:
        """
        Clean the maya scene between every test
        """
        clean_maya_scene()

    def test_set_output_fnc(self):
        """
        Test set_out_put_fnc : 2 cas
        """
        from smks_studio.flow.burrow.sanity_check.sanity_check_output import sets_output_fnc
        import maya.cmds as cmds
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]

        cmds.sets(n='test_output')
        self.assertTrue(sets_output_fnc(set_list).startswith("Valid"),
                        "The set output is not find")

        set_list.mandatory_sets = ["test"]
        self.assertTrue(sets_output_fnc(set_list).startswith("Blocking"),
                        "The wrong set output doesn't return blocking message")

    def test_sets_output_content_fnc(self):
        """
        Test sets_output_content_fnc : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.sanity_check_output import sets_output_content_fnc
        import pymel.core as pm
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]

        self.assertTrue(sets_output_content_fnc(set_list).startswith("Error"),
                        "Test : The set output doesn't exist")

        test_set = pm.sets(n='test_output')
        self.assertTrue(sets_output_content_fnc(set_list).startswith("Blocking"),
                        "Test : The set output is empty")

        curve = pm.nurbsSquare()
        pm.sets(test_set, add=curve)
        self.assertTrue(sets_output_content_fnc(set_list).startswith("Warning"),
                        "Test : The set output exist and doesn't contain a mesh")

        cube = pm.polyCube()[0]
        pm.sets(test_set, add=cube)
        self.assertTrue(sets_output_content_fnc(set_list).startswith("Valid"),
                        "Test : The set output exist and contains at least one mesh")

    def test_bake_output_content_fnc(self):
        """
        Test bake_output_content_fnc : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.sanity_check_output import bake_output_content_fnc
        import pymel.core as pm
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]
        self.assertTrue(bake_output_content_fnc(set_list).startswith("Error"),
                        "Test : The bake output doesn't exist")

        test_set = pm.sets(n='test_output')
        self.assertTrue(bake_output_content_fnc(set_list).startswith("Valid"),
                        "Test : The bake output doesn't contain joint")

        test_joint = pm.joint()
        pm.sets(test_set, add=test_joint)
        self.assertTrue(bake_output_content_fnc(set_list).startswith("Warning"),
                        "Test : The bake output exist and contains a joint")

        clean_maya_scene()
        create_set_with_a_joint()
        self.assertTrue(bake_output_content_fnc(set_list).startswith("Warning"),
                        "Test : The bake output exist and contains a joint")

    def test_is_a_mesh(self):
        """
        Test is_a_mesh : 2 cas
        """
        from smks_studio.flow.burrow.sanity_check.sanity_check_output import is_a_mesh
        import maya.cmds as cmds
        cmds.polyCube(n="cube_test")
        self.assertFalse(is_a_mesh("cube_test"), "It's not a mesh")
        self.assertTrue(is_a_mesh("cube_testShape"), "It's a mesh")

    def test_get_set_output_content(self):
        """
        Test get_set_output_content : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.sanity_check_output import get_set_output_content
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]
        self.assertEquals(get_set_output_content(set_list), ['Error'], "Set output empty")
        import maya.cmds as cmds
        cmds.polyCube(n="cube_test")
        self.assertEquals(len(get_set_output_content(set_list)), 1, "There is one shape")
        self.assertEquals(len(get_set_output_content(set_list, mode="shapes")), 1,
                          "There is one shape")
        self.assertEquals(len(get_set_output_content(set_list, mode="transforms")), 1,
                          "There is one transform")

    def test_get_optional_sets_output_content(self):
        """
        Test get_optional_sets_output_content : 5 cas
        """
        from smks_studio.flow.burrow.sanity_check.sanity_check_output import \
            get_optional_sets_output_content
        set_list = Mock()
        set_list.optional_sets = ["test_output"]
        self.assertEquals(get_optional_sets_output_content(set_list), ['Error'], "Set output empty")
        import maya.cmds as cmds
        cmds.polyCube(n="cube_test")
        self.assertEquals(len(get_optional_sets_output_content(set_list)), 1, "There is one shape")
        self.assertEquals(len(get_optional_sets_output_content(set_list, mode="shapes")), 1,
                          "There is one shape")
        self.assertEquals(len(get_optional_sets_output_content(set_list, mode="transforms")), 1,
                          "There is one transform")
