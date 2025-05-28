import functools

from qtpy import QtWidgets, QtCore, QtGui


class SmksProgressBar(QtWidgets.QProgressBar):
    """
    Progress bar for processes outside of smks_studio
    Start your process in a Thread, and update the progress bar with the set_progress method
    Progress will do smooth transitions between the current progress and the progress set by the set_progress method
    You can control the speed of the transition with speed and fast_speed arguments
    """

    ended = QtCore.Signal()

    def __init__(
            self,
            window=None,
            name="Progress",
            smooth=True,
            speed=1,
            fast_speed=5,
            auto_close=True):
        """
        :param window: main window to attach the progress bar to
        :param str name: title name of the progress bar
        :param int speed: speed when going from current_progress to goal_progress
        :param int fast_speed: speed when going from current progress to goal_progress when the process is already done
        """
        super(SmksProgressBar, self).__init__()
        if window:
            self.setParent(window, QtCore.Qt.Window)
        self.setWindowTitle(name)
        self.smooth = smooth
        self.speed = speed
        self.fast_speed = fast_speed
        self.current_progress = 0
        self.goal_progress = 0
        self.auto_close = auto_close

        if smooth:
            self.update_timer = QtCore.QTimer(self)
            self.update_timer.timeout.connect(self._update_progress)
            self.start()
        else:
            self.show()

    def start(self):
        self.show()
        self.update_timer.start(40)

    def _update_progress(self):
        """
        Main function connected to the timer, that will update the progress bar
        :return:
        """

        if self.goal_progress > self.current_progress:
            if self.goal_progress == 100:
                self.current_progress += self.fast_speed
                self.current_progress = min(self.current_progress, 100)
            else:
                self.current_progress += self.speed

        self.setValue(self.current_progress)
        QtWidgets.QApplication.processEvents()

        if self.current_progress >= 100 and self.auto_close:
            self.ended.emit()
            self.close()

    def set_progress(self, step, max_step):
        value = int(step/max_step * 100)
        if self.smooth:
            self.goal_progress = value
        else:
            self.setValue(value)


class ProgressSection(QtWidgets.QWidget):

    LOADING_MOVIE = None
    OPENED_INSTANCES = set()

    def __init__(self, parent=None, auto_close=True, smooth=True):
        from kabaret.app import resources
        super(ProgressSection, self).__init__(parent)

        self.message_lbl = QtWidgets.QLabel()
        self.progress_bar = SmksProgressBar(auto_close=auto_close, smooth=smooth)
        self.progress_idle_lbl = QtWidgets.QLabel()
        self._auto_close = True

        if not self.LOADING_MOVIE:
            self.LOADING_MOVIE = QtGui.QMovie(resources.get("icons.gui", "loading.gif"))
            self.LOADING_MOVIE.setScaledSize(QtCore.QSize(25, 25))
            self.LOADING_MOVIE.loopCount()
        self.progress_idle_lbl.setMovie(self.LOADING_MOVIE)

        self.progress_bar.setMaximumHeight(30)
        self.progress_bar.setMinimumWidth(150)
        self.progress_idle_lbl.setMaximumHeight(30)
        self.progress_idle_lbl.setAlignment(QtCore.Qt.AlignCenter)

        self.message_lbl.setWordWrap(True)
        self.message_lbl.setMaximumWidth(450)

        self._layout = QtWidgets.QVBoxLayout(self)
        self.setLayout(self._layout)
        self._layout.addWidget(self.message_lbl)
        self._layout.addStretch()
        self._layout.addWidget(self.progress_idle_lbl)
        self._layout.addWidget(self.progress_bar)

    def set_progress(self, progress_value):
        if progress_value <= 0:
            self.progress_idle_lbl.show()
            self.progress_bar.hide()
        else:
            self.progress_idle_lbl.hide()
            self.progress_bar.show()
        self.progress_bar.set_progress(progress_value, 100)

    def set_step(self, step, step_max):
        if step <= 0:
            self.progress_idle_lbl.show()
            self.progress_bar.hide()
        else:
            self.progress_idle_lbl.hide()
            self.progress_bar.show()
        self.progress_bar.set_progress(step, step_max)

    def set_label_text(self, text):
        self.message_lbl.setText(text)

    def showEvent(self, event):
        super(ProgressSection, self).showEvent(event)
        self.OPENED_INSTANCES.add(self)
        self.LOADING_MOVIE.start()

    def closeEvent(self, event):
        super(ProgressSection, self).closeEvent(event)
        self.OPENED_INSTANCES.remove(self)
        if not self.OPENED_INSTANCES:
            self.LOADING_MOVIE.stop()

    def sizeHint(self):
        size = self.message_lbl.sizeHint()
        margin = self._layout.margin() + self._layout.contentsMargins()
        size.setHeight(size.height() + margin.top() + margin.bottom())
        size.setWidth(size.width() + margin.left() + margin.right())
        if self.progress_idle_lbl.isVisible():
            size.setHeight(size.height()+self.progress_idle_lbl.height())
        else:
            size.setHeight(size.height()+self.progress_bar.height())
        return size

    def __del__(self):
        try:
            self.OPENED_INSTANCES.remove(self)
        except KeyError:
            pass
        else:
            if not self.OPENED_INSTANCES:
                self.LOADING_MOVIE.stop()


