import os
import getpass

from kabaret.app.resources import get_pixmap

from qtpy import QtWidgets, QtGui, QtCore


def update_style(widget, field, value, validation_function):
    ok, message = validation_function(value)
    field.setProperty('valid', ok)
    field.setToolTip(message)
    widget.style().unpolish(field)
    widget.style().polish(field)
    field.update()


def reset_style(widget, field):
    field.setProperty('valid', None)
    field.setToolTip('')
    widget.style().unpolish(field)
    widget.style().polish(field)
    field.update()


class TagsCompleter(QtWidgets.QCompleter):

    def splitPath(self, path):
        return path.split(' ')


class TagsEdit(QtWidgets.QLineEdit):

    def __init__(self, parent):
        super(TagsEdit, self).__init__(parent)
        self._completer = None

    def set_completion_list(self, choices):
        self._completer = TagsCompleter(choices)
        self._completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self._completer.activated.connect(self.insert_completion)

    def insert_completion(self, completion):
        if self._completer.widget() != self:
            return
        self.cursorWordBackward(True)
        self.insert(completion)

    def focusInEvent(self, e):
        self._completer.setWidget(self)

    def keyPressEvent(self, event):
        completer = self._completer
        if completer and completer.popup().isVisible():
            if event.key() in (QtCore.Qt.Key_Escape, QtCore.Qt.Key_Enter, QtCore.Qt.Key_Return, QtCore.Qt.Key_Tab):
                event.ignore()
                return

        super(TagsEdit, self).keyPressEvent(event)
        prefix = self.text().split(' ')[-1]
        if len(prefix) < 2:
            return
        if prefix != completer.completionPrefix():
            completer.setCompletionPrefix(prefix)
            completer.popup().setCurrentIndex(completer.completionModel().index(0, 0))
        bound = self.cursorRect()
        bound.setWidth(completer.popup().sizeHintForColumn(0) + completer.popup().verticalScrollBar().sizeHint().width())
        completer.complete(bound)


