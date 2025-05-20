import re
from qtpy import QtWidgets, QtGui, QtCore

class TagsCompleter(QtWidgets.QCompleter):

    def splitPath(self, path):
        return path.split(' ')
    
class TagsEdit(QtWidgets.QLineEdit):
    def __init__(self, parent):
        super().__init__(parent)
        self._completer = None

        self.setToolTip("Set tags list (each tag is separated by space)")
        self.tags = []

    def focusInEvent(self, e):
        self._completer.setWidget(self)
    
    def set_existing_global_tags(self, choices):
        self._completer = TagsCompleter(choices)
        self._completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self._completer.activated.connect(self.insert_completion)

    def set_existing_asset_tags(self, tags):
        # Set the tags that already exist for this asset as the default text in the UI 
        self.tags = tags
        self.setText(" ".join(tags))

    def parse_tags(self):
        self.tags = re.split(';|,| ', self.text().strip())

    def get_tags(self):
        return self.tags

    def insert_completion(self, completion):
        if self._completer.widget() != self:
            return
        text = self.text()
        if text and text[self.cursorPosition()-1] != ' ':
            self.cursorWordBackward(True)
        self.insert(completion)
        self.insert(' ')
        self.parse_tags()

    def find_selected_tag_index(self):
        # Given the current index, try to figure out which tag is selected
        pos = self.cursorPosition()
        start_pos = 0
        for index, tag in enumerate(self.tags):
            end_pos = start_pos + len(tag)
            if pos >= start_pos and pos <=end_pos:
                return index
            start_pos = end_pos + 1
        return None

    def keyPressEvent(self, event):
        completer = self._completer
        if completer and completer.popup().isVisible():
            if event.key() in (QtCore.Qt.Key_Escape, QtCore.Qt.Key_Enter, QtCore.Qt.Key_Return, QtCore.Qt.Key_Tab):
                event.ignore()
                return

        if event.key() == QtCore.Qt.Key_Space and event.modifiers() & QtCore.Qt.ControlModifier:
            prefix = self.text().rsplit(' ', 1)[-1]

        elif event.key() == QtCore.Qt.Key_Delete:
            # Get the current selected index and delete it 
            selected_index = self.find_selected_tag_index()

            if selected_index is not None and selected_index < len(self.tags):
                del self.tags[selected_index]
                self.setText(" ".join(self.tags))
                return
            prefix = self.text().rsplit(' ', 1)[-1]
            pass
        else:
            # Allow space, comma or semicolon as delimiters for new tags
            if event.key() in (QtCore.Qt.Key_Space, QtCore.Qt.Key_Semicolon, QtCore.Qt.Key_Comma):
                if event.key() == QtCore.Qt.Key_Space:
                    super(TagsEdit, self).keyPressEvent(event)
                else:
                    self.setText(self.text()+" ")
                self.parse_tags()
            else:
                super(TagsEdit, self).keyPressEvent(event)

            prefix = self.text().rsplit(' ', 1)[-1]
            if len(prefix) < 2:
                return
        if prefix != completer.completionPrefix():
            completer.setCompletionPrefix(prefix)
            completer.popup().setCurrentIndex(completer.completionModel().index(0, 0))

        bound = self.cursorRect()
        bound.setWidth(completer.popup().sizeHintForColumn(0) + completer.popup().verticalScrollBar().sizeHint().width())
        completer.complete(bound)
                
    def paintEvent(self, event):  
        super().paintEvent(event)

        font = self.font()
        font_metrics = QtGui.QFontMetrics(font)
        painter = QtGui.QPainter(self)
        option = QtWidgets.QStyleOptionFrame()

        self.initStyleOption(option)
        margin = self.getTextMargins()
        option.lineWidth = self.style().pixelMetric(QtWidgets.QStyle.PM_DefaultFrameWidth, option, self)
        rect = self.style().subElementRect(QtWidgets.QStyle.SE_LineEditContents, option, self).adjusted(*margin)
        space = font_metrics.width(' ')

        self.parse_tags()
        selected_index = self.find_selected_tag_index()

        # Draw rectangles around each tag
        for i in range(len(self.tags)):
            text = self.tags[i]
            if not text:
                continue

            size = font_metrics.size(QtCore.Qt.TextSingleLine, text)
            r, g, b = 120, 235, 140
            if i == selected_index:
                r, g, b = 255, 230, 30

            brush = QtGui.QColor(r, g, b, 127)
            painter.setBrush(brush)
            painter.setPen(QtGui.QColor(255, 255, 255, 180))
            painter.drawRoundedRect(rect.x(), rect.y(), size.width() + 4, size.height() + 2, 2, 2)
            rect.translate(size.width() + space, 0)


class TagsDialog(QtWidgets.QDialog):

    def __init__(self, asset, parent=None):
        super(TagsDialog, self).__init__(parent)
        self.asset = asset
        self.tags_edit = TagsEdit(self)
        self.tags_edit.set_existing_asset_tags(asset.get_tags())
        self.tags_edit.set_existing_global_tags(self.asset._assets.get_global_tags())
        self.build_ui()

    def build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.addWidget(self.tags_edit)
        commit_button = QtWidgets.QPushButton("Commit")
        commit_button.clicked.connect(self.commit_tag_data)
        main_layout.addWidget(commit_button)
        self.resize(400,200)

    def commit_tag_data(self):
        self.asset.set_tags(self.tags_edit.get_tags())
        self.close()
