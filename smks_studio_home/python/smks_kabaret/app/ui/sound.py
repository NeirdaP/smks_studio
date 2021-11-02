"""
Sound module
"""
import os

from qtpy import QtWidgets, QtGui, QtCore
try:
    from qtpy.QtMultimedia import QMediaPlayer, QMediaContent
except ImportError:
    QMediaPlayer = QtCore.QObject
    QMediaContent = QtCore.QObject
from smks_studio.resources import sounds

import random

SOUND_FOLDER = os.path.dirname(sounds.__file__)
KAAMELOTT_FOLDER = "{}/kaamelott".format(SOUND_FOLDER)
THEME_FOLDER = KAAMELOTT_FOLDER
FORMATS = (".mp3", ".wav")


class StatusSound(QMediaPlayer):
    status = None
    VALID = "valid"
    WARNING = "warning"
    ERROR = "error"

    def __init__(self, parent=None):
        super(StatusSound, self).__init__(parent)

    def set_valid(self):
        self._set_status(self.VALID)
        self.set_sound()

    def set_warning(self):
        self._set_status(self.WARNING)
        self.set_sound()

    def set_error(self):
        self._set_status(self.ERROR)
        self.set_sound()

    def _set_status(self, status):
        self.status = status

    def set_sound(self):

        if not self.status:
            print("No status given to StatusSound, cant get a sound, skipping")
            return

        status_sounds = []
        status_folder = "{}/{}".format(THEME_FOLDER, self.status)

        if not os.path.exists(status_folder):
            print("Folder {} does not exists, cant get a sound, skipping.".format(status_folder))
            return

        for f in os.listdir(status_folder):
            filepath = os.path.join(status_folder, f)
            if os.path.isfile(filepath):
                if os.path.splitext(filepath)[-1] in FORMATS:
                    status_sounds.append(filepath)

        sound = random.choice(status_sounds).replace("\\", "/")
        self.setMedia(QMediaContent(sound))


class SoundSlider(QtWidgets.QSlider):

    def __init__(self, parent, orientation=QtCore.Qt.Horizontal):
        super(SoundSlider, self).__init__(parent=parent, orientation=orientation)

        self.setStyleSheet("QSlider::handle:horizontal {"
                           "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e02b2b, stop:1 #8f8f8f);"
                           "}")
        
    def paintEvent(self, event):
        QtWidgets.QSlider.paintEvent(self, event)

        curr_value = str(self.value())

        painter = QtGui.QPainter(self)
        painter.setPen(QtGui.QPen(QtCore.Qt.white))

        font_metrics = QtGui.QFontMetrics(self.font())
        font_width = font_metrics.boundingRect(str(curr_value)).width()
        font_height = font_metrics.boundingRect(str(curr_value)).height()

        rect = self.geometry()
        if self.orientation() == QtCore.Qt.Horizontal:
            horizontal_x_pos = rect.width() - font_width - 5
            horizontal_y_pos = rect.height()

            painter.drawText(QtCore.QPoint(horizontal_x_pos, horizontal_y_pos), str(curr_value))

        elif self.orientation() == QtCore.Qt.Vertical:
            vertical_x_pos = rect.width() - font_width - 5
            vertical_y_pos = rect.height()

            painter.drawText(QtCore.QPoint(rect.width() / 2.0 - font_width / 2.0, rect.height() - 5), str(curr_value))
        else:
            pass

        painter.drawRect(rect)