class FileForm(QtWidgets.QWidget):

    no_thumb_pixmap = None
    submenu_pixmap = None

    def __init__(self, library, parent=None):
        super(FileForm, self).__init__(parent)

        self.library = library

        self.thumbnail_label = QtWidgets.QLabel(self)
        self.thumbnail_edit_btn = QtWidgets.QLabel(self.thumbnail_label)
        self.name_edit = QtWidgets.QLineEdit(self)
        self.author_edit = QtWidgets.QLineEdit(self)
        self.category_box = QtWidgets.QComboBox(self)
        self.editor_box = QtWidgets.QComboBox(self)
        self.tags_edit = TagsEdit(self)
        self.brief_edit = QtWidgets.QTextEdit(self)

        self.user_thumbnail = None

        self.build_ui()
        self.fill_data()
        self.connect_actions()

    def build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.addWidget(self.thumbnail_label, 0, QtCore.Qt.AlignCenter)
        if not self.no_thumb_pixmap:
            self.no_thumb_pixmap = get_pixmap('icons.flow', 'no_thumb')
        self.thumbnail_label.setPixmap(self.no_thumb_pixmap)
        self.thumbnail_label.setFixedSize(128, 128)
        self.thumbnail_label.setAlignment(QtCore.Qt.AlignCenter)
        self.thumbnail_label.setStyleSheet("border: 2px solid white;")

        if not self.submenu_pixmap:
            self.submenu_pixmap = get_pixmap('icons.gui', 'options').scaled(32, 32)
        self.thumbnail_edit_btn.setPixmap(self.submenu_pixmap)
        self.thumbnail_edit_btn.setMaximumHeight(40)
        self.thumbnail_edit_btn.setAlignment(QtCore.Qt.AlignRight)
        self.thumbnail_edit_btn.setStyleSheet("border: none;")
        self.thumbnail_edit_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.thumbnail_edit_btn.installEventFilter(self)

        layout = QtWidgets.QVBoxLayout()
        layout.addStretch(70)
        layout.addWidget(self.thumbnail_edit_btn,30)
        self.thumbnail_label.setLayout(layout)

        self.thumbnail_label.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        thumbnail_action = QtWidgets.QAction('Take Snapshot', self.thumbnail_label)
        thumbnail_action.triggered.connect(self.update_thumbnail_from_snapshot)
        self.thumbnail_label.addAction(thumbnail_action)
        thumbnail_action = QtWidgets.QAction('Choose local image...', self.thumbnail_label)
        thumbnail_action.triggered.connect(self.update_thumnail_from_filedialog)
        self.thumbnail_label.addAction(thumbnail_action)

        form_layout = QtWidgets.QFormLayout()
        form_layout.addRow('Name:', self.name_edit)
        form_layout.addRow('Author:', self.author_edit)
        form_layout.addRow('Category:', self.category_box)
        form_layout.addRow('Editor:', self.editor_box)
        form_layout.addRow('Tags:', self.tags_edit)
        self.category_box.setSizePolicy(QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.MinimumExpanding)
        self.editor_box.setSizePolicy(QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.MinimumExpanding)
        main_layout.addLayout(form_layout)
        main_layout.addWidget(QtWidgets.QLabel('Brief:'))
        main_layout.addWidget(self.brief_edit)
        self.brief_edit.setAutoFormatting(QtWidgets.QTextEdit.AutoAll)
        self.setStyleSheet('QWidget[valid="true"] {border: 1px solid green;}\n'
                           'QWidget[valid="false"] {border: 1px solid red;}')

    def fill_data(self):
        self.clear()
        if not self.author_edit.text():
            self.author_edit.setText(getpass.getuser())
        choices = self.library.get_used_tags()
        self.tags_edit.set_completion_list(choices)

    def connect_actions(self):
        pass

    def clear(self):
        self.category_box.clear()
        self.editor_box.clear()
        reset_style(self, self.editor_box)
        reset_style(self, self.category_box)

    def set_name(self, name):
        self.name_edit.setText(name)

    def set_categories(self, categories):
        self.category_box.clear()
        for category_name, value in categories:
            self.category_box.addItem(category_name, value)

    def set_editors(self, editors):
        self.editor_box.clear()
        self.editor_box.addItem('', None)
        for editor_name, value in editors:
            self.editor_box.addItem(editor_name, value)

    def set_thumbnail(self, thumb_image):
        if not isinstance(thumb_image, QtGui.QPixmap):
            path = thumb_image
            thumb_image = QtGui.QPixmap(path)
            if thumb_image.isNull():
                raise RuntimeError("Cannot use %r as thumbnail", path)
        pixmap = thumb_image.scaled(128, 128, QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation)
        self.thumbnail_label.setPixmap(pixmap)
        self.user_thumbnail = thumb_image

    def reset_thumbnail(self):
        self.thumbnail_label.setPixmap(self.no_thumb_pixmap)
        self.user_thumbnail = None

    def update_brief(self):
        import re
        text = self.brief_edit.toPlainText()
        if re.search('<\w+>', text):
            self.brief_edit.setHtml(self.brief_edit.toPlainText())

    def get_data(self):
        self.update_brief()
        brief = self.brief_edit.toHtml().split('<body', 1)[-1]
        brief = '<body' + brief
        thumbnail = ''
        if self.user_thumbnail:
            thumbnail = self.user_thumbnail
        return {
            'filename': self.name_edit.text(),
            'author': self.author_edit.text(),
            'thumbnail': thumbnail,
            'category': self.category_box.itemData(self.category_box.currentIndex()),
            'editor': self.editor_box.itemData(self.editor_box.currentIndex()),
            'tags': self.tags_edit.text(),
            '#brief': brief
        }

    def eventFilter(self, source, event):
        if source is self.thumbnail_edit_btn:
            if isinstance(event, QtGui.QMouseEvent):
                if event.type() == QtGui.QMouseEvent.MouseButtonRelease:
                    menu = QtWidgets.QMenu(self.thumbnail_label)
                    menu.addActions(self.thumbnail_label.actions())
                    menu.exec_(event.globalPos())
                    return False
        return super(FileForm, self).eventFilter(source, event)

    def update_thumbnail_from_snapshot(self):
        from kabaret.app.ui.gui.widgets.editors.thumbnail import ScreenGrabDialog
        dialog = ScreenGrabDialog(self, hide_window=False)
        result = dialog.exec_()
        if result == dialog.Accepted:
            pix = dialog.get_croped_pix()
            if pix is not None:
                self.set_thumbnail(pix)

    def update_thumnail_from_filedialog(self):
        filename, ok = QtWidgets.QFileDialog.getOpenFileName(self, "Import File...", "")
        if ok is not False and filename:
            self.set_thumbnail(filename)


