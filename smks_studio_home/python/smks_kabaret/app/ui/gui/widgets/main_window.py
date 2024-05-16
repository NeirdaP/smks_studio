import functools
import logging

from qtpy import QtWidgets, QtCore, QtGui

from kabaret.app.ui.gui.widgets.editors import editor_factory
from kabaret.app.ui.gui.widgets.main_window import MainWindowManager, MainWindow
from kabaret.app.ui.gui.styles import StylesManager
from kabaret.app.session import KabaretSession
from .subtitlebar import SmksTitleBar


class EmptyWidget(QtWidgets.QWidget):

    def sizeHint(self):
        return QtCore.QSize(1, 1)


class SmksMainWindow(MainWindow):

    window_closed = QtCore.Signal()

    def __init__(self, parent=None):
        super(MainWindow, self).__init__(parent)
        self._middle_space = EmptyWidget(self)
        self._status_bar = QtWidgets.QStatusBar(self)

        self._middle_space.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Minimum)
        self._middle_space.setMaximumWidth(1)

        self.setCentralWidget(self._middle_space)
        self.setStatusBar(self._status_bar)
        self.setAttribute(QtCore.Qt.WA_QuitOnClose)
        # self._middle_space.setVisible(False)

    def closeEvent(self, event):
        super(SmksMainWindow, self).closeEvent(event)
        self.window_closed.emit()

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
        """
        :param KabaretSession session:
        :param SmksMainWindow main_window:
        :param bool embed_mode:
        """
        from .editors.path_editor import PathEditor
        from .editors.smks_choice_editor import SmksChoiceEditor
        from .editors.smks_multi_choice_editor import SmksMultiChoiceEditor
        from .editors.smks_bool_editor import SmksBoolEditor
        from .editors.smks_python_value_editor import SmksPythonValueEditor
        from .editors.select_editor import SelectEditor
        from .editors.smks_label import SmksLabel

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
        self.progress_dialog = None
        self.job_window = None

        self._messages = []
        self._jobs = []
        self.main_window = main_window  # type: SmksMainWindow

        editor_factory().register_editor_type(SmksPythonValueEditor)
        editor_factory().register_editor_type(PathEditor)
        editor_factory().register_editor_type(SmksChoiceEditor)
        editor_factory().register_editor_type(SmksMultiChoiceEditor)
        editor_factory().register_editor_type(SmksBoolEditor)
        editor_factory().register_editor_type(SelectEditor)
        editor_factory().register_editor_type(SmksLabel)

    def create_docked_view_dock(self, view, hidden=False, area=None):
        dock = super(SmksWindowManager, self).create_docked_view_dock(view, hidden, area)
        self._tbs.append(SmksTitleBar(self, dock, view))
        view.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        dock.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        dock.setFeatures(dock.features() | dock.DockWidgetFloatable)
        return dock

    def make_message_box(self):
        from qt_utils.message_box import SmksMessageBox

        dialog = SmksMessageBox(self.main_window)
        dialog.setStandardButtons(QtWidgets.QMessageBox.Close)
        StylesManager.get().apply_default_style(dialog)
        return dialog

    def make_job_window(self):
        from qt_utils.job_manager import JobManagerWindow
        job_window = JobManagerWindow(self.main_window)
        return job_window

    def update_progress(self, id, progress, msg):
        from smks_studio.gui.progress_bar import SmksProgressDialog
        if not self.progress_dialog:
            self.progress_dialog = SmksProgressDialog(self.main_window)
            self.progress_dialog.setMaximumWidth(500)
            StylesManager.get().apply_default_style(self.progress_dialog)
        self.progress_dialog.add_progress_section(id)

        self.progress_dialog.set_progress(id, int(progress))
        self.progress_dialog.set_label_text(id, msg)

    def message_box(self, msg, detail=None, progress=None, info_level=None, id="0", action_oids=None):
        action_oids = [] if action_oids is None else action_oids
        self._messages.append((msg, detail, progress, info_level, id, action_oids))

    def display_job(self, job_data):
        self._jobs.append(job_data)

    def _message_box(self, msg, detail=None, progress=None, info_level=None, id="0", action_oids=None):
        from smks_kabaret.app.ui.gui.widgets.flow.flow_view import SmksFlowView
        from smks_kabaret.app.ui.utils import _get_icon

        action_oids = [] if action_oids is None else action_oids

        if progress is not None:
            self.update_progress(id, int(progress), msg)
            dialog = self.progress_dialog
            if progress >= 100:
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
            icon = max(dialog.getIcon(), self.level_to_icon.get(info_level, 0))
            if icon:
                dialog.setIcon(icon)

            dialog.activateCopyMessages()

        target_view = self.session.find_view(SmksFlowView.view_type_name())  # type: SmksFlowView

        if target_view:
            for oid in action_oids:
                ui = self.session.cmds.Flow.get_object_ui(oid)
                action = QtWidgets.QAction(text=oid.rsplit('/', 1)[-1])
                icon = ui.get("icon")

                if icon:
                    if isinstance(icon, str):
                        icon = _get_icon(icon, "icons.flow", dialog)
                    else:
                        icon = _get_icon(icon[1], icon[0], dialog)
                    action.setIcon(icon)
                action.triggered.connect(functools.partial(target_view.flow_page.show_action_dialog, oid))
                dialog.addAction(action)
                dialog.update_buttons()
        #
        # if self.progress_dialog and self.dialogs:
        #     self.progress_dialog.move(self.progress_dialog.x(), self.main_window.y()+50)

        dialog.show()
        if self.main_window:
            self.main_window.raise_()
        dialog.raise_()
        return dialog

    def _job_window(self, job_data):

        if not self.job_window:
            self.job_window = self.make_job_window()
        self.job_window.add_job(job_data)
        self.job_window.show()

    def clean(self):
        for dialog_id in list(self.dialogs):
            dialog = self.dialogs[dialog_id]
            if not dialog.isVisible():
                dialog.deleteLater()
                del self.dialogs[dialog_id]
        if self.progress_dialog and not self.progress_dialog.isVisible():
            self.progress_dialog.deleteLater()
            self.progress_dialog = None

    def show_messages(self):
        """
        Shows the stored messages using the SmksMessageBox
        qt_utils.message_box.SmksMessageBox
        This function is called by the tick method of the main app:
        smks_studio.gui.app.SmksGuiSession.tick
        """
        for message_args in self._messages:
            self._message_box(*message_args)
        self.clean()
        self._messages = []

    def show_finished_jobs(self):
        """
        Shows the finished jobs using the JobManagerWindow:
        qt_utils.job_manager.JobManagerWindow
        This function is called by the tick method of the main app:
        smks_studio.gui.app.SmksGuiSession.tick
        """
        for job in self._jobs:
            self._job_window(job)
        if self.job_window and not self.job_window.isVisible():
            self.job_window = None
        self._jobs = []
