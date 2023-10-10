from qtpy import QtCore

from kabaret.app.ui.gui.widgets.editors.label import LabelEditor


class SmksLabel(LabelEditor):

    def apply_options(self, options):
        super().apply_options(options)
        format = options.get("format")
        if format == "markdown":
            self.setTextFormat(QtCore.Qt.MarkdownText)
        else:
            self.setTextFormat(QtCore.Qt.AutoText)
