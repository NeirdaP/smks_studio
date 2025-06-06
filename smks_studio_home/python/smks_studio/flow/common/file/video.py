from kabaret import flow

from smks_studio.flow.common.action.video import VideoPlayersAction
from .file import File


class VideoExtension(flow.values.ChoiceValue):

    CHOICES = ['mp4', 'mov', 'avi']


class Video(File):

    ICON = 'sequence'

    play = flow.Child(VideoPlayersAction).ui(hidden=True)
    type = flow.Param(VideoExtension.CHOICES[0], VideoExtension).ui(editable=False)

    def path_extension(self):
        return self.type.get()
