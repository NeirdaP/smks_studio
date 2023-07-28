"""
Test all functions use in sanity_check_model
"""
import os
from unittest.mock import Mock

from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckModel
from tests.sanity_check.category.CustomTestCase import CustomTestCase


def initialize_model(type):
    work = Mock()
    work.return_value = None
    work.get_task().name.return_value = type
    task = Mock()
    task.return_value = None
    return SanityCheckModel(work, task)


class TestSanityCheckModel2(CustomTestCase):

    SRC_PATH = os.path.dirname(__file__) + "/resources/sanity_check.json"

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
