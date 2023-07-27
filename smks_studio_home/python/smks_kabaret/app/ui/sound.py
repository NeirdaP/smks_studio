"""
Sound module
"""
import os
import logging
from collections import defaultdict

from qtpy import QtWidgets, QtGui, QtCore
from qtpy.QtMultimedia import QMediaPlayer, QMediaContent, QSound

from smks_studio.resources import sounds
from smks_studio.utils import file
from kabaret.app import resources

import random

SOUND_FOLDER = os.path.dirname(sounds.__file__)
IGNORE_FOLDER = ["__pycache__"]
FORMATS = (".mp3", ".wav")


class JobStatusSoundPlayer(QMediaPlayer):
    """
    Used to play a sound when a job has ended
    use play_error, play_warning, or play_valid methods depending on the job status
    """
    job_status = None

    # status constants
    VALID = "valid"
    WARNING = "warning"
    ERROR = "error"

    def __init__(self, parent=None, toolbar=None):
        """
        :param parent: Application instance
        :param toolbar: Toolbar
        """
        super(JobStatusSoundPlayer, self).__init__(parent)
        self.toolbar = toolbar
        self.mediaStatusChanged[QMediaPlayer.MediaStatus].connect(self.play_sound)
        self.status_sounds = self._get_sounds()

    def initialize_sound(self):
        """
        Initialises Qt sound system
        Plays a muted sound at startup, to avoid hiccups on first played sound
        NOTE: not very clean but it works and I did not find any other way, so screw it
        """
        self.setMuted(True)
        self.play_valid()

    def _set_status(self, job_status):
        self.job_status = job_status

    def play_error(self):
        """
        Plays error sound
        """
        self._set_status(self.ERROR)
        if self.toolbar:
            self.setVolume(self.toolbar.get_volume())
        self.set_sound()

    def play_warning(self):
        """
        Plays warning sound
        """
        self._set_status(self.WARNING)
        if self.toolbar:
            self.setVolume(self.toolbar.get_volume())
        self.set_sound()

    def play_valid(self):
        """
        Plays valid sound
        """
        self._set_status(self.VALID)
        if self.toolbar:
            self.setVolume(self.toolbar.get_volume())
        self.set_sound()

    def play_sound(self):
        """
        Called when MediaStatus changes
        """
        # Play sound
        if self.mediaStatus() == QMediaPlayer.MediaStatus.LoadedMedia:
            self.play()

    def _get_sounds(self):
        """
        Gets all status sounds of the current theme
        returns a dict, with a list of sound paths for each status
        :return: dict("valid": [sound_paths],
                    "warning": [sound_paths],
                    "error": [sound_paths])
        """
        status_sounds = defaultdict(list)
        if self.toolbar:
            theme_folder = self.toolbar.get_theme_folder_path()
        else:
            theme_folder = os.path.join(os.path.dirname(sounds.__file__), "kabaret")

        logger = logging.getLogger("kabaret.smks_studio")

        for status in (self.VALID, self.WARNING, self.ERROR):

            status_folder = os.path.join(theme_folder, status)

            if not os.path.exists(status_folder):
                logger.debug("Warning : Folder {} does not exists, no sound will be played".format(status_folder))
                return

            for f in os.listdir(status_folder):
                filepath = os.path.join(status_folder, f)
                if os.path.isfile(filepath):
                    if os.path.splitext(filepath)[-1] in FORMATS:
                        status_sounds[status].append(filepath)

        return status_sounds

    def set_sound(self):
        """
        Sets a random sound out of the actual status folder from the chosen theme folder (default is kabaret)
        self.job_status needs to be set beforehand (with self._set_status())
        """

        logger = logging.getLogger("kabaret.smks_studio")
        if not self.job_status:
            logger.debug("No status given to JobStatusSound, cant get a sound, skipping")
            return

        sound_path = None
        if self.status_sounds.get(self.job_status):
            sound_path = random.choice(self.status_sounds.get(self.job_status)).replace("\\", "/")
        else:
            theme = self.toolbar.get_theme()
            logger.debug("Warning : No {} sound found for {} theme, no sound will be played".format(self.job_status,
                                                                                                    theme))
        self.setMedia(QMediaContent(sound_path))


class VolumeSlider(QtWidgets.QSlider):

    DEFAULT_VOLUME = 50

    def __init__(self, parent=None, orientation=QtCore.Qt.Horizontal):
        super(VolumeSlider, self).__init__(parent=parent, orientation=orientation)
        self.setMinimum(0)
        self.setMaximum(100)
        self.setMaximumWidth(200)

        self.setStyleSheet("QSlider::handle:horizontal {"
                           "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e02b2b, stop:1 #8f8f8f);"
                           "}")
        self.settings = QtCore.QSettings()
        if self.settings.value("status_sound/volume") is None:
            self.settings.setValue("status_sound/volume", self.DEFAULT_VOLUME)
        self.setValue(self.settings.value("status_sound/volume"))
        if parent:
            self.valueChanged.connect(parent.set_volume)

    def paintEvent(self, event):
        QtWidgets.QSlider.paintEvent(self, event)

        curr_value = str(self.value())

        painter = QtGui.QPainter(self)
        painter.setPen(QtGui.QPen(QtCore.Qt.white))

        font_metrics = QtGui.QFontMetrics(self.font())
        font_width = font_metrics.boundingRect(str(curr_value)).width()

        rect = self.geometry()
        if self.orientation() == QtCore.Qt.Horizontal:
            horizontal_x_pos = rect.width() - font_width - 5
            horizontal_y_pos = rect.height()

            painter.drawText(QtCore.QPoint(horizontal_x_pos, horizontal_y_pos), str(curr_value))

        elif self.orientation() == QtCore.Qt.Vertical:
            painter.drawText(QtCore.QPoint(rect.width() / 2.0 - font_width / 2.0, rect.height() - 5), str(curr_value))

        else:
            pass

        painter.drawRect(rect)

    def save_settings(self):
        self.settings.setValue("status_sound/volume", self.value())

    def set_volume(self, volume):
        self.setValue(volume)
        self.save_settings()

    def get_volume(self):
        return self.value()


