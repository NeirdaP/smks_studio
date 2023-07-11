import json
import logging


class SanityCheckModel:
    """
    Define usefull information for Sanity check app.
    """

    def __init__(self, work, task):
        self.categories = []
        self.mandatory_sets = work.mandatory_sets()
        self.optional_sets = work.optional_sets()
        self.root_group = work.root_group()
        self.inputs = task.inputs.mapped_items()
        self.task = work.get_task().name()
        self.root_set_name = "SANITY_CHECK"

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
            if self.task in item["tasks"]:
                category = Category()
                category.initialization_from_json(item["name"], item["priority"],
                                                  item["default_log"], item["set_output"],
                                                  item["input"], item["initial_state"])
                self.categories.append(category)
        # Fill categories with sanity check
        for item in content.get('sanity_checks', []):
            if self.task in item["tasks"]:
                sanity_check = SanityCheck()
                sanity_check.initialization_from_json(item["name"], item["parent"],
                                                      item["priority"], item["function"],
                                                      item["default_log"], item["set_output"],
                                                      item["input"], item["fix_function"],
                                                      item["selection_tool"], item["initial_state"])
                if not self.add_sanity_check_by_category(sanity_check, item["category"]):
                    print("Error : {name} doesn't match any category. "
                          "Please check the source file.".format(name=item["name"]))
        self.display()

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


class SanityCheck:
    """
    Define a sanity check
    """

    def __init__(self):
        self.name = None
        self.parent = None
        self.priority = None
        self.function = None
        self.default_log = None
        self.set_output = None
        self.input = None
        self.fix_function = None
        self.selection_tool_set = None
        self.initial_state = None

    def initialization_from_json(self, name, check_parent, priority, function, default_log,
                                 set_output, input_set, fix_function, selection_tool_set,
                                 initial_state):
        """
        Is used to initialize all attributes from the json source file
        """
        self.name = name
        self.parent = check_parent
        self.priority = priority
        self.function = function
        self.default_log = default_log
        self.set_output = set_output
        self.input = input_set
        self.fix_function = fix_function
        self.selection_tool_set = selection_tool_set
        self.initial_state = initial_state

    def get_name(self):
        return self.name

    def is_check_by_default(self):
        return self.initial_state