class SmksProgressDialog(QtWidgets.QDialog):

    def __init__(self, parent=None, auto_close=True, title="Progress"):
        super(SmksProgressDialog, self).__init__(parent)
        self._progress = dict()  # type: dict[str, ProgressSection]
        self._auto_close = auto_close
        self._layout = QtWidgets.QVBoxLayout(self)
        self.setLayout(self._layout)
        self._original_pos = QtCore.QPoint()
        self._lock_move = True
        self.setWindowTitle(title)

    def add_progress_section(self, section_id, smooth=True):
        if section_id not in self._progress:
            progress = ProgressSection(self, auto_close=self._auto_close, smooth=smooth)
            self._progress[section_id] = progress
            self._layout.addWidget(progress)
            if self._auto_close:
                progress.progress_bar.ended.connect(
                    functools.partial(self.remove_progress_section, section_id)
                )
            self.auto_move()

    def remove_progress_section(self, section_id):
        if section_id not in self._progress:
            return
        progress = self._progress[section_id]
        self._layout.removeWidget(progress)
        progress.deleteLater()
        del self._progress[section_id]
        if not self._progress:
            self.close()
        else:
            self.auto_size()
            self.auto_move()

    def set_label_text(self, section_id, message):
        self._progress[section_id].set_label_text(message)
        self.auto_size()
        self.auto_move()

    def set_progress(self, section_id, progress_value, force_update_gui=False):
        self._progress[section_id].set_progress(progress_value)
        self.auto_size()
        self.auto_move()
        if force_update_gui:
            QtWidgets.QApplication.processEvents()

    def set_step(self, section_id, step, step_max):
        self._progress[section_id].set_step(step, step_max)

    def showEvent(self, event):
        super(SmksProgressDialog, self).showEvent(event)
        self._original_pos = QtCore.QPoint()
        self._lock_move = False
        self.auto_move()

    def resizeEvent(self, event):
        super(SmksProgressDialog, self).resizeEvent(event)
        self.auto_move()

    def sizeHint(self):
        margin = self._layout.margin() + self._layout.contentsMargins()
        width = margin.left()+margin.right()
        height = margin.top()+margin.bottom()
        for section in self._progress.values():
            size = section.sizeHint()
            width = max(width, size.width()) if width else size.width()
            height += size.height() + 10
        return QtCore.QSize(max(width, 250), max(height, 100))

    def auto_move(self):
        if self._original_pos.isNull() or self.pos() == self._original_pos:
            try:
                desktop_geometry = self.screen().availableGeometry()
            except AttributeError:
                pass
            else:
                self._lock_move = True
                self.move(desktop_geometry.x() + (desktop_geometry.width() - self.width()) / 2,
                          (desktop_geometry.height() - self.height()) / 2)
                self._original_pos = self.pos()
                self._lock_move = False

    def auto_size(self):
        if self._original_pos.isNull() or self.pos() == self._original_pos:
            self.resize(self.sizeHint())

    def closeEvent(self, event):
        while self._layout.count():
            self._layout.takeAt(0)
        for section_id in self._progress:
            self._progress[section_id].deleteLater()
        self._progress.clear()
        self._original_pos = QtCore.QPoint()
        super(SmksProgressDialog, self).closeEvent(event)
