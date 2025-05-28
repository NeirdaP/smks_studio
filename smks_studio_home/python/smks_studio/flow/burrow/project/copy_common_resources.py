import shutil
import threading

from qtpy import QtWidgets, QtCore

from qt_utils import message_box
from qt_utils.tool_widget import SettingsWidget

from smks_studio.flow.burrow import api
from smks_studio.gui.progress_bar import SmksProgressBar
from smks_studio.utils import color as color_utils


class CopyCommonResources(SettingsWidget):
    
    def __init__(self, current_project, parent=None):
        super().__init__(parent, QtCore.Qt.Window)
        api.session.create_session(
            "BDD_redis.supamonks.lan",
            "6379",
            "SMKS",
            "0",
            "",
            "Lividly=Shimmy9=Skincare"
        )
        self.current_project = current_project
        self.setLayout(QtWidgets.QVBoxLayout())
        self.setWindowTitle("Copy Common Resources")
        self.project_choice = self.add_combo_box("Project", api.project.get_all_projects_names())
        self.texturing_base_file = self.add_check_box("Texturing Base File")
        self.substance_export_preset = self.add_check_box("Substance Export Preset")

        # Groups
        self.aov_library = self.add_group("Aov Library", checkable=True)
        self.render_settings = self.add_group("Render Settings", checkable=True)
        self.render_layers_library = self.add_group("Render Layers Library", checkable=True)
        self.hook_scripts = self.add_group("Hook Scripts", checkable=True)
        self.library = self.add_group("Library")
        self.textures_lib = self.library.add_group("Textures Lib", checkable=True)
        self.anim = self.library.add_group("Anim", checkable=True)

        self.fill_groups_from_project()
        self.project_choice.currentTextChanged.connect(self.fill_groups_from_project)

        self.run_button = QtWidgets.QPushButton("Copy")
        self.run_button.clicked.connect(self.run)
        self.layout().addWidget(self.run_button)

    def fill_groups_from_project(self):
        """
        Fills all groups with current project's content
        """
        self.remove_all_groups_widgets()

        try:
            project = api.project.get_project(self.project_choice.currentText())
        except api.exception.ProjectNotFoundException:
            return

        try:
            common_resources = project.common_resources
        except AttributeError:
            return

        for group, kabaret_map in zip(
            (
                self.aov_library,
                self.render_settings,
                self.render_layers_library,
                self.hook_scripts
            ),
            (
                common_resources.aov_library,
                common_resources.render_settings,
                common_resources.render_layers_library,
                common_resources.hook_scripts
            )
        ):
            for name in kabaret_map.mapped_names():
                group.add_check_box(name)

    def remove_all_groups_widgets(self):
        """
        Removes all widgets contained in all groups
        """
        for group in (
            self.aov_library,
            self.render_settings,
            self.render_layers_library,
            self.hook_scripts,
        ):
            while group.layout().count():
                child = group.layout().takeAt(0)
                if child.widget():
                    child.widget().deleteLater()

    def run(self):
        source_project = self.get_source_project()
        if not source_project:
            message_box.show_message_box(
                text=f"Project '{self.project_choice.currentText()}' is not valid",
                parent=self
            )
            return

        progress_bar = SmksProgressBar(window=self, name="Copying common resources")
        threading.Thread(target=self.copy_files, args=[progress_bar]).start()

    def copy_files(self, progress_bar):
        """
        Copy all checked common resources files
        Args:
            progress_bar (SmksProgressBar): progress bar
        """
        files_to_copy = []  # relative oid of file objects to copy
        attributes_to_copy = []  # relative oif of parameter objects to copy
        results = {}
        if self.texturing_base_file.isChecked():
            files_to_copy.append("texturing_base_file")
        if self.substance_export_preset.isChecked():
            files_to_copy.append("substance_export_preset")

        for group_widget in (
                self.aov_library,
                self.render_settings,
                self.render_layers_library,
                self.hook_scripts
        ):
            if not group_widget.isChecked():
                continue

            checked_names = self.get_checked_names_from_group(group_widget)
            map_name = self.get_attr_name(self, group_widget)

            for i, name in enumerate(checked_names):
                object_oid = f"{map_name}/{name}"
                files_to_copy.append(object_oid)
                # If group widget is aov library, we also need to copy the maya scene
                if group_widget is self.aov_library:
                    files_to_copy.append(f"{object_oid}/maya_file")
                # If group widget is hook script, we need to copy 'file types' and 'when to execute' params
                if group_widget is self.hook_scripts:
                    attributes_to_copy.append(f"{object_oid}/when_to_execute")
                    attributes_to_copy.append(f"{object_oid}/file_types")

        progress_steps = len(files_to_copy) + len(attributes_to_copy)
        for i, oid in enumerate(files_to_copy):
            name = oid.split("/")[-1]
            progress_bar.set_progress(
                i+1, progress_steps
            )
            try:
                source_object, target_object = self.get_source_and_target_objects(oid)
                self.copy_source_file_to_target(source_object, target_object)
            except Exception as e:
                results[name] = f"<font color='{color_utils.ERROR_COLOR}'>{str(e)}</font>"
            else:
                results[name] = f"<font color='{color_utils.VALID_COLOR}'>Success</font>"

        for i, oid in enumerate(attributes_to_copy):
            progress_bar.set_progress(
                i+1 + len(files_to_copy), progress_steps
            )
            source_attribute, target_attribute = self.get_source_and_target_objects(oid)
            target_attribute.set(source_attribute.get())

        results_str = self.format_results(results)
        message_box.show_message_box(
            text=f"<b><font color='{color_utils.INFO_COLOR}'>Results</b>",
            informative_text=results_str,
            parent=self
        )

    def format_results(self, results):
        results_str = ""
        for name, result in results.items():
            results_str += f"<b>{name}</b> - <b>{result}</b><br>"
        return results_str

    def copy_source_file_to_target(self, source_object, target_object):
        """
        Copies source file to target file from given kabaret objects,
        Args:
            source_object (SmksObject): source object to copy
            target_object (SmksObject): target object to copy file to
        """
        source_path = source_object.path()
        target_path = target_object.path()

        target_object.add_to_versioning()
        shutil.copy(source_path, target_path)
        target_object.do_publish(
            f"Copied from project '{source_object.root().project().name()}'",
            also_validate=True
        )

    def get_source_and_target_objects(self, oid, create_target_if_missing=True):
        """
        Gets source and target objects from oid (relative to common resources)
        The source object must exist
        Args:
            oid (str): oid path relative to common resources
            create_target_if_missing (bool): If target object does not exist, creates it,
            target must have a map as parent to be created
        Returns:
            (SmksObject, SmksObject): source object, target object
        """
        return self.get_source_object(oid), self.get_target_object(oid, create_target_if_missing)

    def get_source_object(self, oid):
        """
        Args:
            oid (str): oid path relative to common resources
        Returns:
            (SmksObject): source object

        """
        source_project = self.get_source_project()
        source_object_oid = f"{source_project.common_resources.oid()}/{oid}"
        source_object = api.object.get_object(source_object_oid)

        return source_object

    def get_target_object(self, oid, create_if_missing=True):
        """
        Args:
            oid (str): oid path relative to common resources
            create_if_missing (bool): if True, creates target object if missing,
            target must have a map as parent to be successfully created
        Returns:
            (SmksObject): source object
        """
        target_project = self.current_project
        target_object_oid = f"{target_project.common_resources.oid()}/{oid}"
        try:
            target_object = api.object.get_object(target_object_oid)
        except api.exception.ObjectNotFoundException as e:
            if not create_if_missing:
                raise api.exception.ObjectNotFoundException(e)
            split_oid = target_object_oid.split("/")
            object_name = split_oid[-1]
            parent_oid = "/".join(split_oid[:-1])
            parent_object = api.object.get_object(parent_oid)
            target_object = parent_object.add(object_name)

        return target_object

    def get_source_project(self):
        """
        Gets kabaret project from chosen project in project combo box
        Returns:
            (BurrowProject): Kabaret project
        """
        source_project_name = self.project_choice.currentText()
        try:
            source_project = api.project.get_project(source_project_name)
        except api.exception.ProjectNotFoundException:
            source_project = None
        return source_project

    def get_checked_names_from_group(self, group_widget):
        """

        Args:
            group_widget (QtWidgets.QGroupBox): group widget to get checked items from

        Returns:
            (list[str]): names of checked items
        """
        checked_names = []
        for i in range(group_widget.layout().count()):
            check_box_child = group_widget.layout().itemAt(i, QtWidgets.QFormLayout.FieldRole)
            label_child = group_widget.layout().itemAt(i, QtWidgets.QFormLayout.LabelRole)
            if not check_box_child or not label_child:
                continue
            check_box_widget = check_box_child.widget()
            label_widget = label_child.widget()
            if not check_box_widget or not label_widget:
                continue
            if not check_box_widget.isChecked():
                continue
            checked_names.append(label_widget.text())

        return checked_names

    def get_attr_name(self, parent, param):
        for name, val in vars(parent).items():
            if val is param:
                return name
        return None