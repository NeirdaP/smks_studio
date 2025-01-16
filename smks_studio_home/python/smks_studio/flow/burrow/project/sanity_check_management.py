from qtpy import QtWidgets


class SanityCheckBoxWidget(QtWidgets.QCheckBox):

    def __init__(self, label, data, dialog):
        super().__init__(label)
        self.label = label
        self.dialog = dialog
        self.recurse = True
        self.setChecked(data.get("checked"))
        self.stateChanged.connect(self.update_check_state)

    def update_check_state(self):
        self.dialog.update_check_state(self.label, self.isChecked(), self.recurse)

