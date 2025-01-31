"""
BurrowProject

.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>

"""

import getpass
import logging
import os
import traceback
import json


from kabaret import flow
from kabaret.app import resources

from smks_kabaret.flow import SmksMap, SmksObject, SmksAction
from smks_studio.flow.burrow.project.set import Sets
from smks_studio.flow.burrow.project.settings import Settings
from smks_studio.flow.burrow.project.shot.film import Films
from smks_studio.flow.burrow.project.shot.film import Films
from smks_studio.flow.common.action.video import ConversionPresets
from smks_studio.flow.common.jobs.batch import Batches
from smks_studio.flow.common.project import SmksProject
from .admin import Admin, ProdTrackerClientChoice
from .asset import Assets
from .asset import Assets
from .common_resources import CommonResources
from .hook import HookScriptsMap
from .launchers import Launchers
from smks_studio.flow.burrow.project.shot.edit import Edit
from smks_studio.flow.burrow.project.asset import MultiSanityChecksJobs
from smks_studio.flow.common.file.file import TextFile


def register_work_files():
    """
    Register default Work Types
    """
    from smks_studio.flow.common.task.product_task import ProductTask
    from .asset.shading import MayaShadingWork
    from .asset.rig import MayaRigWork
    from .asset.mod import MayaModWork
    from .shot.anim import MayaAnimWork
    from .shot.lighting import MayaLightingWork
    from .shot.comp import NukeWork

    ProductTask.register_work_file_class(MayaRigWork)
    ProductTask.register_work_file_class(MayaModWork)
    ProductTask.register_work_file_class(MayaShadingWork)
    ProductTask.register_work_file_class(MayaAnimWork)
    ProductTask.register_work_file_class(MayaLightingWork)
    ProductTask.register_work_file_class(NukeWork)


def register_products():
    """
    Register default Product Types
    """
    from smks_studio.flow.common.task.product_task import ProductTask
    from .asset.rig import MayaAnimActor, MayaGPUActor, MayaGPUCacheActor
    from .asset.shading import MayaRenderActor

    ProductTask.register_product_file_class(MayaAnimActor)
    ProductTask.register_product_file_class(MayaRenderActor)
    ProductTask.register_product_file_class(MayaGPUActor)
    ProductTask.register_product_file_class(MayaGPUCacheActor)


class ProductsReferences(SmksMap):

    @classmethod
    def mapped_type(cls):
        return SmksObject


