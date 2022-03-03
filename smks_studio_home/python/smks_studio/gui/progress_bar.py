from qtpy import QtWidgets, QtCore


class ProgressBar(QtWidgets.QProgressBar):
    """
    Progress bar for processes outside of smks_studio
    Start your process in a Thread, and update the progress bar with the set_progress method
    Progress will do smooth transitions between the current progress and the progress set by the set_progress method
    You can control the speed of the transition with speed and fast_speed arguments
    """
    def __init__(self, window=None, name="Progress", speed=1, fast_speed=5):
        """
        :param window: main window to attach the progress bar to
        :param str name: title name of the progress bar
        :param int speed: speed when going from current_progress to goal_progress
        :param int fast_speed: speed when going from current progress to goal_progress when the process is already done
        """
        super(ProgressBar, self).__init__()
        if window:
            self.setParent(window, QtCore.Qt.Window)
        self.setWindowTitle(name)
        self.setFixedSize(300, 50)
        self.speed = speed
        self.fast_speed = fast_speed
        self.current_progress = 0
        self.goal_progress = 0
        self.update_timer = QtCore.QTimer(self)
        self.update_timer.timeout.connect(self._update_progress)
        self.start()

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
                if self.goal_progress - self.current_progress < self.fast_speed:
                    self.current_progress += self.goal_progress - self.current_progress
                else:
                    self.current_progress += self.fast_speed
            else:
                self.current_progress += self.speed

        self.setValue(self.current_progress)

        if self.current_progress == 100:
            self.close()

    def set_progress(self, step, max_step):
        self.goal_progress = int(step/max_step * 100)