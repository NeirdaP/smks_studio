import logging

from qtpy import QtWidgets, QtCore

from kabaret.app.ui.gui.widgets.editors import editor_factory
from kabaret.app.ui.gui.widgets.main_window import MainWindowManager, MainWindow
from kabaret.app.ui.gui.styles import StylesManager

from .editors.path_editor import PathEditor
from .editors.smks_choice_editor import SmksChoiceEditor
from .editors.tags_editor import TagsEditor

from .subtitlebar import SmksTitleBar


class EmptyWidget(QtWidgets.QWidget):

    def sizeHint(self):
        return QtCore.QSize(1, 1)


class SmksMainWindow(MainWindow):

    def __init__(self, parent=None):
        super(MainWindow, self).__init__(parent)
        self._middle_space = EmptyWidget(self)
        self._status_bar = QtWidgets.QStatusBar(self)

        self._middle_space.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Minimum)
        self._middle_space.setMaximumWidth(1)

        self.setCentralWidget(self._middle_space)
        self.setStatusBar(self._status_bar)
        # self._middle_space.setVisible(False)

    def showEvent(self, event):
        from smks_studio.gui.style import SmksStyle
        super(SmksMainWindow, self).showEvent(event)

        style = StylesManager.get().get_style(SmksStyle.STYLE_NAME)
        style.apply(self)

    def resizeEvent(self, event):
        super(MainWindow, self).resizeEvent(event)

        try:
            self.resizeDocks
        except AttributeError:
            self.centralWidget().resize(1, 1)
        else:
            for child in self.children():
                if isinstance(child, QtWidgets.QDockWidget):
                    if child.maximumSize().width() < child.width():
                        self.resizeDocks([child], [child.maximumWidth()], QtCore.Qt.Horizontal)
                    if child.maximumSize().height() < child.height():
                        self.resizeDocks([child], [child.maximumHeight()], QtCore.Qt.Vertical)


class SmksWindowManager(MainWindowManager):

    @classmethod
    def create_window(cls, session, parent=None):
        main_window = SmksMainWindow(parent)
        manager = cls(session, main_window, False)
        return manager

    def __init__(self, session, main_window, embed_mode=False):
        super(SmksWindowManager, self).__init__(session, main_window, embed_mode)
        self._tbs = []

        self.level_to_icon = {
            logging.NOTSET: QtWidgets.QMessageBox.NoIcon,
            logging.DEBUG: QtWidgets.QMessageBox.Information,
            logging.INFO: QtWidgets.QMessageBox.Information,
            logging.WARN: QtWidgets.QMessageBox.Warning,
            logging.ERROR: QtWidgets.QMessageBox.Critical,
            logging.CRITICAL: QtWidgets.QMessageBox.Critical,
        }

        self.dialogs = dict()
        self.progress_dialogs = dict()
        self._messages = []

        editor_factory().register_editor_type(PathEditor)
        editor_factory().register_editor_type(TagsEditor)
        editor_factory().register_editor_type(SmksChoiceEditor)

    def create_docked_view_dock(self, view, hidden=False, area=None):
        dock = super(SmksWindowManager, self).create_docked_view_dock(view, hidden, area)
        self._tbs.append(SmksTitleBar(self, dock, view))
        view.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        dock.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        dock.setFeatures(dock.features() | dock.DockWidgetFloatable)
        return dock

    def make_message_box(self):
        from qt_utils.message_box import MessageBox

        dialog = MessageBox(self.main_window)
        dialog.setStandardButtons(QtWidgets.QMessageBox.Ok)
        StylesManager.get().apply_default_style(dialog)
        return dialog

    def make_progress_dialog(self):
        progress_dialog = QtWidgets.QProgressDialog(self.main_window)
        StylesManager.get().apply_default_style(progress_dialog)
        progress_bar = QtWidgets.QProgressBar()
        progress_dialog.setBar(progress_bar)
        return progress_dialog, progress_bar

    def message_box(self, msg, detail=None, progress=None, info_level=None, id="0"):
        self._messages.append((msg, detail, progress, info_level, id))

    def _message_box(self, msg, detail=None, progress=None, info_level=None, id="0"):
        from qtpy import QtWidgets
        icon = self.level_to_icon[info_level]

        if progress is not None:
            if id in self.progress_dialogs:
                dialog, progress_bar = self.progress_dialogs[id]
            else:
                dialog, progress_bar = self.make_progress_dialog()
                self.progress_dialogs[id] = (dialog, progress_bar)

            dialog.setValue(int(progress))
            dialog.setLabelText(msg)
            dialog.setCancelButton(None)
            dialog.update()
            progress_bar.setHidden(progress < 1)
            dialog.adjustSize()

            QtWidgets.QApplication.instance().processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
            if progress >= 100:
                dialog.close()
                return None
        else:
            id = "0"  # use one info dialog
            if id in self.dialogs and self.dialogs[id].isVisible():
                dialog = self.dialogs[id]
            else:
                dialog = self.make_message_box()
                self.dialogs[id] = dialog
            if detail:
                dialog.addDetailedText(detail)
            dialog.addText(msg)
            if icon:
                dialog.setIcon(icon)

        dialog.show()
        if self.main_window:
            self.main_window.raise_()
        dialog.raise_()
        return dialog

    def show_messages(self):
        for message_args in self._messages:
            self._message_box(*message_args)
        self._messages = []
