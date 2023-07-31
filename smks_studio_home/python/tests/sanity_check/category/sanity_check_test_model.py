"""
Test all functions use in sanity_check_model
"""
import os
from unittest.mock import Mock

from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckModel
from tests.sanity_check.category.CustomTestCase import CustomTestCase


def initialize_model():
    work = Mock()
    work.return_value = None
    work.get_task().name.return_value = "Mod"
    task = Mock()
    task.return_value = None
    return SanityCheckModel(work, task)


class TestSanityCheckModel(CustomTestCase):
    SRC_PATH = os.path.dirname(__file__) + "/resources/sanity_check_test.json"

    def test_initialization(self):
        model = initialize_model()
        self.assertEqual(model.categories, [], "Check categories")
        self.assertEqual(str(model.task_name), "Mod", "Check Task name")
        self.assertEqual(model.set_list.root_set_name, "SANITY_CHECK", "Check root set name")

    def test_load(self):
        model = initialize_model()
        model.load(self.SRC_PATH)
        category = model.categories[0]
        check = category.all_sanity[0]
        self.assertEqual(len(model.categories), 1, "Check number of category")
        self.assertEqual(category.name, "Output", "Check category name")
        self.assertEqual(category.name, "Output", "Check category name")
        self.assertEqual(len(category.all_sanity), 1, "Check length of category all sanity")
        self.assertEqual(category.default_log, "Lorem ipsum dolor ", "Check category default_log")
        self.assertEqual(category.set_output, "", "Check category set_output")
        self.assertEqual(category.input, "", "Check category input")
        self.assertEqual(category.initial_state, True, "Check category initial_state")
        self.assertEqual(check.name, "Test 1", "Check name")
        self.assertEqual(check.parent, [], "Check parent")
        self.assertEqual(check.priority, 0, "Check priority")
        self.assertEqual(check.functions["default"], "sets_output_fnc", "Check default function")
        self.assertEqual(check.functions["fix"], "fix_fnc", "Check fix function")
        self.assertEqual(check.default_log, "Lorem ipsum dolor sit amet, consectetur adipiscing.",
                         "Check default log")
        self.assertEqual(check.set_output, "", "Check set output")
        self.assertEqual(check.selection_tool_set, False, "Check selection tool")
        self.assertEqual(check.initial_state, True, "Check initial state")

    def test_set_list(self):
        import maya.cmds as cmds
        model = initialize_model()
        model.set_list.create_root()

        self.assertEqual(len(cmds.ls(model.set_list.root_set_name)), 1, "Root group create")
        cmds.sphere(n='sphere1')
        model.set_list.add_a_set("test", ['sphere1'])
        self.assertEqual(model.set_list.is_already_exist("test"), True, "Check creation of a set")
