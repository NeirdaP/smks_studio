import logging

import six
from kabaret.app import resources
from kabaret.app.ui.gui.widgets.editors.interface import Editor_Interface
from kabaret.app.ui.gui.widgets.editors.multichoice_value import MultiChoiceValueEditor
from kabaret.app.ui.gui.widgets.flow.flow_field import FlowField
from qtpy import QtWidgets, QtCore, QtGui

from qt_utils.item_delegate import ColoredItemDelegate
from qt_utils.utils import draw_text


class SmksMultiChoiceEditor(QtWidgets.QWidget, Editor_Interface):
    '''
    This editor lets you choose several items in a choice list.

    Editor Type Names:
        smks_multichoice

    Options:
        sorted:         bool (False) - sorts the choices
        default_height : int  (None)  - Force default width

    Deprecated options from previous kabaret versions:
        allow_add:  You must use child actions to provide this fonctionality
    '''

    @classmethod
    def can_edit(cls, editor_type_name):
        '''
        Must be implemented to return True if the given editor_type_name
        matches this editor.
        '''
        return editor_type_name == "smks_multichoice"

    def __init__(self, field_parent):
        """
        :param FlowField field_parent:
        """
        super(SmksMultiChoiceEditor, self).__init__(field_parent.treeWidget())
        self._parent = field_parent
        self._layout = QtWidgets.QVBoxLayout()
        self._label = QtWidgets.QLabel()
        self._group = QtWidgets.QGroupBox()
        self._buttons = QtWidgets.QButtonGroup()
        self._clear_button = QtWidgets.QPushButton("Clear")
        self._all_button = QtWidgets.QPushButton("All")
        self._buttons_layout = QtWidgets.QVBoxLayout()
        self._oid = ""
        self._header_layout = QtWidgets.QHBoxLayout()
        self._actions_layout = QtWidgets.QHBoxLayout()

        self.setLayout(self._layout)
        self._group.setLayout(self._buttons_layout)
        self._buttons.setExclusive(False)
        self._buttons_layout.setSpacing(0)

        self._group.setContentsMargins(0, 0, 0, 0)
        self._buttons_layout.setContentsMargins(0, 0, 0, 0)
        self._group.setStyleSheet(  # remove weird margin
            """
            QGroupBox {
                margin: 1px; padding: 5px;
                margin-top: 1ex;
                border: 2px solid gray;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                padding: 0 3px;
            }
            """
        )

        self._actions_layout.setContentsMargins(0, 0, 0, 0)
        self._header_layout.setContentsMargins(0, 0, 0, 0)

        self._clear_button.setMaximumHeight(self._clear_button.sizeHint().height())
        self._all_button.setMaximumHeight(self._all_button.sizeHint().height())

        self._header_layout.addWidget(self._label)
        self._header_layout.addStretch()
        self._header_layout.addLayout(self._actions_layout)
        self._header_layout.addSpacing(10)
        self._header_layout.addWidget(self._clear_button)
        self._header_layout.addWidget(self._all_button)

        self._layout.setSpacing(0)
        self._layout.addLayout(self._header_layout)
        self._layout.addWidget(self._group)
        self._parent.setItemWidget(0, self)
        self._buttons.buttonToggled.connect(self._handle_edition)

        self._clear_button.clicked.connect(self.clear_selection)
        self._all_button.clicked.connect(self.select_all)

    def clear_selection(self):
        for b in self._buttons.buttons():
            b.setChecked(QtCore.Qt.Unchecked)

    def select_all(self):
        for b in self._buttons.buttons():
            b.setChecked(QtCore.Qt.Checked)

    def clear(self):
        for b in self._buttons.buttons():
            self._buttons.removeButton(b)
        for layout in (self._buttons_layout, self._actions_layout):
            while layout.count():
                item = layout.takeAt(0)
                w = item.widget()
                if w:
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()

    def is_edited(self):
        """ All changes are automatically applied """
        return False

    def get_icon_by_ref(self, icon_ref):
        try:
            resource_folder, icon_name = icon_ref
        except (TypeError, ValueError):
            icon = self._get_icon_for(
                None,
                icon_name=icon_ref
            )
        else:
            icon = self._get_icon_for(
                None,
                resource_folder=resource_folder,
                icon_name=icon_name,
            )
        return icon

    def _get_icon(self, icon_name, resource_folder='icons.flow'):
        if isinstance(icon_name, six.string_types):
            icon_ref = (resource_folder, icon_name)
        else:
            icon_ref = icon_name
        try:
            icon = resources.get_icon(icon_ref, self.parentWidget())
        except resources.NotFoundError as err:
            self.session.log_debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
            return None
        return icon

    def _get_icon_for(self, text, resource_folder='icons.status', icon_name=None):
        if icon_name is not None:
            return self._get_icon(icon_name, resource_folder)

        if text is None:
            return None
        first_word = text.split(' ', 1)[0]
        return self._get_icon(first_word.upper(), resource_folder)

    def update_content(self, label, oid):
        from smks_studio.utils.python.string import titlelized

        self._oid = oid
        self.clear()
        self._label.setText(label)
        for index, group, path, data in self._get_actions(oid):
            ui = data.get('ui', {})
            enabled = ui.get('enabled', True)
            icon_name = data.get('action_icon') or 'action'
            if isinstance(icon_name, six.string_types):
                icon_ref = ('icons.flow', icon_name)
            else:
                icon_ref = icon_name
            ui_label = ui.get('label')
            tooltip = ui.get("tooltip") or ""
            if ui_label is None:
                ui_label = titlelized(path[-1])
            button = QtWidgets.QPushButton("")
            button.setToolTip(ui_label + " " + tooltip)
            button.setMaximumHeight(button.sizeHint().height())
            button.setIcon(self.get_icon_by_ref(icon_ref))
            icon_size = self.style().pixelMetric(QtWidgets.QStyle.PM_ButtonIconSize, None, button)
            button.setIconSize(QtCore.QSize(icon_size, icon_size))
            button.setEnabled(enabled)
            self._actions_layout.addWidget(button)

        try:
            choices = self._get_choices(oid)
            value = self._get_value(oid)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._buttons_layout.addWidget(QtWidgets.QLabel(str(e)))
            return
        for c in choices:
            button = QtWidgets.QCheckBox(c)
            button.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
            button.setCheckState(QtCore.Qt.Checked if c in value else QtCore.Qt.Unchecked)
            self._buttons.addButton(button)
            self._buttons_layout.addWidget(button)

    def _handle_edition(self):
        self.apply()

    def get_edited_value(self):
        return [b.text() for b in self._buttons.buttons() if b.isChecked()]

    def _get_actions(self, oid):
        return self._parent.session.cmds.Flow.get_object_actions(oid, 'Flow.menu')

    def _get_value(self, oid):
        return self._parent.session.cmds.Flow.get_value(oid)

    def _set_value(self, oid, value):
        return self._parent.session.cmds.Flow.set_value(oid, value)

    def _get_choices(self, oid):
        return self._parent.session.cmds.Flow.get_value_choices(oid)

    def apply(self):
        self._set_value(self._oid, self.get_edited_value())

    def sizeHint(self):
        size = self._layout.totalMinimumSize()
        return size
