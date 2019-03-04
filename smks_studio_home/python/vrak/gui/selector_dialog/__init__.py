from qtpy import QtWidgets, QtCore

from smks_studio.vrak.entities.asset_selector import Selector_V2
from vrak.entities.vrak_entities.vsl import VSL_Selector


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
        self.from_selection_option.setText("From Selection")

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
        self.ensure_attribute_option.setText("Ensure Attributes")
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

        self.space_item = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Maximum)
        self.main_layout.addSpacerItem(self.space_item)

        self.buttonBox = QtWidgets.QDialogButtonBox(self)
        self.buttonBox.setOrientation(QtCore.Qt.Horizontal)
        self.buttonBox.setStandardButtons(QtWidgets.QDialogButtonBox.Cancel | QtWidgets.QDialogButtonBox.Ok)
        self.buttonBox.setObjectName("buttonBox")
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
        for attribute in attributes:
            item = QtWidgets.QListWidgetItem()
            item.setText(attribute)
            self.vray_attributes_list.addItem(item)
            
    def update_ui(self, button=None):
        ensure_attribute_parent = self.ensure_attribute_container.parent()
        if ensure_attribute_parent:
            ensure_attribute_parent = ensure_attribute_parent.layout()
            item_id = ensure_attribute_parent.indexOf(self.ensure_attribute_container)
            ensure_attribute_parent.takeAt(item_id)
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

                selections = maya.cmds.ls(transforms=True, selection=True) or []
                self.ensure_vray_attributes(selections)
            return Selector_V2.get_pattern_from_selection(self.catch_vray_attributes_option.isChecked())
        else:
            return self.pattern_line_edit.text().strip()
    
    
class CreateVSLSelectorDialog(CreateSelectorDialog):
    
    def __init__(self, parent=None, flags=QtCore.Qt.Dialog):
        super(CreateVSLSelectorDialog, self).__init__(parent, flags)

        buttons_item = self.main_layout.takeAt(self.main_layout.count() - 1)
        space_item = self.main_layout.takeAt(self.main_layout.count() - 1)

        self.use_vray_targeting_option = QtWidgets.QRadioButton(self.from_selection_frame)
        self.use_vray_targeting_option.setText("Use VSL/Vray targeting")
        self.use_vray_targeting_option.setToolTip("Use targeting defined in VSL/Vray scene.")
        self.main_layout.addWidget(self.use_vray_targeting_option)

        self.use_hypershade_targeting_option = QtWidgets.QRadioButton(self.from_selection_frame)
        self.use_hypershade_targeting_option.setText("Use HyperShade targeting")
        self.use_hypershade_targeting_option.setToolTip("Target all maya objects which use this shader.")
        self.main_layout.addWidget(self.use_hypershade_targeting_option)

        container = QtWidgets.QWidget(self)
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(15, 4, 4, 4)

        self.use_hypershade_frame = QtWidgets.QFrame(container)
        self.use_hypershade_frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.use_hypershade_frame.setFrameShadow(QtWidgets.QFrame.Plain)

        frame_layout = QtWidgets.QVBoxLayout(self.use_hypershade_frame)
        self.catch_vray_attributes_hypershade_option = QtWidgets.QCheckBox(self.from_selection_frame)
        self.catch_vray_attributes_hypershade_option.setText("Catch Vray attributes")
        self.catch_vray_attributes_hypershade_option.setToolTip("Add found vray attributes in the pattern.")
        self.catch_vray_attributes_hypershade_option.setChecked(True)
        frame_layout.addWidget(self.catch_vray_attributes_hypershade_option)

        self.ensure_attribute_hypershade_option = QtWidgets.QCheckBox(self.use_hypershade_frame)
        self.ensure_attribute_hypershade_option.setText("Ensure Attributes")
        self.ensure_attribute_hypershade_option.setToolTip("Make sure selected items have the given vray attribute.")
        frame_layout.addWidget(self.ensure_attribute_hypershade_option)

        layout.addWidget(self.use_hypershade_frame)
        self.main_layout.addWidget(container)

        self.main_layout.addItem(space_item)
        self.main_layout.addItem(buttons_item)

        self.options.addButton(self.use_vray_targeting_option)
        self.options.addButton(self.use_hypershade_targeting_option)

        self.ensure_attribute_hypershade_option.toggled.connect(self.update_ui)

    def update_ui(self, button=None):
        super(CreateVSLSelectorDialog, self).update_ui(button)
        try:
            import maya.cmds
        except ImportError:
            self.use_hypershade_targeting_option.setEnabled(False)
            self.use_hypershade_targeting_option.setChecked(False)
            self.use_hypershade_targeting_option.setText("Use HyperShade targeting (Only available in Maya)")
        self.use_hypershade_frame.setEnabled(self.use_hypershade_targeting_option.isChecked())
        if self.use_hypershade_targeting_option.isChecked() and self.ensure_attribute_hypershade_option.isChecked():
            self.use_hypershade_frame.layout().addWidget(self.ensure_attribute_container)
        self.space_item.invalidate()
        self.adjustSize()

    def process_pattern(self, material_name):
        if self.use_hypershade_targeting_option.isChecked():
            if self.ensure_attribute_hypershade_option.isChecked():
                import maya
                self.ensure_vray_attributes(VSL_Selector.get_assigned(maya, material_name))
            return VSL_Selector.get_pattern_from_hypershade(material_name,
                                                            self.catch_vray_attributes_hypershade_option.isChecked())
        if self.use_vray_targeting_option.isChecked():
            return VSL_Selector.get_VSL_shading_pattern()
        return super(CreateVSLSelectorDialog, self).process_pattern(material_name)