class ImportDialog(QtWidgets.QDialog):

    def __init__(self, library, parent=None, validation_function=None):
        super(ImportDialog, self).__init__(parent)

        self.library = library
        self.validation_function = validation_function

        self.file_edit = QtWidgets.QLineEdit(self)
        self.file_browse_btn = QtWidgets.QPushButton(self)
        self.file_form = FileForm(library, self)
        self.cancel_btn = QtWidgets.QPushButton(self)
        self.validate_btn = QtWidgets.QPushButton(self)

        self.build_ui()
        self.connect_actions()

    @classmethod
    def validate_file(cls, path):
        if os.path.isfile(path):
            return True, '%s exists' % path
        return False, '%s does not exists !' % path

    def build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        file_layout = QtWidgets.QHBoxLayout()
        file_layout.addWidget(self.file_edit,90)
        file_layout.addWidget(self.file_browse_btn,10)
        self.file_edit.setPlaceholderText('File To Import')
        self.file_browse_btn.setMaximumSize(50, 50)
        self.file_browse_btn.setText('...')
        main_layout.addLayout(file_layout)
        main_layout.addWidget(self.file_form)
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.addWidget(self.cancel_btn)
        button_layout.addWidget(self.validate_btn)
        self.cancel_btn.setText('Cancel')
        self.validate_btn.setText('Import')
        main_layout.addLayout(button_layout)

        self.setStyleSheet('QWidget[valid="true"] {border: 1px solid green;}\n'
                           'QWidget[valid="false"] {border: 1px solid red;}')

        self.resize(500,500)

    def fill_data(self):
        self.file_form.fill_data()
        file_path = self.file_edit.text()
        if file_path:
            self.file_form.set_name(os.path.basename(self.file_edit.text()).split('.')[0].split('=', 1)[-1])
            self.file_form.set_categories(self.library.get_categories_for(file_path))
            if not self.file_form.category_box.currentText():
                update_style(self.file_form, self.file_form.category_box, '',
                             lambda x: (False, 'Cannot find any category for this file !'))
            self.file_form.set_editors(self.library.get_editors_for(file_path))
            # update_style(self, self.file_edit, self.file_edit.text(), self.validate_file)

            thumb = QtGui.QImage(file_path)
            if not thumb.isNull():
                self.file_form.set_thumbnail(thumb)
            else:
                self.file_form.reset_thumbnail()

    def showEvent(self, event):
        self.fill_data()

    def connect_actions(self):
        self.file_edit.editingFinished.connect(self.fill_data)
        self.file_browse_btn.clicked.connect(self.browse_file)
        self.validate_btn.clicked.connect(self.check_and_accept)
        self.cancel_btn.clicked.connect(self.reject)

    def check_and_accept(self):
        if not self.file_edit.text():
            update_style(self, self.file_edit, '', lambda x: (False, 'Please select a file'))
            return
        if not os.path.isfile(self.file_edit.text()):
            update_style(self, self.file_edit, '', lambda x: (False, 'This file is not valid !'))
            return
        if not self.file_form.category_box.currentText():
            update_style(self.file_form, self.file_form.category_box, '', lambda x: (False, 'Please select a category'))
            return
        if self.validation_function:
            ok, message = self.validation_function(self.get_data())
            if not ok:
                QtWidgets.QMessageBox.warning(self, 'Error', message)
                return
        self.accept()

    def keyReleaseEvent(self, event):
        if event.modifiers() & QtCore.Qt.CTRL and event.key() == QtCore.Qt.Key_Return:
            self.file_form.update_brief()

    def browse_file(self):
        filename, ok = QtWidgets.QFileDialog.getOpenFileName(self, "Import File...", "")
        if ok is not False and filename:
            self.file_edit.setText(filename)
            self.fill_data()

    def get_data(self):
        data = self.file_form.get_data()
        data['path'] = self.file_edit.text()
        return data
