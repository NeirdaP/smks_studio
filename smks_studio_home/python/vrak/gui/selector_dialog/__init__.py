from qtpy import QtWidgets, QtCore

from smks_studio.vrak.entities.asset_selector import Selector_V2


class CreateSelectorDialog(QtWidgets.QDialog):

    def __init__(self, parent=None, window_flags=QtCore.Qt.Dialog):
        super(CreateSelectorDialog, self).__init__(parent, window_flags)

        self.setObjectName("Create Selector")
        self.resize(600, 200)

        self.main_layout = QtWidgets.QVBoxLayout(self)
        self.custom_pattern_option = QtWidgets.QRadioButton(self)
        self.custom_pattern_option.setChecked(True)
        self.custom_pattern_option.setText("Custom pattern")

        container = QtWidgets.QWidget(self)
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(15, 4, 4, 4)

        self.custom_pattern_frame = QtWidgets.QFrame(container)
        self.custom_pattern_frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.custom_pattern_frame.setFrameShadow(QtWidgets.QFrame.Plain)
        self.custom_pattern_frame.setLineWidth(1)

        form_layout = QtWidgets.QFormLayout(self.custom_pattern_frame)
        label = QtWidgets.QLabel(self.custom_pattern_frame)
        label.setText("Pattern")
        self.pattern_line_edit = QtWidgets.QLineEdit(self.custom_pattern_frame)
        self.pattern_line_edit.setText('*')

        form_layout.setWidget(0, QtWidgets.QFormLayout.FieldRole, self.pattern_line_edit)
        form_layout.setWidget(0, QtWidgets.QFormLayout.LabelRole, label)
        layout.addWidget(self.custom_pattern_frame)

        self.main_layout.addWidget(self.custom_pattern_option)
        self.main_layout.addWidget(container)
        
        self.from_selection_option = QtWidgets.QRadioButton(self)
        self.from_selection_option.setText("From selection")

        container = QtWidgets.QWidget(self)
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(15, 4, 4, 4)

        self.from_selection_frame = QtWidgets.QFrame(container)
        self.from_selection_frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.from_selection_frame.setFrameShadow(QtWidgets.QFrame.Plain)

        frame_layout = QtWidgets.QVBoxLayout(self.from_selection_frame)
        self.catch_vray_attributes_option = QtWidgets.QCheckBox(self.from_selection_frame)
        self.catch_vray_attributes_option.setText("Catch Vray attributes")
        self.catch_vray_attributes_option.setToolTip("Add found vray attributes in the pattern.")
        self.catch_vray_attributes_option.setChecked(True)
        frame_layout.addWidget(self.catch_vray_attributes_option)

        self.ensure_attribute_option = QtWidgets.QCheckBox(self.from_selection_frame)
        self.ensure_attribute_option.setText("Ensure attributes")
        self.ensure_attribute_option.setToolTip("Make sure selected items have the given vray attribute.")
        frame_layout.addWidget(self.ensure_attribute_option)

        self.ensure_attribute_container = QtWidgets.QWidget()
        sub_layout = QtWidgets.QHBoxLayout(self.ensure_attribute_container)
        sub_layout.setContentsMargins(20, 4, 4, 4)

        self.ensure_attribute_frame = QtWidgets.QFrame(self.ensure_attribute_container)
        self.ensure_attribute_frame.setFrameShape(QtWidgets.QFrame.Box)
        self.ensure_attribute_frame.setFrameShadow(QtWidgets.QFrame.Sunken)

        form_layout = QtWidgets.QFormLayout(self.ensure_attribute_frame)
        form_layout.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        form_layout.setLabelAlignment(QtCore.Qt.AlignLeft)

        label = QtWidgets.QLabel(self.ensure_attribute_frame)
        label.setText("Existing attributes")
        form_layout.setWidget(0, QtWidgets.QFormLayout.LabelRole, label)
        self.vray_attributes_list = QtWidgets.QListWidget(self.ensure_attribute_frame)
        form_layout.setWidget(0, QtWidgets.QFormLayout.FieldRole, self.vray_attributes_list)
        
        label = QtWidgets.QLabel(self.ensure_attribute_frame)
        label.setText("Or")
        form_layout.setWidget(1, QtWidgets.QFormLayout.LabelRole, label)
        
        label = QtWidgets.QLabel(self.ensure_attribute_frame)
        label.setText("New attribute")
        form_layout.setWidget(2, QtWidgets.QFormLayout.LabelRole, label)
        
        self.new_attribute_edit = QtWidgets.QLineEdit(self.ensure_attribute_frame)
        form_layout.setWidget(2, QtWidgets.QFormLayout.FieldRole, self.new_attribute_edit)
        sub_layout.addWidget(self.ensure_attribute_frame)
        layout.addWidget(self.from_selection_frame)
        self.main_layout.addWidget(self.from_selection_option)
        self.main_layout.addWidget(container)

        self.inverse_option = QtWidgets.QCheckBox(self)
        self.inverse_option.setText("Inverse")
        self.main_layout.addWidget(self.inverse_option)

        self.space_item = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Maximum)
        self.main_layout.addSpacerItem(self.space_item)

        self.buttonBox = QtWidgets.QDialogButtonBox(self)
        self.buttonBox.setOrientation(QtCore.Qt.Horizontal)
        self.buttonBox.setStandardButtons(QtWidgets.QDialogButtonBox.Cancel | QtWidgets.QDialogButtonBox.Ok)
        self.main_layout.addWidget(self.buttonBox)

        self.options = QtWidgets.QButtonGroup()
        self.options.addButton(self.from_selection_option)
        self.options.addButton(self.custom_pattern_option)

        self.options.buttonReleased.connect(self.update_ui)
        self.ensure_attribute_option.toggled.connect(self.update_ui)

        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)

    def set_vray_attributes_list(self, attributes):
        self.vray_attributes_list.clear()
        for attribute in set(attributes):
            item = QtWidgets.QListWidgetItem()
            item.setText(attribute)
            self.vray_attributes_list.addItem(item)
        self.vray_attributes_list.setMaximumHeight(self.vray_attributes_list.sizeHintForRow(0) *
                                                   (self.vray_attributes_list.count() + 2))
            
    def update_ui(self, button=None):
        ensure_attribute_parent = self.ensure_attribute_container.parent()
        if ensure_attribute_parent:
            layout = ensure_attribute_parent.layout()
            item_id = layout.indexOf(self.ensure_attribute_container)
            layout.takeAt(item_id)
            self.ensure_attribute_container.setVisible(False)

        self.custom_pattern_frame.setEnabled(self.custom_pattern_option.isChecked())
        try:
            import maya.cmds
        except ImportError:
            self.from_selection_option.setEnabled(False)
            self.from_selection_option.setChecked(False)
            self.from_selection_option.setText("From selection (Only available in Maya)")
        self.from_selection_frame.setEnabled(self.from_selection_option.isChecked())
        if self.from_selection_option.isChecked() and self.ensure_attribute_option.isChecked():
            self.from_selection_frame.layout().addWidget(self.ensure_attribute_container)
            self.ensure_attribute_container.setVisible(True)
        self.space_item.invalidate()
        self.adjustSize()

    def showEvent(self, event):
        super(CreateSelectorDialog, self).showEvent(event)
        self.update_ui()

    def ensure_vray_attributes(self, maya_objects):
        items = self.vray_attributes_list.selectedItems()
        if items:
            vray_attribute = items[0].text()
        else:
            vray_attribute = self.new_attribute_edit.text().strip()
        if not vray_attribute:
            return

        invalid = Selector_V2.check_vray_attribute(vray_attribute, maya_objects)
        if not invalid:
            return

        message = 'These objects does not have vray attributes containing %r:' % str(vray_attribute)
        message += '<br/>\n - '.join([' '] + invalid)
        message += '<br/>\nShould we change their attributes ?'
        result = QtWidgets.QMessageBox.question(self, "Create Pattern", message,
                                                QtWidgets.QMessageBox.No | QtWidgets.QMessageBox.Yes |
                                                QtWidgets.QMessageBox.Cancel)
        if result == QtWidgets.QMessageBox.Cancel:
            raise RuntimeError("Aborted.")
        if result == QtWidgets.QMessageBox.Yes:
            Selector_V2.set_vray_attribute(invalid, vray_attribute)

    def process_pattern(self, material_name):
        if self.from_selection_option.isChecked():
            if self.ensure_attribute_option.isChecked():
                import maya.cmds

                selections = maya.cmds.ls(transforms=True, selection=True, long=True) or []
                self.ensure_vray_attributes(selections)
            result = Selector_V2.get_pattern_from_selection(self.catch_vray_attributes_option.isChecked())
        else:
            result = self.pattern_line_edit.text().strip()
        return 'not (%s)' % result if self.inverse_option.isChecked() else result


