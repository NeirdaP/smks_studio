"""
Sound module
"""
import os

from qtpy.QtMultimedia import QMediaPlayer, QMediaContent, QSound
from qtpy import QtWidgets, QtGui, QtCore

from smks_studio.resources import sounds
from kabaret.app import resources
import random

SOUND_FOLDER = os.path.dirname(sounds.__file__)
IGNORE_FOLDER = ["__pycache__"]
KAAMELOTT_FOLDER = "{}/kaamelott".format(SOUND_FOLDER)
THEME_FOLDER = KAAMELOTT_FOLDER
FORMATS = (".mp3", ".wav")


class JobStatusSound(QMediaPlayer):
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
        super(JobStatusSound, self).__init__(parent)
        self.toolbar = toolbar
        self.ready = False
        self.mediaStatusChanged[QMediaPlayer.MediaStatus].connect(self.play_sound)

    def _set_status(self, job_status):
        self.job_status = job_status

    def play_valid(self):
        """
        Plays valid sound
        """
        self._set_status(self.VALID)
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

    def play_error(self):
        """
        Plays error sound
        """
        self._set_status(self.ERROR)
        if self.toolbar:
            self.setVolume(self.toolbar.get_volume())
        self.set_sound()

    def play_sound(self):
        """
        Called when MediaStatus changes
        First buffers the sound to avoid latency, then plays it.
        """
        # Buffer sound before play
        if self.mediaStatus() == QMediaPlayer.MediaStatus.LoadedMedia:
            if not self.ready:
                self.setMuted(True)
                self.play()

        # Play sound
        if self.mediaStatus() == QMediaPlayer.MediaStatus.BufferedMedia:
            if not self.ready:
                self.ready = True
                self.stop()
                self.setMuted(False)

                self.play()

        if self.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
            print("AAAAAAAAAAAA")
            self.deleteLater()

    def __del__(self):
        print("OOOOOOOOOOOOOO")

    def set_sound(self):
        """
        Sets a random sound in the actual status folder from the chosen THEME_FOLDER
        self.job_status needs to be set beforehand (with self._set_status())
        """

        if not self.job_status:
            print("No status given to JobStatusSound, cant get a sound, skipping")
            return

        status_sounds = []
        theme_folder = self.toolbar.get_theme_folder_path()
        status_folder = "{}/{}".format(theme_folder, self.job_status)

        if not os.path.exists(status_folder):
            print("Warning : Folder {} does not exists, no sound will be played".format(status_folder))
            return

        for f in os.listdir(status_folder):
            filepath = os.path.join(status_folder, f)
            if os.path.isfile(filepath):
                if os.path.splitext(filepath)[-1] in FORMATS:
                    status_sounds.append(filepath)

        sound_path = None
        if status_sounds:
            sound_path = random.choice(status_sounds).replace("\\", "/")
        else:
            print("Warning : Status Folder {} is empty, no sound will be played".format(status_folder))
        # sound_path = "E:/system/profiles/rbandet/Desktop/smks_studio/smks_studio_home/python/smks_studio/resources/sounds/kaamelott/error/on_en_a_gros.mp3"

        """
        Steeve Ca marche Pô Lô
        J'essaye de mettre le son en cache avant de le jouer pour éviter les lags à la lecture
        Mais python crash avec une erreur du style "Process finished with exit code -1073741819 (0xC0000005)"
        (self.setMedia(QMediaContent(), buffer))
        
        print("sound_path", sound_path)
        # Buffer sound
        sound_file = QtCore.QFile(sound_path)
        print("sound_file", sound_file)
        sound_file.open(QtCore.QIODevice.ReadOnly)
        print("sound_file_open", sound_file)
        array = QtCore.QByteArray(sound_file.readAll())
        print("array", array)
        buffer = QtCore.QBuffer()
        buffer.setData(array)
        print("buffer", buffer)
        buffer.open(QtCore.QIODevice.ReadOnly)
        print("SETTING MEDIAAAA")
        """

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
        if self.settings.value("volume") is None:
            self.settings.setValue("volume", self.DEFAULT_VOLUME)
        self.setValue(self.settings.value("volume"))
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
        self.settings.setValue("volume", self.value())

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
        self.is_sound_muted = False
        if self.settings.value("is_sound_muted").lower() == "true":
            self.is_sound_muted = True

        self.update_icon()

        self.clicked.connect(self.button_pressed)

    def button_pressed(self):
        if self.is_sound_muted:
            self.unmute()
        else:
            self.mute()

    def mute(self):
        self.is_sound_muted = True
        self.settings.setValue("is_sound_muted", True)
        self.update_icon()

        if self.parent:
            self.parent.mute_sound()

    def unmute(self):
        self.is_sound_muted = False
        self.settings.setValue("is_sound_muted", False)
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
        self.themes = dict()
        super(SoundThemeComboBox, self).__init__(parent)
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
            if folder not in IGNORE_FOLDER:
                folder_path = os.path.join(SOUND_FOLDER, folder)
                if os.path.isdir(folder_path):
                    icon = self._get_icon(folder_path)
                    self.themes[folder] = folder_path

                    if icon:
                        self.addItem(icon, folder)
                    else:
                        self.addItem(folder)

    def get_theme_folder_path(self):
        return self.themes[self.currentText()]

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
            if os.path.isfile(file_path):
                file_name, ext = os.path.splitext(f)
                if ext in self.ICON_EXTENSIONS and file_name == folder_name:
                    icon = QtGui.QIcon(file_path)

                    return icon
        return None


        
        




















