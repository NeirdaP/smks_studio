"""
Test all functions use in sanity_check_model
"""
import os
from unittest.mock import Mock

from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckModel
from tests.sanity_check.category.CustomTestCase import CustomTestCase
from tests.sanity_check.category.maya_script_help_to_test import create_sphere_set_output, \
    clean_maya_scene


def initialize_model(type):
    work = Mock()
    work.return_value = None
    work.get_task().name.return_value = type
    work.asset.casting = []
    task = Mock()
    task.return_value = None
    return SanityCheckModel(work, task)


class TestSanityCheckModel(CustomTestCase):
    SRC_PATH = os.path.dirname(__file__) + "/resources/sanity_check.json"

    def tearDown(self) -> None:
        """
        Clean the maya scene between every test
        """
        clean_maya_scene()

    def test_Mod(self):
        model = initialize_model("Mod")
        model.load(self.SRC_PATH)
        somme = 0
        names = []
        for cat in model.categories:
            names.append(cat.name)
            somme = somme + len(cat.all_sanity)
        self.assertEqual(len(names), 3, names)
        self.assertEqual(somme, 11, somme)
        # self.assertTrue(len(model.family_tree) == 566, model.family_tree)

    def test_Rig(self):
        model = initialize_model("Rig")
        model.load(self.SRC_PATH)
        somme = 0
        names = []
        for cat in model.categories:
            names.append(cat.name)
            somme = somme + len(cat.all_sanity)
        self.assertEqual(len(names), 3, names)
        self.assertEqual(somme, 8, somme)
        # self.assertTrue(len(model.family_tree) == 566, model.family_tree)

    def test_Shading(self):
        model = initialize_model("Shading")
        model.load(self.SRC_PATH)
        somme = 0
        names = []
        for cat in model.categories:
            names.append(cat.name)
            somme = somme + len(cat.all_sanity)
        self.assertEqual(len(names), 3, names)
        self.assertEqual(somme, 5, somme)
        # self.assertTrue(len(model.family_tree) == 566, model.family_tree)

    def test_Facial(self):
        model = initialize_model("Facial")
        model.load(self.SRC_PATH)
        somme = 0
        names = []
        for cat in model.categories:
            names.append(cat.name)
            somme = somme + len(cat.all_sanity)
        self.assertEqual(len(names), 2, names)
        self.assertEqual(somme, 2, somme)
        # self.assertTrue(len(model.family_tree) == 566, model.family_tree)

    def test_run_function(self):
        import maya.cmds as cmds
        from smks_studio.flow.burrow.sanity_check.Script.functions_topology import triangle_fnc
        model = initialize_model("Mod")
        model.load(self.SRC_PATH)
        create_sphere_set_output()
        triangle = model.get_a_sanity_check("Triangles")
        triangle.run_function(self.SET_LIST)
        self.assertEqual(triangle.result.state, State.WARNING, triangle.result)
        self.assertEqual(len(triangle.result.found_items), 40, triangle.result.found_items)

        for cat in model.categories:
            for check in cat.all_sanity:
                check.run_function(self.SET_LIST)
                self.assertTrue(check.result.state is not State.INIT, check.result.state)
