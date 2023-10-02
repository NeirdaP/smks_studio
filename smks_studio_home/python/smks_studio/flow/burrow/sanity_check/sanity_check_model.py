import json
import logging

from typing import Optional
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State, intersection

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
        self.family_tree = {}
        self.ordered_checks = []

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
                category.initialization_from_json(item["name"],
                                                  item["priority"],
                                                  item["description"],
                                                  item["input"])
                self.categories.append(category)
        # Fill categories with sanity check
        for item in content.get('sanity_checks', []):
            if self.task_name in item["tasks"]:
                sanity_check = SanityCheck()
                sanity_check.initialization_from_json(item["name"],
                                                      item["parent"],
                                                      item["priority"],
                                                      item["functions"],
                                                      item["description"],
                                                      item["set_name"],
                                                      item["input"],
                                                      item["mandatory"],
                                                      item["initial_state"])
                self.add_sanity_check_by_category(sanity_check, item["category"])
        self.create_family_tree()
        self.create_all_ordered_check()

    def add_sanity_check_by_category(self, sanity_check, category_name):
        """
        Add a new sanity check in the correct category
        :param obj sanity_check: sanity-check object
        :param str category_name: category name
        """
        for item in self.categories:
            if item.name == category_name:
                item.all_sanity.append(sanity_check)

    def create_family_tree(self):
        """
        Create a dict, key is check parent and value is a list of all children check
        """
        for cat in self.categories:
            for check in cat.all_sanity:
                if check.parent:
                    parent_obj = self.get_a_sanity_check(check.parent)
                    if parent_obj is not None:
                        if parent_obj in self.family_tree.keys():
                            self.family_tree[parent_obj].append(check)
                        else:
                            self.family_tree[parent_obj] = [check]

    def list_have_no_parent(self):
        """
        Create a list of all sanity check without parent check
        """
        result = []
        for cat in self.categories:
            for check in cat.all_sanity:
                if not check.parent:
                    result.append(check)
        return result

    def list_children(self, list_parent):
        """
        Return the list of all children of a list of parent check
        :param list list_parent: a list of check
        """
        result = []
        for parent in list_parent:
            result.append(self.family_tree[parent])
        return result

    def get_a_sanity_check(self, name):
        """
        Return the sanity check associated to name
        :param str name: name of a sanity check
        """
        result = None
        for cat in self.categories:
            if cat.get_a_sanity_check(name):
                result = cat.get_a_sanity_check(name)
        return result

    def parent_initial_state(self, child_name):
        """
        Return the initial state of the check's parent
        :param str child_name: name of a sanity check
        """
        child = self.get_a_sanity_check(child_name)
        parent = self.get_a_sanity_check(child.parent)
        if parent:
            return parent.initial_state

    def get_parent_object(self, child_name):
        """
        Return the check object parent
        :param str child_name: name of a sanity check
        """
        child = self.get_a_sanity_check(child_name)

        if child.parent:
            return self.get_a_sanity_check(child.parent)

    def run(self):
        """
        Launch all Sanity checks
        """
        for item in self.categories:
            item.run(self.set_list)

    def create_all_ordered_check(self):
        """
        Initialize ordered_checks with the list of all sanity check with a specific order :
        first all sanity without parent then parent sanity before her children
        """
        self.ordered_checks = self.list_have_no_parent()
        all_parents = list(self.family_tree.keys())
        parents_already_check = []
        list_children = self.list_children(all_parents)
        while len(all_parents) != len(parents_already_check):
            for item in all_parents:
                if item not in list_children and item not in parents_already_check:
                    # check if the current item has a parent
                    if item not in self.ordered_checks:
                        self.ordered_checks.append(item)
                    for child in self.family_tree[item]:
                        if child not in self.ordered_checks:
                            self.ordered_checks.append(child)

                    parents_already_check.append(item)
                    list_children = self.list_children(
                        list(set(self.family_tree.keys()) - set(parents_already_check)))
                    break
        return self.ordered_checks


