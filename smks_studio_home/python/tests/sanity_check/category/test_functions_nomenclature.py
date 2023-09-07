from unittest.mock import Mock

from tests.sanity_check.category.CustomTestCase import CustomTestCase
from tests.sanity_check.category.maya_script_help_to_test import clean_maya_scene, \
    create_simple_set_output
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *


class TestSanityCheckNomenclature(CustomTestCase):

    def tearDown(self) -> None:
        """
        Clean the maya scene between every test
        """
        clean_maya_scene()

    def test_list_camera(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_nomenclature \
            import list_camera
        self.assertEqual(list_camera(), ['front', 'persp', 'side', 'top'], "OK")

    def test_list_root(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_nomenclature \
            import list_root
        import maya.cmds as cmds
        self.assertEqual(list_root(), [], "OK")
        cmds.group(em=True, n='test_group_1')
        self.assertEqual(list_root(), ['test_group_1'], "OK")
        cmds.group('test_group_1', n='test_group_2')
        self.assertEqual(list_root(), ['test_group_2'], "OK")
        cmds.group(em=True, n='test_group_1')
        self.assertEqual(list_root(), ['|test_group_1', 'test_group_2'], "OK")
        # Todo : check why is |test_group_1 and not test_group_1

    def test_root_group_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_nomenclature \
            import root_group_fnc
        import maya.cmds as cmds
        set_list = Mock()
        set_list.root_group = "test_root_group"
        self.assertEqual(root_group_fnc(set_list).state, State.BLOCKING, "root_group doesn't exist")

        set_list.task_name = "Rig"
        cmds.group(em=True, n='test_root_group')
        self.assertEqual(root_group_fnc(set_list).state, State.WARNING, "root_group empty Rig")
        set_list.task_name = "Shadding"
        self.assertEqual(root_group_fnc(set_list).state, State.BLOCKING, "root_group empty not RIG")

        clean_maya_scene()
        cmds.sphere(n='sphere1')
        cmds.group('sphere1', n='test_root_group')
        cmds.sphere(n='sphere2')
        cmds.group('sphere2', n='test_group')
        set_list.task_name = "Rig"
        self.assertEqual(root_group_fnc(set_list).state, State.WARNING, "root_group not root RIG")
        set_list.task_name = "Shadding"
        self.assertEqual(root_group_fnc(set_list).state, State.VALID,
                         "root_group not only root not RIG")

        clean_maya_scene()
        cmds.sphere(n='sphere1')
        cmds.group('sphere1', n='test_root_group')
        set_list.task_name = "Rig"
        self.assertEqual(root_group_fnc(set_list).state, State.VALID, "ok RIG")
        set_list.task_name = "Shadding"
        self.assertEqual(root_group_fnc(set_list).state, State.VALID, "ok not RIG")

        clean_maya_scene()
        cmds.sphere(n='sphere1')
        cmds.group('sphere1', n='test_root_group')
        cmds.group('test_root_group', n='test_group')
        set_list.task_name = "Rig"
        self.assertEqual(root_group_fnc(set_list).state, State.BLOCKING, "not a root group RIG")
        set_list.task_name = "Shadding"
        self.assertEqual(root_group_fnc(set_list).state, State.BLOCKING, "not a root group not RIG")

    def test_shapes_names_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_nomenclature \
            import shapes_names_fnc
        set_list = Mock()
        set_list.mandatory_sets = ["test_output"]

        self.assertEqual(shapes_names_fnc(set_list).state, State.ERROR, "No set output")
        self.assertEqual(shapes_names_fnc(set_list).message, "Set output is empty", "No set output")

        names = ['test_cube', 'test56cube', 'test598']
        for name in names:
            self.shape_name_scenario(name, set_list)

    def shape_name_scenario(self, name, set_list):
        from smks_studio.flow.burrow.sanity_check.Script.functions_nomenclature import \
            shapes_names_fnc, fix_shapes_names
        clean_maya_scene()
        create_simple_set_output(name)
        result = shapes_names_fnc(set_list)
        self.assertEqual(result.state, State.VALID, result.found_items)
        cmds.rename(name, 'truc', ignoreShape=True)
        result = shapes_names_fnc(set_list)
        self.assertEqual(result.state, State.BLOCKING, "Blocking")
        fix_shapes_names(result.found_items)
        result = shapes_names_fnc(set_list)
        self.assertEqual(result.state, State.VALID, "test fix")

    def test_homonyms_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_nomenclature \
            import homonyms_fnc
        import maya.cmds as cmds
        self.assertEqual(homonyms_fnc(self.SET_LIST).state, State.ERROR,
                         "No Set")

        cmds.polyCube(n="cube_test")
        cmds.sets('cube_test', n='test_optional_group')
        self.assertEqual(homonyms_fnc(self.SET_LIST).state, State.ERROR,
                         "No mandatory set")

        clean_maya_scene()
        create_simple_set_output()
        self.assertEqual(homonyms_fnc(self.SET_LIST).state, State.VALID,
                         "Mandatory set ok")

        cmds.polyCube(n="cube_test")
        cmds.sets('cube_test', n='test_optional_group')
        self.assertEqual(homonyms_fnc(self.SET_LIST).state, State.VALID,
                         "Optional set ok")

        clean_maya_scene()
        cmds.polyCube(n='cube_test')
        cmds.polyCube(n='cube_test2')
        cmds.polyCube(n='cube_test3')
        cmds.polyCube(n='cube_test4')
        cmds.group('cube_test2', n='test_group')
        cmds.group('cube_test3', n='test_group2')
        cmds.group('test_group2', n='test_group3')
        cmds.group('test_group', 'cube_test', 'test_group3', 'cube_test4', n='test_group_2')
        cmds.sets('test_group_2', n='test_output')
        cmds.rename('cube_test', 'cube_test2', ignoreShape=True)
        cmds.rename('cube_test4', 'cube_test3', ignoreShape=True)
        result = homonyms_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.BLOCKING, "Bloking")

        clean_maya_scene()
        cmds.polyCube(n='cube_test')
        cmds.polyCube(n='cube_test2')
        cmds.polyCube(n='cube_test3')
        cmds.polyCube(n='cube_test4')
        cmds.polyCube(n='cube_test5')
        cmds.group('cube_test2', n='test_group')
        cmds.group('cube_test3', n='test_group2')
        cmds.group('test_group2', n='test_group3')
        cmds.group('cube_test5', n='test_group5')
        cmds.group('test_group', 'cube_test', 'test_group3', 'cube_test4', 'test_group5',
                   n='test_group_root')
        cmds.sets('test_group_root', n='test_output')
        cmds.rename('cube_test', 'cube_test2', ignoreShape=True)
        cmds.rename('cube_test4', 'cube_test3', ignoreShape=True)
        cmds.rename('test_group5', 'test_group2', ignoreShape=True)
        result = homonyms_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.BLOCKING, "Bloking")

    def test_check_posing_output(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_nomenclature \
            import check_posing_output_fnc
        set_list = Mock()
        set_list.posing_sets = []
        self.assertEqual(check_posing_output_fnc(set_list).state, State.ERROR, "No Set")





