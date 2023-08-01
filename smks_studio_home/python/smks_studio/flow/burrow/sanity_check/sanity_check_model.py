import json
import logging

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
                                                  item["default_log"], item["input"],
                                                  item["initial_state"])
                self.categories.append(category)
        # Fill categories with sanity check
        for item in content.get('sanity_checks', []):
            if self.task_name in item["tasks"]:
                sanity_check = SanityCheck()
                sanity_check.initialization_from_json(item["name"], item["parent"],
                                                      item["priority"], item["functions"],
                                                      item["default_log"], item["selection_tool"],
                                                      item["initial_state"])
                self.add_sanity_check_by_category(sanity_check, item["category"])

    def add_sanity_check_by_category(self, sanity_check, category_name):
        """
        Add a new sanity check in the correct category
        :param obj sanity_check: sanity-check object
        :param str category_name: category name
        """
        for item in self.categories:
            if item.name == category_name:
                item.all_sanity.append(sanity_check)

    def run(self):
        """
        Launch all Sanity checks
        """
        for item in self.categories:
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
        self.input = None
        self.initial_state = None

    def initialization_from_json(self, name, priority, default_log, set_input, initial_state):
        """
        Is used to initialize all attributes from the json source file
        """
        self.name = name
        self.priority = priority
        self.default_log = default_log
        self.input = set_input
        self.initial_state = initial_state

    def run(self, set_list):
        """
        Launch all sanity_check of this category
        """
        log = ""
        for check in self.all_sanity:
            log = log + check.run_function(set_list)
        return log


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
        self.input = None
        self.selection_tool_set = None
        self.initial_state = None

    def initialization_from_json(self, name, check_parent, priority, functions, default_log,
                                 selection_tool_set, initial_state):
        """
        Is used to initialize all attributes from the json source file
        """
        self.name = name
        self.parent = check_parent
        self.priority = priority
        self.functions = functions
        self.default_log = default_log
        self.selection_tool_set = selection_tool_set
        self.initial_state = initial_state

    def run_function(self, set_list):
        """
        Launch the default function
        :param SetList set_list: useful to get mandatory set
        """
        result = ""
        _locals = locals()
        exec("result = " + self.functions["default"] + "(set_list)", globals(), _locals)
        return _locals['result']

    def run_fix_function(self):
        """
        Launch the fix function
        """
        result = ""
        _locals = locals()
        exec("result = " + self.functions["fix"], globals(), _locals)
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


class SanityCheckResult:

    def __init__(self, state, message, found_items):
        """
        :param State state:
        :param str message:
        :param list found_items:
        """
        self.state = state
        self.message = message
        self.found_items = found_items

