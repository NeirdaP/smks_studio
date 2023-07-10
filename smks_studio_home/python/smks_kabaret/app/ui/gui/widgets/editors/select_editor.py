from kabaret.app.ui.gui.widgets.editors.multichoice_value import MultiChoiceValueEditor
from qtpy import QtWidgets, QtCore


class SelectEditor(MultiChoiceValueEditor):
    """
    MultiChoiceValueEditor without checkboxes
    """

    def __init__(self, parent, options):
        self._align = QtCore.Qt.AlignLeft
        super(SelectEditor, self).__init__(parent, options)
        self.setSelectionMode(self.ExtendedSelection)
        self.setContentsMargins(0, 0, 0, 0)

    @classmethod
    def can_edit(cls, editor_type_name):
        return editor_type_name in ("select",)

    def apply_options(self, options):
        self._default_height = options.get('default_height')
        self._sorted = options.get('sorted', False)

        align = options.get("alignment", "")
        self._align = QtCore.Qt.AlignLeft

        if align:
            if align == "center":
                self._align = QtCore.Qt.AlignHCenter
            elif align == "right":
                self._align = QtCore.Qt.AlignRight
        print("Align", align, self._align)

    def set_editable(self, b):
        self.setEnabled(b)
        if not b:
            self.setSelectionMode(self.NoSelection)
        else:
            self.setSelectionMode(self.MultiSelection)

    def selectionChanged(self, selected, deselected):
        super(SelectEditor, self).selectionChanged(selected, deselected)
        if self.signalsBlocked():
            return
        self._current_value = [i.data(QtCore.Qt.UserRole) for i in self.selectedItems()]
        self.apply()

    def get_edited_value(self):
        return self._current_value

    def update_value(self):
        '''
        Must be implemnented to show the value returned by self.fetch_value()
        Your code should call self._on_updated() at the end.
        '''
        self.blockSignals(True)
        # this is because needs_choices() returns True
        value, choices = self.fetch_value()
        self._current_value = value or []     # avoid copy

        self.clear()
        try:
            current = set(self._current_value)
        except TypeError as err:
            self._show_error(str(err))
            return

        choices = set(choices or [])
        choices.update(current)

        for choice in choices:
            if choice is None:
                label = ''
            else:
                label = str(choice)
            item = QtWidgets.QListWidgetItem(label, self)
            print("Align", self._align)
            item.setTextAlignment(self._align)
            item._choice = choice
            item.setData(QtCore.Qt.UserRole, choice)

            icon = self.get_icon_for(label)
            if icon is not None:
                item.setIcon(icon)

            if label in current:
                self.setItemSelected(item, True)

        if self._sorted:
            self.sortItems()

        self.setMinimumSize(self.minimumSizeHint())

        self.blockSignals(False)
        self._on_updated()
