from tests.sanity_check.category.CustomTestCase import CustomTestCase
from tests.sanity_check.category.maya_script_help_to_test import *
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *


class TestSanityCheckRig(CustomTestCase):

    def tearDown(self) -> None:
        """
        Clean the maya scene between every test
        """
        clean_maya_scene()

    def test_controllers_containment_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_rig import \
            controllers_containment_fnc

        self.assertEqual(controllers_containment_fnc(self.SET_LIST).state, State.ERROR, "Empty scene")
        create_joint()
        self.assertEqual(controllers_containment_fnc(self.SET_LIST).state, State.WARNING, "Base")

    def test_rotate_order_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_rig import \
            rotate_order_fnc, fix_rotate_order
        self.assertEqual(rotate_order_fnc(self.SET_LIST).state, State.ERROR, "Empty scene")
        create_joint()
        result = rotate_order_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.BLOCKING, "Base")

        fix_rotate_order(result)
        result = rotate_order_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "Correction")

    def test_reference_mod_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_rig import \
            references_mod_fnc

        self.assertEqual(references_mod_fnc(self.SET_LIST).state, State.VALID, "Empty scene")
        create_joint()
        self.assertEqual(references_mod_fnc(self.SET_LIST).state, State.VALID, "Base")

    def test_gpu_controller_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_rig import \
            gpu_controller_fnc
        self.assertEqual(gpu_controller_fnc(self.SET_LIST).state, State.BLOCKING,
                         "Empty scene")
        cmds.polyCube(n="test")
        cmds.sets("test", n='test_gpu_controller')
        self.assertEqual(gpu_controller_fnc(self.SET_LIST).state, State.VALID, "valid")

    def test_gpu_controller_content_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_rig import \
            gpu_controller_content_fnc
        self.assertEqual(gpu_controller_content_fnc(self.SET_LIST).state, State.ERROR,
                         "Empty scene")
        cmds.sets(n='test_gpu_controller')
        self.assertEqual(gpu_controller_content_fnc(self.SET_LIST).state, State.BLOCKING,
                         "Empty")
        clean_maya_scene()
        cmds.polyCube(n="test")
        cmds.sets("test", n='test_gpu_controller')
        cmds.sets(n='test_gpu_controller')
        self.assertEqual(gpu_controller_content_fnc(self.SET_LIST).state, State.VALID,
                         "valid")

    def test_reference_edits_coordinates_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_rig import\
            reference_edits_coordinates_fnc
        self.assertEqual(reference_edits_coordinates_fnc(self.SET_LIST).state, State.VALID, "Empty")

    def test_change_uv_ref_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_rig import reference_edits_uvs_fnc
        self.assertEqual(reference_edits_uvs_fnc(self.SET_LIST).state, State.VALID, "Empty")
