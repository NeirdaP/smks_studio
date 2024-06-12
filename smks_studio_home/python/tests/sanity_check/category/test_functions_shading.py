from tests.sanity_check.category.CustomTestCase import CustomTestCase
from tests.sanity_check.category.maya_script_help_to_test import *
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *


class TestSanityCheckShading(CustomTestCase):

    def tearDown(self) -> None:
        """
        Clean the maya scene between every test
        """
        clean_maya_scene()

    def test_viewport_shaders(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_shading import viewport_shaders

        create_shaders()
        create_simple_set_output()

        # lambert connected to SG
        cmds.connectAttr('lambert.outColor', 'shadingEngine.surfaceShader')
        cmds.sets('cube_test', e=True, forceElement='shadingEngine')
        result = viewport_shaders(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "OK")

        # nothing connected to SG
        cmds.disconnectAttr('lambert.outColor', 'shadingEngine.surfaceShader')
        result = viewport_shaders(self.SET_LIST)
        self.assertEqual(result.state, State.WARNING)

        # arnold shd connected to SG
        cmds.connectAttr('arnold.outColor', 'shadingEngine.surfaceShader')
        result = viewport_shaders(self.SET_LIST)
        self.assertEqual(result.state, State.WARNING)
