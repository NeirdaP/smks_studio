import json
import logging
from smks_studio.flow.common.action.sanity_check_output import *
try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None

"""
All functions use as sanity check model
"""


class SanityCheckModel:
    """
    Define useful information for Sanity check app.
    """

    def __init__(self, work, task):
        self.categories = []
        self.set_list = SetList(work, task)
        self.task_name = work.get_task().name()

    def display(self):
        """
        Display sanity check list class by category
        """
        for item in self.categories:
            item.display()

    def load(self, path_file):
        """
        Transform Json file to category and sanity check objects

        :param str path_file: absolute path to json source file
        """
        with open(path_file, 'r') as fd:
            content = fd.read()
        try:
            content = json.loads(content)
        except ValueError as e:
            logging.warning("The file %r is unreadable\n%r" % (path_file, e))
            return
        # Initialize all categories
        for item in content.get('category', []):
            if self.task_name in item["tasks"]:
                category = Category()
                category.initialization_from_json(item["name"], item["priority"],
                                                  item["default_log"], item["set_output"],
                                                  item["input"], item["initial_state"])
                self.categories.append(category)
        # Fill categories with sanity check
        for item in content.get('sanity_checks', []):
            if self.task_name in item["tasks"]:
                sanity_check = SanityCheck()
                sanity_check.initialization_from_json(item["name"], item["parent"],
                                                      item["priority"], item["functions"],
                                                      item["default_log"], item["set_output"],
                                                      item["input"], item["selection_tool"],
                                                      item["initial_state"])
                if not self.add_sanity_check_by_category(sanity_check, item["category"]):
                    print("Error : {name} doesn't match any category. "
                          "Please check the source file.".format(name=item["name"]))

    def add_sanity_check_by_category(self, sanity_check, category_name):
        """
        Add a new sanity check in the correct category
        :param obj sanity_check: sanity-check object
        :param str category_name: category name
        :return:if the category already exists in the sanity check model
        """
        for item in self.categories:
            if item.name == category_name:
                item.all_sanity.append(sanity_check)
                return True
        return False

    def run(self):
        """
        Launch all Sanity checks
        """
        for item in self.categories:
            print(item.name)
            item.run(self.set_list)


class Category:
    """
    Define a sanity check category
    """

    def __init__(self):
        self.name = None
        self.all_sanity = []
        self.priority = None
        self.default_log = None
        self.set_output = None
        self.input = None
        self.initial_state = None

    def initialization_from_json(self, name, priority, default_log, set_output,
                                 set_input, initial_state):
        """
        Is used to initialize all attributes from the json source file
        """
        self.name = name
        self.priority = priority
        self.default_log = default_log
        self.set_output = set_output
        self.input = set_input
        self.initial_state = initial_state

    def display(self):
        print(self.name)
        for check in self.all_sanity:
            print(" - {name}".format(name=check.name))

    def run(self, set_list):
        """
        Launch all sanity_check of this category
        """
        for check in self.all_sanity:
            print(" - {name}".format(name=check.name))
            log = check.run(set_list)
            print(log)


class SanityCheck:
    """
    Define a sanity check
    """

    def __init__(self):
        self.name = None
        self.parent = None
        self.priority = None
        self.functions = dict()
        self.default_log = None
        self.set_output = None
        self.input = None
        self.selection_tool_set = None
        self.initial_state = None

    def initialization_from_json(self, name, check_parent, priority, functions, default_log,
                                 set_output, input_set, selection_tool_set,
                                 initial_state):
        """
        Is used to initialize all attributes from the json source file
        """
        self.name = name
        self.parent = check_parent
        self.priority = priority
        self.functions = functions
        self.default_log = default_log
        self.set_output = set_output
        self.input = input_set
        self.selection_tool_set = selection_tool_set
        self.initial_state = initial_state

    def run_function(self, set_list):
        """
        Launch the default function
        :param SetList set_list: useful to get mandatory set
        """
        result = ""
        _locals = locals()
        exec("result = "+self.functions["default"]+"(set_list)", globals(), _locals)
        return _locals['result']

    def run_fix_function(self):
        """
        Launch the fix function
        """
        result = ""
        _locals = locals()
        exec("result = "+self.functions["fix"], globals(), _locals)
        return _locals['result']


class SetList:
    """
    Define all set use in the sanity checks
    """

    def __init__(self, work=None, task=None):
        self.mandatory_sets = work.mandatory_sets()
        self.optional_sets = work.optional_sets()
        self.root_group = work.root_group()
        self.inputs = task.inputs.mapped_items()
        self.task_name = work.get_task().name()
        self.root_set_name = "SANITY_CHECK"

        self.set_list_output = []
        self.init_set_list_output()

    def init_set_list_output(self):
        """
        Initialize the set_list_output (list of all set create by sanity check)
        """
        if len(cmds.ls(self.root_set_name)) > 0:
            self.set_list_output = cmds.listConnections(self.root_set_name)

    def is_in_set_list_output(self, name):
        """
        Check if name is in the set_list_output
        """
        return name in self.set_list_output

    def has_no_set(self):
        """
        Return if there is a set name in set_list_output
        """
        return len(self.set_list_output) == 0

    def create_root(self):
        """
        Create the root set in maya with root_set_name like name
        """
        if self.has_no_set() or len(cmds.ls(self.root_set_name)) == 0:
            pm.sets(name=self.root_set_name, empty=True)

    def reset_a_set(self, name):
        """
        Reset or create an empty set
        """
        if name not in self.set_list_output:
            self.set_list_output.append(name)
        if pm.objExists(name):
            pm.delete(name)
        self.create_root()
        neo_set = pm.sets(name=name, empty=True)
        pm.sets(self.root_set_name, add=name)
        return neo_set

    def add_a_set(self, name, elem_list):
        """
        Add a set with elements content in a list
        """
        if len(elem_list) > 0:
            neo_set = self.reset_a_set(name)
            for elem in elem_list:
                neo_set.add(elem)
            return True
        else:
            return False

    def delete_all_list(self):
        """
        Delete all set
        """
        if len(self.set_list_output) > 0:
            for elem in self.set_list_output:
                if len(cmds.ls(elem)) > 0:
                    pm.delete(elem)
            self.set_list_output = []

    def delete_set(self, name):
        if self.is_in_set_list_output(name):
            self.set_list_output.remove(name)
            pm.delete(name)