class MuteButton(QtWidgets.QPushButton):

    def __init__(self, parent=None):
        super(MuteButton, self).__init__(parent)
        self.parent = parent
        self.settings = QtCore.QSettings()

        if self.settings.value("is_sound_muted") is None:
            self.settings.setValue("is_sound_muted", 0)

        self.is_sound_muted = bool(self.settings.value("is_sound_muted"))

        self.update_icon()

        self.clicked.connect(self.button_pressed)

    def button_pressed(self):
        if self.is_sound_muted:
            self.unmute()
        else:
            self.mute()

    def mute(self):
        self.is_sound_muted = 1
        self.settings.setValue("is_sound_muted", 1)
        self.update_icon()

        if self.parent:
            self.parent.mute_sound()

    def unmute(self):
        self.is_sound_muted = 0
        self.settings.setValue("is_sound_muted", 0)
        self.update_icon()

        if self.parent:
            self.parent.unmute_sound()

    def update_icon(self):
        if self.is_sound_muted:

            icon = resources.get_icon(('icons.flow', 'mute'))
            self.setIcon(icon)
        else:
            icon = resources.get_icon(('icons.flow', 'volume'))
            self.setIcon(icon)


class SoundThemeComboBox(QtWidgets.QComboBox):

    """
    Combo Box in the toolbar of Kabaret
    Used to choose a theme for the sounds played in Kabaret
    You can add a custom theme by adding a folder in the smks_studio.resources.sounds package
    You must have three folders in it : error, valid and warning, with sounds inside of it
    You can give an icon by placing an image with the same name as the theme in the theme folder

    Example of a sound theme folder:
    -kaamelott
        -kaamelott.png # not mandatory but its better to have an icon ;)
        -error
            -bon_ben_revolte.mp3
            -cest_de_la_merde.mp3
            -cest_honteux.mp3
            -etc

        -valid
            -merci_de_rien.mp3
            -tres_bien.mp3
            -victoriae_mundis.mp3
            -etc

        -warning
            -chui_un_marteau_moi.mp3
            -faut-y-aller-a-la-zob.mp3
            -interprete.mp3
    """

    DEFAULT_THEME = "kabaret"
    ICON_EXTENSIONS = [".jpg", ".jpeg", ".png", ".svg", ".ico"]

    def __init__(self, parent):
        super(SoundThemeComboBox, self).__init__(parent)

        self.themes = dict()
        self.settings = QtCore.QSettings()
        self._init_theme_choices()

        self.load_settings()

        self.currentIndexChanged.connect(self.save_settings)

    def load_settings(self):
        """
        Loads saved settings if they exist, else load default settings
        """
        if self.settings.value("sound_theme_name") is None:
            self._load_default_settings()
        else:
            self._load_saved_settings()

    def _load_default_settings(self):
        default_index = self.findText(self.DEFAULT_THEME)

        if default_index == -1:
            default_index = 0

        self.setCurrentIndex(default_index)

    def _load_saved_settings(self):
        settings_index = self.findText(self.settings.value("sound_theme_name"))
        self.setCurrentIndex(settings_index)

    def _init_theme_choices(self):

        """
        Initializes the combo box choices with all the sound theme folders found
        """
        for folder in os.listdir(SOUND_FOLDER):
            if folder in IGNORE_FOLDER:
                continue

            folder_path = os.path.join(SOUND_FOLDER, folder)

            if not os.path.isdir(folder_path):
                continue

            icon = self._get_icon(folder_path)
            self.themes[folder] = folder_path

            if icon:
                self.addItem(icon, folder)
            else:
                self.addItem(folder)

    def get_theme_folder_path(self):
        return self.themes[self.currentText()]

    def get_theme(self):
        return self.currentText()

    def save_settings(self):
        """
        Saves settings with current sound theme
        """
        self.settings.setValue("sound_theme_name", self.currentText())

    def _get_icon(self, folder_path):
        """
        Gets the icon from a theme folder (must have the same name as its theme folder)
        :param folder_path: theme folder path where to look for the icon
        :return: QIcon or None if no icon found
        """

        folder_name = os.path.basename(folder_path)

        for f in os.listdir(folder_path):
            file_path = os.path.join(folder_path, f)
            file_name, ext = os.path.splitext(f)

            if file.is_image(file_path) and file_name == folder_name:
                icon = QtGui.QIcon(file_path)

                return icon
        return None
