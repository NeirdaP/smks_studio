import json
import logging

from typing import Optional
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State, \
    that_is_only_in_list1

try:
    import maya.cmds as cmds
    import pymel.core as pm
except ImportError:
    cmds = pm = None


"""All functions use as sanity check model."""


class SanityCheckModel:

    def __init__(self, work, task):
        """Define useful information for Sanity check app.

        :param work: Context used to get work information
        :param task: Context used to get task information
        """
        self.categories = []  # type: list[Category]
        self.set_list = SetList(work, task)
        self.work = work
        self.task_name = work.get_task().name()
        self.family_tree = {}
        self.ordered_checks = []

    def load(self, path_file):
        """Transform Json file to category and sanity check objects.

        :param str path_file: The absolute path to json source file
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
                                                  item["description"])

                self.categories.append(category)

        # Fill categories with sanity check
        for item in content.get('sanity_checks', []):
            if self.task_name in item["tasks"]:
                sanity_check = SanityCheck()

                # Check if current context should exclude this sanity check
                exclude_context = self.check_context_exclusion(item.get("exclude_contexts") or [], 
                                                               self.work.root().project().name().lower(), 
                                                               self.task_name.lower(), self.work._asset)
                sanity_check.initialization_from_json(item["name"],
                                                      item["parent"],
                                                      item["functions"],
                                                      item["description"],
                                                      item["set_name"],
                                                      item["mandatory"],
                                                      False if exclude_context else item["initial_state"])                

                self.add_sanity_check_by_category(sanity_check, item["category"])

        self.create_family_tree()
        self.create_all_ordered_check()

    def check_context_exclusion(self, contexts, project_name, task_name, asset):
        """
        Given the exclusion contexts from the json, determine if any matches the current context. 
        Currently compare contexts by comparing project name, task name, and asset tags
        :param list [dict] contexts: List of dictionaries specifying contexts 
        :param str project_name: Current project
        :param str task_name: Current task
        :param Asset asset: Current asset
        """
        exclude_context = None
        asset_tags = asset.get_tags()
        for context in contexts:
            if context.get("project").lower() == project_name:
                if context.get("tasks") and (task_name not in context.get("tasks")):
                    continue
                if context.get("tags") and (not (any (item in asset_tags for item in context.get("tags")))):
                    continue
                exclude_context = True
                break
        return exclude_context
    
    def add_sanity_check_by_category(self, sanity_check, category_name):
        """Add a new sanity check in the correct category.

        :param Object sanity_check: Sanity-check object
        :param str category_name: Category name
        """
        for item in self.categories:
            if item.name == category_name:
                item.all_sanity.append(sanity_check)

    def create_family_tree(self):
        """Create a dict containing the parent checks as keys and a list of all their children
        as values.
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
        """Create a list of all the check that doesn't have parent.
        """
        result = []

        for cat in self.categories:
            for check in cat.all_sanity:
                if not check.parent or check.parent not in cat.all_sanity:
                    result.append(check)

        return result

    def list_children(self, list_parent):
        """Return a list of all children.

        :param list list_parent: The list of parent check
        """
        result = []

        for parent in list_parent:
            result.append(self.family_tree[parent])

        return result

    def get_a_sanity_check(self, name):
        """Return the sanity check associated to the given name.

        :param str name: Name of the sanity check
        """
        result = None

        for cat in self.categories:
            if cat.get_a_sanity_check(name):
                result = cat.get_a_sanity_check(name)

        return result

    def parent_initial_state(self, child_name):
        """Return the initial state of the check's parent.

        :param str child_name: Name of the child check
        """
        child = self.get_a_sanity_check(child_name)
        parent = self.get_a_sanity_check(child.parent)

        if parent:
            return parent.initial_state

    def get_parent_object(self, child_name):
        """Return the object of the parent check.

        :param str child_name: Name of the child check
        """
        child = self.get_a_sanity_check(child_name)

        if child.parent:
            return self.get_a_sanity_check(child.parent)

    def run(self):
        """Launch all sanity checks
        """
        for item in self.categories:
            item.run(self.set_list)

    def create_all_ordered_check(self):
        """Generate a list of all sanity checks in a specific order :
        1. All checks that doesn't have parent
        2. All checks that does have parent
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

    def __init__(self):
        """Define a category object.
        """
        self.name = None
        self.all_sanity = []  # type: list[SanityCheck]
        self.description = None

    def initialization_from_json(self, name, description):
        """Initialize all attributes from the json source file.

        :param str name: The attribute 'name' of the category
        :param str description: The attribute 'description' of the category
        """
        self.name = name
        self.description = description

    def run(self, set_list):
        """Launch all sanity checks of this category object.

        :param SetList set_list: Useful to get mandatory set
        """

        for check in self.all_sanity:
            check.run_function(set_list)

    def get_a_sanity_check(self, name):
        """Get a sanity check based on its name.

        :param str name: Name of the check
        """
        result = None

        for check in self.all_sanity:
            if check.name == name:
                result = check

        return result

    def get_result_dict(self):
        """Get all the checks in a dict with their names as key and their state as value.
        """
        result = {}

        for check in self.all_sanity:
            if check.result.state == State.INIT:
                result[check.name] = None
            else:
                result[check.name] = check.result.state

        return result


class SanityCheck:

    def __init__(self):
        """Define a check object.
        """
        self.name = None
        self.parent = None
        self.functions = {}
        self.description = None
        self.set_name = None
        self.mandatory = None
        self.initial_state = None
        self.result: Optional[SanityCheckResult] = None
        self.reset_result()

    def initialization_from_json(self, name, parent, functions, description,
                                 set_name, mandatory, initial_state):
        """Initialize all attributes from the json source file.

        :param str name: The attribute 'name' of the check
        :param str parent: The attribute 'parent' of the check
        :param str function: The attribute 'function' of the check
        :param str description: The attribute 'description' of the check
        :param str set_name: The attribute 'set_name' of the check
        :param bool mandatory: The attribute 'mandatory' of the check
        :param bool initial_state: The attribute 'initial_state' of the check
        """
        self.name = name
        self.parent = parent
        self.functions = functions
        self.description = description
        self.set_name = set_name
        self.mandatory = mandatory
        self.initial_state = initial_state

    def launch_function(self, name, argument):
        """Launch and execute a check function.

        :param str name: Define which function is used ('default' or 'fix')
        :param SetList argument: Useful to execute the function
        """
        import importlib

        line = self.functions[name]
        mod_name, func_name = line.rsplit(".", 1)
        mod = importlib.import_module(mod_name)
        func = getattr(mod, func_name)
        self.result = func(argument)

    def run_function(self, set_list):
        """Run the 'default' function and do additional treatments.

        :param SetList set_list: Useful to get mandatory set
        """
        try:
            self.launch_function("default", set_list)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.result.message = "Error when executing {}: {}".format(self.name, e)
            self.result.state = State.ERROR

            return

        if len(self.result.found_items) > 0 and self.set_name != "":
            try:
                set_list.add_a_set(self.set_name, self.result.found_items)
            except Exception as e:
                # TODO: Do not use directly logging to log, use logging.getLogger
                logging.warning("Cannot add new set: {}".format(e))

    def run_fix_function(self, set_list):
        """Run the 'fix' function and do additional treatments.

        :param SetList set_list: Useful to get mandatory set
        """
        self.launch_function("fix", self.result)
        set_list.remove_a_set(self.set_name)
        self.result = SanityCheckResult(State.FIX, self.name + " has been fixed!", [])
        self.run_function(set_list)

    def reset_result(self):
        self.result = SanityCheckResult(State.INIT, "", [])

    def has_a_fix(self):
        return len(self.functions["fix"]) > 0


class SetList:

    def __init__(self, work=None, task=None):
        """Define all set use in the sanity checks.

        :param work: Context used to get work information
        :param task: Context used to get task information
        """
        self.work = work
        self.task = task
        self.task_name = work.get_task().name()
        self.mandatory_sets = work.mandatory_sets()
        self.optional_sets = work.optional_sets()
        self.root_group = work.root_group()
        self.posing_sets = None
        self.inputs = task.inputs.mapped_items()
        self.gpu_controller = None
        self.root_set_name = "SANITY_CHECK"
        self.controller_names = ['*_anim']
        self.is_compound_asset = False

        if self.task_name == "Rig" or self.task_name == "Mod":
            self.posing_sets = work.posing_sets()

        if self.task_name == "Rig":
            self.gpu_controller = work.get_gpu_controller_set()

        if len(work.get_entity().casting) > 0:
            self.is_compound_asset = True

    def is_already_exist(self, name):
        """Check if a set is contained the root selection set.

        :param str name: Selection set name
        """
        if len(cmds.ls(self.root_set_name)) > 0:
            child = cmds.sets(self.root_set_name, q=True) or []

            return name in child

    def create_root(self):
        """Create the Maya root selection set.
        """
        if len(cmds.ls(self.root_set_name)) == 0:
            pm.sets(name=self.root_set_name, empty=True)

    def add_a_set(self, name, elem_list):
        """Create a new selection set using the given elements as a list.
        Delete the selection set if it already exists.

        :param str name: Selection set name
        :param list elem_list: List of elements that will be used to create the new set
        """
        if len(elem_list) > 0:
            if self.is_already_exist(name):
                cmds.delete(name)

            self.create_root()
            list_error = []
            for item in elem_list:
                attr = item + ".intermediateObject"
                if pm.getAttr(attr):
                    list_error.append(item)
            list_to_save = that_is_only_in_list1(elem_list, list_error)
            if len(list_to_save) > 0:
                cmds.sets(list_to_save, name=name)
                pm.sets(self.root_set_name, add=name)

            return True
        else:
            return False

    def remove_a_set(self, name):
        if self.is_already_exist(name):
            cmds.delete(name)


class SanityCheckResult:

    def __init__(self, state, message, found_items):
        """Generate all the result data at checks launch.

        :param State state: The status of a launched check
        :param str message: Message of a launched check
        :param list found_items: List of all the problematic items found at launch
        """
        self.state = state
        self.message = message
        self.found_items = found_items