class ExtendedCreateSelectorDialog(CreateSelectorDialog):
    
    def __init__(self, parent=None, flags=QtCore.Qt.Dialog):
        super(ExtendedCreateSelectorDialog, self).__init__(parent, flags)

        buttons_item = self.main_layout.takeAt(self.main_layout.count() - 1)
        space_item = self.main_layout.takeAt(self.main_layout.count() - 1)
        inverse_item = self.main_layout.takeAt(self.main_layout.count() - 1)

        self.vsl_load_items = dict()

        self.use_vray_targeting_option = QtWidgets.QRadioButton(self)
        self.use_vray_targeting_option.setText("From VSL targeting")
        self.use_vray_targeting_option.setToolTip("Read targeting defined in VSL scene.")
        self.main_layout.addWidget(self.use_vray_targeting_option)

        self.use_vray_targeting_container = QtWidgets.QWidget()
        sub_layout = QtWidgets.QHBoxLayout(self.use_vray_targeting_container)
        sub_layout.setContentsMargins(20, 4, 4, 4)

        self.use_vray_targeting_frame = QtWidgets.QFrame(self.use_vray_targeting_container)
        self.use_vray_targeting_frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.use_vray_targeting_frame.setFrameShadow(QtWidgets.QFrame.Plain)

        form_layout = QtWidgets.QFormLayout(self.use_vray_targeting_frame)
        form_layout.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        form_layout.setLabelAlignment(QtCore.Qt.AlignLeft)

        label = QtWidgets.QLabel(self.use_vray_targeting_frame)
        label.setText("VSL scene")
        form_layout.setWidget(0, QtWidgets.QFormLayout.LabelRole, label)
        self.vsl_scenes_list = QtWidgets.QListWidget(self.use_vray_targeting_frame)
        form_layout.setWidget(0, QtWidgets.QFormLayout.FieldRole, self.vsl_scenes_list)

        sub_layout.addWidget(self.use_vray_targeting_frame)
        self.main_layout.addWidget(self.use_vray_targeting_container)

        self.use_hypershade_targeting_option = QtWidgets.QRadioButton(self)
        self.use_hypershade_targeting_option.setText("From selection material")
        self.use_hypershade_targeting_option.setToolTip("Target all maya objects which use this shader.")
        self.main_layout.addWidget(self.use_hypershade_targeting_option)

        container = QtWidgets.QWidget(self)
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(15, 4, 4, 4)

        self.use_hypershade_frame = QtWidgets.QFrame(container)
        self.use_hypershade_frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.use_hypershade_frame.setFrameShadow(QtWidgets.QFrame.Plain)

        frame_layout = QtWidgets.QVBoxLayout(self.use_hypershade_frame)
        self.catch_vray_attributes_hypershade_option = QtWidgets.QCheckBox(self.use_hypershade_frame)
        self.catch_vray_attributes_hypershade_option.setText("Catch Vray attributes")
        self.catch_vray_attributes_hypershade_option.setToolTip("Add found vray attributes in the pattern.")
        self.catch_vray_attributes_hypershade_option.setChecked(True)
        frame_layout.addWidget(self.catch_vray_attributes_hypershade_option)

        self.ensure_attribute_hypershade_option = QtWidgets.QCheckBox(self.use_hypershade_frame)
        self.ensure_attribute_hypershade_option.setText("Ensure attributes")
        self.ensure_attribute_hypershade_option.setToolTip("Make sure selected items have the given vray attribute.")
        frame_layout.addWidget(self.ensure_attribute_hypershade_option)

        layout.addWidget(self.use_hypershade_frame)
        self.main_layout.addWidget(container)

        self.main_layout.addItem(inverse_item)
        self.main_layout.addItem(space_item)
        self.main_layout.addItem(buttons_item)

        self.options.addButton(self.use_vray_targeting_option)
        self.options.addButton(self.use_hypershade_targeting_option)

        self.ensure_attribute_hypershade_option.toggled.connect(self.update_ui)
        self.update_ui()

    def set_vsl_load_items(self, items):
        self.vsl_scenes_list.clear()
        self.vsl_load_items = items
        for item_id in items.keys():
            item = QtWidgets.QListWidgetItem()
            item.setText(item_id)
            self.vsl_scenes_list.addItem(item)
        if self.vsl_scenes_list.count():
            self.vsl_scenes_list.setCurrentRow(0)
        self.vsl_scenes_list.setMaximumHeight(self.vsl_scenes_list.sizeHintForRow(0) * (self.vsl_scenes_list.count()+2))
        self.update_ui()

    def update_ui(self, button=None):
        super(ExtendedCreateSelectorDialog, self).update_ui(button)
        try:
            import maya.cmds
        except ImportError:
            self.use_hypershade_targeting_option.setEnabled(False)
            self.use_hypershade_targeting_option.setChecked(False)
            self.use_hypershade_targeting_option.setText("From selection material (Only available in Maya)")

        if not self.vsl_scenes_list.count():
            self.use_vray_targeting_option.setEnabled(False)
            self.use_vray_targeting_option.setChecked(False)
            self.use_vray_targeting_option.setText("From VSL targeting (Cannot find any VSL)")
        else:
            self.use_vray_targeting_option.setEnabled(True)
            self.use_vray_targeting_option.setText("From VSL targeting")

        self.use_hypershade_frame.setEnabled(self.use_hypershade_targeting_option.isChecked())
        self.use_vray_targeting_frame.setEnabled(self.use_vray_targeting_option.isChecked())
        self.vsl_scenes_list.setVisible(self.use_vray_targeting_option.isChecked())

        if self.use_hypershade_targeting_option.isChecked() and self.ensure_attribute_hypershade_option.isChecked():
            self.use_hypershade_frame.layout().addWidget(self.ensure_attribute_container)
            self.ensure_attribute_container.setVisible(True)
        self.space_item.invalidate()
        self.adjustSize()

    def get_assignations_from_vsl(self, vsl_id, material_name):
        from vrak.pyvrscene.scene import SceneCollection

        vsl_load_item = self.vsl_load_items[vsl_id]
        vsl_load = vsl_load_item.entity()

        vsl_path = str(vsl_load.vsl_path or '')

        with open(vsl_path, 'r') as fh:
            script = fh.read()

        scenes = SceneCollection.from_script(
            script, None,
        )
        scene_names = dict([(name.split('@', 1)[0], name) for name in scenes.scene_names()])
        keys = list(scene_names.keys())
        try:
            selected_index = keys.index(material_name)
        except ValueError:
            selected_index = 0
        scene_name, ok = QtWidgets.QInputDialog.getItem(self, 'Pattern from VSL',
                                                    'Select the material from which you want to get the assignations',
                                                    keys, selected_index, False)
        if not ok:
            raise RuntimeError("Aborted.")
        scene_name = scene_names[scene_name]
        patterns = []
        for node in scenes.scene_infos(scene_name).get('assigned_nodes'):
            patterns.append('*' + node.split('@', 1)[0].rsplit('__', 1)[-1] + '*')
        return ' or '.join(patterns)

    def process_pattern(self, material_name):
        if self.use_hypershade_targeting_option.isChecked():
            import maya.cmds
            shading_group = maya.cmds.listConnections(maya.cmds.listRelatives(maya.cmds.ls(selection=True),
                                                                              shapes=True, fullPath=True),
                                                      type='shadingEngine')
            material_name = maya.cmds.ls(maya.cmds.listConnections(shading_group[0]), materials=True)[0]
            if self.ensure_attribute_hypershade_option.isChecked():
                import maya
                self.ensure_vray_attributes(Selector_V2.get_assigned(maya, material_name))
            result = Selector_V2.get_pattern_from_hypershade(material_name,
                                                            self.catch_vray_attributes_hypershade_option.isChecked())
        elif self.use_vray_targeting_option.isChecked():
            result = self.get_assignations_from_vsl(self.vsl_scenes_list.currentItem().text(), material_name)
        else:
            return super(ExtendedCreateSelectorDialog, self).process_pattern(material_name)
        return 'not (%s)' % result if self.inverse_option.isChecked() else result
