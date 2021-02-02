from kabaret import flow

from smks_studio.flow.common.action.video import VideoPlayersAction
from .file import File


class Video(File):

    play = flow.Child(VideoPlayersAction)

    def path_extension(self):
        # TODO: have a param to make dynamic extension
        return 'mp4'
