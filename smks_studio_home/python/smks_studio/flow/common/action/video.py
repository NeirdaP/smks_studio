import os

from kabaret import flow

from .edit_action import EditAction


class MediaPlayerClassic(EditAction):
    EDITOR_NAME = 'Media Player Classic'

    _item = flow.Parent()

    def _get_edited_path(self, button):
        path = self._item.path().replace('/', '\\')
        return path

    def _get_executable(self, button):
        return r"C:\Program Files (x86)\K-Lite Codec Pack\Media Player Classic\mpc-hc.exe"

    def _get_edited_object(self):
        return self._item


class VLC(EditAction):
    EDITOR_NAME = 'VLC'

    _item = flow.Parent()

    def _get_edited_path(self, button):
        path = self._item.path().replace('/', '\\')
        return path

    def _get_executable(self, button):
        p = r'C:\Program Files (x86)\VideoLAN\VLC\vlc.exe'
        if os.path.exists(p):
            return p

        p = r"C:\Program Files\VideoLAN\VLC\vlc.exe"
        return p

    def _get_edited_object(self):
        return self._item


class QuickTime(EditAction):
    ICON = 'quicktime'

    EDITOR_NAME = 'QuickTime'

    _item = flow.Parent()

    def _get_edited_path(self, button):
        path = self._item.path().replace('/', '\\')
        return path

    def _get_executable(self, button):
        path = r'C:\Program Files (x86)\(x86)\QuickTime\QuickTimePlayer.exe'
        if not os.path.exists(path):
            path = r'C:\Program Files (x86)\QuickTime\QuickTimePlayer.exe'
        return path

    def _get_edited_object(self):
        return self._item
