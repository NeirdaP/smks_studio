"""
Sound module
"""
import os
from qtpy.QtMultimedia import QMediaPlayer
from qtpy.QtMultimedia import QMediaContent
from smks_studio.resources import sounds
import random

SOUND_FOLDER = os.path.dirname(sounds.__file__)
KAAMELOTT_FOLDER = "{}/kaamelott".format(SOUND_FOLDER)
VALID_FOLDER = "{}/valid".format(KAAMELOTT_FOLDER)
WARNING_FOLDER = "{}/warning".format(KAAMELOTT_FOLDER)
ERROR_FOLDER = "{}/error".format(KAAMELOTT_FOLDER)
FORMATS = (".mp3", ".wav")


class StatusSound(QMediaPlayer):

    def __init__(self, parent=None):
        super(StatusSound, self).__init__(parent)

    def set_valid(self):
        valid_sound = self.get_valid_sound()
        print("OUUUUUUUUUUUI")
        self.setMedia(valid_sound)
        print("HHHHHHHHHHHHHHHHHHHHHHHH")

    def warning(self):
        pass

    def error(self):
        pass

    def get_valid_sound(self):
        valid_sounds = []
        for f in os.listdir(VALID_FOLDER):
            filepath = os.path.join(VALID_FOLDER, f)
            if os.path.isfile(filepath):
                if os.path.splitext(filepath)[-1] in FORMATS:
                    valid_sounds.append(filepath)

        sound = random.choice(valid_sounds).replace("\\", "/")
        print("IIIIIIIIIIIIII")
        print(sound)
        return QMediaContent(sound)