class ActivateSanityChecks(SmksAction):

    project = flow.Parent()

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.sanity_check_data = {}
        self.sanity_check_name_to_widget = {}

        sanity_check_json = resources.get("json", "sanity_check")
        with open(sanity_check_json, 'r') as fd:
            content = fd.read()
        try:
            original_sanity_check_json = json.loads(content)
        except Exception as e:
            print("Error loading sanity_check.json: {}".format(e))
            original_sanity_check_json = {}
        
        self.original_sanity_check_data = original_sanity_check_json.get("sanity_checks")
        self.original_categories = original_sanity_check_json.get("category")

        self.task_list = []
        for category in self.original_categories:
            self.task_list.extend([task for task in category.get("tasks") if task not in self.task_list])
        self.current_task = self.task_list[0]

    def needs_dialog(self):
        return False
    
    def load_sanity_check_data(self):
        self.sanity_check_data = self.project.get_project_sanity_check_settings()

        # Populate dict from original sanity_check.json the first time
        if not self.sanity_check_data:
            self.sanity_check_data = {}
            for task in self.task_list:
                self.sanity_check_data[task] = {}

                for sanity_check in self.original_sanity_check_data:
                    if sanity_check.get("name") not in self.sanity_check_data[task]:
                        vals = {"checked": sanity_check.get("initial_state"), 
                                "category": sanity_check.get("category"),
                                "tasks": sanity_check.get("tasks"),
                                "children": []}
                        self.sanity_check_data[task][sanity_check.get("name")] = vals
                    else:
                        self.sanity_check_data[task][sanity_check.get("name")]["checked"] = sanity_check.get("initial_state")
                        self.sanity_check_data[task][sanity_check.get("name")]["category"] = sanity_check.get("category")
                        self.sanity_check_data[task][sanity_check.get("name")]["tasks"] = sanity_check.get("tasks")

                    if sanity_check.get("parent"):
                        if sanity_check.get("parent") in self.sanity_check_data[task]:
                            self.sanity_check_data[task][sanity_check.get("parent")]["children"].append(sanity_check.get("name"))
                        else:
                            self.sanity_check_data[task][sanity_check.get("parent")] = {"children": [sanity_check.get("name")]}


    def update_check_state(self, check_label, check_state, recurse=True):
        # Recursively update checkbox widget and its children to the given state
        widget = self.sanity_check_name_to_widget.get(check_label)
        widget.setChecked(check_state)
        self.sanity_check_data[self.current_task][check_label]["checked"] = check_state

        if recurse:
            for child in self.sanity_check_data[self.current_task][check_label]["children"]:
                self.update_check_state(child, check_state)

        self.project.set_project_sanity_check_settings(self.sanity_check_data)
    
    def update_check_states_for_task(self, text):
        # Callback from changing task in combobox, update checkstates of all sanity checks
        self.current_task = text
        for sanity_check, widget in self.sanity_check_name_to_widget.items():
            widget.recurse = False  # A bit hacky, forces this to just be a UI update and not recursively update children
            widget.show()
            widget.setChecked(self.sanity_check_data[self.current_task][sanity_check]["checked"])
            if self.current_task not in self.sanity_check_data[self.current_task][sanity_check]["tasks"]:
                widget.hide()
            widget.recurse = True

    def reset_defaults(self):
        # Reset sanity check activation settings to those in original sanity_check.json
        for sanity_check, widget in self.sanity_check_name_to_widget.items():
            initial_state = True
            for sc in self.original_sanity_check_data:
                if sc.get("name") == sanity_check:
                    initial_state = sc["initial_state"]
            widget.setChecked(initial_state)
            self.sanity_check_data[self.current_task][sanity_check]["checked"] = initial_state

        self.project.set_project_sanity_check_settings(self.sanity_check_data)

    def build_dialog(self):
        from qtpy import QtWidgets
        from smks_studio.flow.burrow.project.sanity_check_management import SanityCheckBoxWidget

        self.dialog = QtWidgets.QDialog(self.root().session().main_window_manager.main_window)
        categories_to_layouts = {}

        # Organize sanity check widgets into different categories
        for category in self.original_categories:
            subwidget = QtWidgets.QWidget(self.dialog)
            subwidget.setObjectName("outerWidget")
            subwidget.setStyleSheet("QWidget#outerWidget{ border: 1px solid gray }")
            subwidget_layout = QtWidgets.QVBoxLayout()
            subwidget.setLayout(subwidget_layout)

            label = QtWidgets.QLabel(category.get("name"))
            label.setStyleSheet("font-size: 14px; font-weight: bold; background-color: #9e434c")
            subwidget_layout.addWidget(label)
            categories_to_layouts[category.get("name")] = (subwidget, subwidget_layout)

        main_layout = QtWidgets.QGridLayout(self.dialog)
        title = QtWidgets.QLabel("Sanity Check Activations {}".format(self.project.name()))
        title.setStyleSheet("font-size: 18px")
        main_layout.addWidget(title, 0, 0)

        task_combo_box = QtWidgets.QComboBox()
        for task in self.task_list:
            task_combo_box.addItem(task)
        task_combo_box.setCurrentIndex(self.task_list.index(self.current_task))
        task_combo_box.currentTextChanged.connect(self.update_check_states_for_task)
        main_layout.addWidget(task_combo_box, 0, 1)

        reset_to_json_button = QtWidgets.QPushButton("Reset Defaults")
        reset_to_json_button.clicked.connect(self.reset_defaults)
        main_layout.addWidget(reset_to_json_button, 0, 2)

        for sc, data in self.sanity_check_data[self.current_task].items():
            check = SanityCheckBoxWidget(sc, data, self)
            if self.current_task not in data["tasks"]:
                check.hide()
            self.sanity_check_name_to_widget[sc] = check
            categories_to_layouts[data.get("category")][1].addWidget(check)

        counter = 0
        for widget,layout in categories_to_layouts.values():
            layout.addItem(QtWidgets.QSpacerItem(20, 40,  QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding))
            main_layout.addWidget(widget, 1, counter)
            counter += 1

    def run(self, button):
        self.load_sanity_check_data()
        self.build_dialog()
        self.dialog.show()