class Category:
    """
    Define a sanity check category
    """

    def __init__(self):
        self.name = None
        self.all_sanity = []
        self.priority = None
        self.description = None
        self.input = None

    def initialization_from_json(self, name, priority, description, set_input):
        """
        Is used to initialize all attributes from the json source file
        """
        self.name = name
        self.priority = priority
        self.description = description
        self.input = set_input

    def run(self, set_list):
        """
        Launch all sanity_check of this category
        """
        log = ""
        for check in self.all_sanity:
            log = log + check.run_function(set_list)
        return log

    def get_a_sanity_check(self, name):
        """
        Return a sanity_check from its name
        """
        result = None
        for check in self.all_sanity:
            if check.name == name:
                result = check
        return result

    def get_result_dict(self):
        """
        Return a dict : key is sanity check name, value is sanity check's state of result
        """
        result = {}
        for check in self.all_sanity:
            if check.result.state == State.INIT:
                result[check.name] = None
            else:
                result[check.name] = check.result.state
        return result


class SanityCheck:
    """
    Define a sanity check
    """

    def __init__(self):
        self.name = None
        self.parent = None
        self.priority = None
        self.functions = {}
        self.description = None
        self.set_name = None
        self.set_input = None
        self.mandatory = None
        self.initial_state = None
        self.result: Optional[SanityCheckResult] = None
        self.reset_result()

    def initialization_from_json(self, name, parent, priority, functions, description,
                                 set_name, set_input, mandatory, initial_state):
        """
        Is used to initialize all attributes from the json source file
        """
        self.name = name
        self.parent = parent
        self.priority = priority
        self.functions = functions
        self.description = description
        self.set_name = set_name
        self.set_input = set_input
        self.mandatory = mandatory
        self.initial_state = initial_state

    def launch_function(self, name, argument):
        """
        Launch and execute a function
        :param name: str define which function was use
        :param argument: SetList or list useful to execute the function
        """
        import importlib
        line = self.functions[name]
        mod_name, func_name = line.rsplit(".", 1)
        mod = importlib.import_module(mod_name)
        func = getattr(mod, func_name)
        self.result = func(argument)

    def run_function(self, set_list):
        """
        Run the default function and do additional treatment
        :param SetList set_list: useful to get mandatory set
        """
        try:
            self.launch_function("default", set_list)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.result.message = "Error when executing {}: {}".format(self.name, e)
            self.result.state = State.ERROR
            return

        if self.set_name != "":
            try:
                set_list.add_a_set(self.set_name, self.result.found_items)
            except Exception as e:
                # TODO: Do not use directly logging to log, use logging.getLogger
                logging.warning("Cannot add new set: {}".format(e))

    def run_fix_function(self, set_list):
        """
        Run the fix function and do additional treatment
        :param SetList set_list: useful to get mandatory set
        :param list selected: all elements to be fixed
        """
        self.launch_function("fix", self.result)
        set_list.remove_a_set(self.set_name)
        self.result = SanityCheckResult(State.FIX, self.name + " has been fixed!", [])

    def reset_result(self):
        self.result = SanityCheckResult(State.INIT, "", [])

    def has_a_fix(self):
        return len(self.functions["fix"]) > 0


class SetList:
    """
    Define all set use in the sanity checks
    """

    def __init__(self, work=None, task=None):
        self.task_name = work.get_task().name()
        self.mandatory_sets = work.mandatory_sets()
        self.optional_sets = work.optional_sets()
        self.root_group = work.root_group()
        self.posing_sets = None
        if self.task_name == "Rig" or self.task_name == "Mod":
            self.posing_sets = work.posing_sets()
        self.inputs = task.inputs.mapped_items()
        self.gpu_controller = None
        if self.task_name == "Rig":
            self.gpu_controller = work.get_gpu_controller_set()
        self.root_set_name = "SANITY_CHECK"
        self.controller_names = ['*_anim']
        self.is_compound_asset = False
        if len(work.get_entity().casting) > 0:
            self.is_compound_asset = True

    def is_already_exist(self, name):
        """
        Check if name is in the set name root_set_name
        """
        if len(cmds.ls(self.root_set_name)) > 0:
            child = cmds.sets(self.root_set_name, q=True) or []
            return name in child

    def create_root(self):
        """
        Create the root set in maya with root_set_name like name
        """
        if len(cmds.ls(self.root_set_name)) == 0:
            pm.sets(name=self.root_set_name, empty=True)

    def add_a_set(self, name, elem_list):
        """
        Create or crush a set with elements content in a list
        """
        if len(elem_list) > 0:
            if self.is_already_exist(name):
                cmds.delete(name)
            self.create_root()
            neo_set = pm.sets(elem_list, name=name)
            pm.sets(self.root_set_name, add=name)
            return True
        else:
            return False

    def remove_a_set(self, name):
        if self.is_already_exist(name):
            cmds.delete(name)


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
