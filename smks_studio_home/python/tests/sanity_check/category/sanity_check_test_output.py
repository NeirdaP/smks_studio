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
        from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import sets_output_fnc
        from smks_studio.flow.burrow.sanity_check.sanity_check_model2 import State
        import maya.cmds as cmds
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]

        cmds.sets(n='test_output')
        self.assertEqual(sets_output_fnc(set_list)[0], State.VALID, "The set output is not find")

        set_list.mandatory_sets = ["test"]
        self.assertEquals(sets_output_fnc(set_list)[0], State.BLOCKING,
                          "The wrong set output doesn't return blocking message")

    def test_sets_output_content_fnc(self):
        """
        Test sets_output_content_fnc : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import \
            sets_output_content_fnc
        from smks_studio.flow.burrow.sanity_check.sanity_check_model2 import State
        import pymel.core as pm
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]

        self.assertEquals(sets_output_content_fnc(set_list)[0], State.ERROR,
                          "Test : The set output doesn't exist")

        test_set = pm.sets(n='test_output')
        self.assertEquals(sets_output_content_fnc(set_list)[0], State.BLOCKING,
                          "Test : The set output is empty")

        curve = pm.nurbsSquare()
        pm.sets(test_set, add=curve)
        self.assertEquals(sets_output_content_fnc(set_list)[0], State.WARNING,
                          "Test : The set output exist and doesn't contain a mesh")

        cube = pm.polyCube()[0]
        pm.sets(test_set, add=cube)
        self.assertEquals(sets_output_content_fnc(set_list)[0], State.VALID,
                          "Test : The set output exist and contains at least one mesh")

    def test_bake_output_content_fnc(self):
        """
        Test bake_output_content_fnc : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import \
            bake_output_content_fnc
        from smks_studio.flow.burrow.sanity_check.sanity_check_model2 import State
        import pymel.core as pm
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]
        self.assertEquals(bake_output_content_fnc(set_list)[0], State.ERROR,
                          "Test : The bake output doesn't exist")

        test_set = pm.sets(n='test_output')
        self.assertEquals(bake_output_content_fnc(set_list)[0], State.VALID,
                          "Test : The bake output doesn't contain joint")

        test_joint = pm.joint()
        pm.sets(test_set, add=test_joint)
        self.assertEquals(bake_output_content_fnc(set_list)[0], State.WARNING,
                          "Test : The bake output exist and contains a joint")

        clean_maya_scene()
        create_set_with_a_joint()
        self.assertEquals(bake_output_content_fnc(set_list)[0], State.WARNING,
                          "Test : The bake output exist and contains a joint")

    def test_is_a_mesh(self):
        """
        Test is_a_mesh : 2 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import is_a_mesh
        import maya.cmds as cmds
        cmds.polyCube(n="cube_test")
        self.assertFalse(is_a_mesh("cube_test"), "It's not a mesh")
        self.assertTrue(is_a_mesh("cube_testShape"), "It's a mesh")

    def test_get_set_output_content(self):
        """
        Test get_set_output_content : 4 cas
        """
        from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import \
            get_set_output_content
        from smks_studio.flow.burrow.sanity_check.sanity_check_model2 import State
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]
        self.assertEquals(get_set_output_content(set_list)[0], State.ERROR, "Set output empty")

        import maya.cmds as cmds
        cmds.polyCube(n="cube_test")
        cmds.sets('cube_test', n='test_output')
        self.assertEquals(get_set_output_content(set_list)[0], State.VALID,
                          "There is one shape")
        self.assertEquals(len(get_set_output_content(set_list)[1]), 1, "There is one shape")
        self.assertEquals(get_set_output_content(set_list, mode="shapes")[0], State.VALID,
                          "There is one shape")
        self.assertEquals(len(get_set_output_content(set_list, mode="shapes")[1]), 1,
                          "There is one shape")
        self.assertEquals(get_set_output_content(set_list, mode="transforms")[0], State.VALID,
                          "There is one transform")
        self.assertEquals(len(get_set_output_content(set_list, mode="transforms")[1]), 1,
                          "There is one transform")