class BurrowProject(SmksProject):
    """
    Burrow home page, it is mainly a list of assets and films with some settings.

    To initialize it, please refer to this page
    https://www.notion.so/supamonks/Burrow-2231f19a01604014bf07dca45588d433
    """
    open = flow.Child(Launchers).ui(hidden=True)

    products = flow.Child(ProductsReferences).ui(hidden=True)
    assets = flow.Child(Assets).ui(expanded=True, show_filter=True, columns_width=(25, 8, 8, 15, 15, 8),
                                   default_height=250, auto_fit=False)  # type: Assets

    sets = flow.Child(Sets).ui(expanded=True, show_filter=True, default_height=150)

    films = flow.Child(Films).ui(expanded=True, show_filter=True)
    common_resources = flow.Child(CommonResources)  # type: CommonResources
    sanity_checks_results = flow.Child(TextFile)
    sanity_checks_batch_jobs = flow.Child(MultiSanityChecksJobs)
    sanity_checks_activation_settings = flow.DictParam().ui(hidden=True)

    with flow.group('Admin'):
        sanity_checks_activation_dialog = flow.Child(ActivateSanityChecks).ui(label="Manage Sanity Check Activations")
        batches = flow.Child(Batches).ui(hidden=True).ordered(100)  # type: Batches
        conversion_presets = flow.Child(ConversionPresets).ordered(100)  # type: ConversionPresets
        settings = flow.Child(Settings).ui(label="Film Settings").ordered(100) # type: Settings
        admin = flow.Child(Admin) .ui(label="Project Administration").ordered(100) # type: Admin

    def __init__(self, parent, name):
        super(BurrowProject, self).__init__(parent, name)

        self._prod_tracker_attempt = 0
        try:
            # The ProjectRoot (self.root()) is the first thing initialized when opening a project
            # This is the one which instantiate the BurrowProject and at this point
            # it has not the _project attribute yet. So we manually define this attribute to get
            # the update_current_user_tasks working (it need a well-initialized root).
            if not self.root().project():
                self.root()._set_project(self)
        except AttributeError:  # TODO: is this try/except necessary ?
            import traceback
            self.logger.debug(traceback.format_exc())
        else:
            self.update_current_user_tasks()

        register_work_files()
        register_products()

    def set_project_sanity_check_settings(self, dict):
        self.sanity_checks_activation_settings.set(dict)

    def get_project_sanity_check_settings(self):
        return self.sanity_checks_activation_settings.get()
    
    def get_default_bank(self):
        return self.common_resources

    def get_default_settings(self):
        return self.settings

    def get_user_away_path(self):
        return os.path.join(
            self.path(),
            "Users",
            self.root().session().cmds.Flow.current_user()["account_name"]
        )

    def get_settings(self):
        return self.settings

    def get_launcher_actions_oid(self):
        return self.open.oid()

    def production_tracker_client(self, auto_connect=True):
        """
        return the object which manage the interaction with the production tracker

        :param auto_connect: connect with the production tracker if not connected yet
        :rtype: smks_studio.flow.common.prod_trackers.ProdTrackerClient
        """
        production_tracker = self.admin.production_tracker.system

        if production_tracker.get() == ProdTrackerClientChoice.NONE:
            return None

        if production_tracker.get() == ProdTrackerClientChoice.AQUARIUM:
            # Aquarium isn't implemented yet
            client = self.admin.production_tracker.aquarium
            if self._prod_tracker_attempt < 2:
                logging.getLogger('kabaret.smks_studio').error("Production tracker Aquarium is not implemented yet.")
                self._prod_tracker_attempt += 1
            return client
        else:
            client = self.admin.production_tracker.kitsu

        if self._prod_tracker_attempt < 1 and auto_connect and not client.is_connected():
            try:
                client.connect()
            except Exception as e:
                self._prod_tracker_attempt += 1
                logging.getLogger('kabaret.smks_studio').warning(
                    "Could not connect to production tracker: {}".format(
                        e,
                        exc_info=e
                    )
                    )
            else:
                statuses = self.admin.task_statuses
                relations = statuses._mng.relations()
                for param in relations:
                    if isinstance(param, flow.Param):
                        value = getattr(statuses, param.name)
                        client.ensure_status_exists(value.get())
        return client

    def dispatcher(self):
        """
        return the object which manage the interaction with the dispatcher
        :rtype: smks_studio.flow.common.dispatcher.Dispatcher
        """
        client = self.admin.dispatcher.deadline
        return client

    def initialize_project(self, progress_visitor=None):
        self.admin.versioning_system.system.set("Versa")
        self.admin.versioning_system.versa_system.initialize()
        super(BurrowProject, self).init_folders()
        self.common_resources.publish_all("Initialize Project", True)

    def update_current_user_tasks(self):
        return
        # TODO: TOO LONG
        client = self.production_tracker_client()
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            pass
        else:
            user = self.get_user(current_user["name"])
            existing = user.assigned_tasks.mapped_items()
            existing = dict((item._prod_tracker_id.get(), item) for item in existing)
            for task_id, task in client.get_current_user_tasks().items():
                task_object = None
                if task_id in existing:
                    del existing[task_id]
                if task['is_from_shot']:
                    try:
                        task_object = self.shots.get_mapped(task['parent_name'].lower())
                    except flow.MappedNameError:
                        pass
                else:
                    try:
                        task_object = self.assets.get_mapped(task['parent_name'])
                    except flow.MappedNameError:
                        pass
                if task_object:
                    try:
                        task_object = task_object.get_task(task['name'])
                    except Exception as e:
                        logging.getLogger('kabaret.smks_studio.prod_tracker').debug(str(e))
                    else:
                        task_object.assigned.assign(user)
                        task_object.status.set(task['status'])
            for prod_id, task in existing.items():
                task.assigned.reset()

    def versioning_system(self):
        """
        return the object which manage the interaction with the versioning system

        :rtype: smks_studio.flow.common.file.versioning.VersioningSystem
        """
        system_choice = self.admin.versioning_system.system
        if system_choice.get() == system_choice.VERSA:
            return self.admin.versioning_system.versa_system
        return self.admin.versioning_system.reversion_system

    def get_work_path(self):
        return self.path_dirname()

    def get_assets_path(self):
        return self.assets.path()

    def get_shots_path(self):
        return self.shots.path()

    def can_ingest_clip_from_nomenclature(self, nomenclature):
        project_name = nomenclature["project_name"]
        film_name = nomenclature["film_name"]
        sequence_name = nomenclature["sequence_name"]
        shot_name = nomenclature["shot_name"]

        # Checking if clip is related to this film
        if not project_name == self.name():
            return (False,
                    f"Project name " f"'{project_name}' is not matching '{self.root().project().name()}' "
                    f"for clip '{shot_name}'")

        if not film_name:
            return False, f"Film name is empty for clip '{film_name}'"

        if not sequence_name:
            return False, f"Sequence name is empty for clip '{sequence_name}'"

        if not shot_name:
            return False, f"Shot name is empty for clip '{shot_name}'"

        return True, ""


