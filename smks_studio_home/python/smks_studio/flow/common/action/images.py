# lib imports

import glob
import os
import shutil
import logging
import re

import kabaret.flow as flow
from smks_studio.utils.file import get_image_sequences_from_dir

# smks_studio.flow.neopipe imports
from smks_studio.flow.common.action.edit_action import EditAction, ExploreEditAction, \
    ExtensionBasedEditAction, TextEditorsAction


class PDPlayer(EditAction):
    """
    Run a PDPlayer instance which can play a image sequence. If the sequence contains a meta file, it will use it for
    defining some montage info, in particular for loading sound file
    This meta file should be json describing a dict with a 'sound' attribute containing 'filename', 'offset',
    'source_start', 'source_end'
    """

    TRACK_PROCESS = False

    ICON = 'pdplayer'

    EDITOR_NAME = 'PDPlayer'
    occ_multiply = flow.Param(False).ui(editor='bool', hidden=True)

    _item = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return r"R:\third_party\Pdplayer\pdplayer.exe"

    def _get_shot(self):
        '''
        Must be implemented to have PDPlayer's work area defined correctly
        '''
        return None

    def _get_fps(self):
        '''
        Must be implemented to have PDPlayer's work area defined correctly
        '''
        return 24

    def _get_edited_path(self, button):
        path = self._item.get_first_frame_full_path()
        path = path.replace('/', '\\')
        return path

    def _get_edited_object(self):
        return self._item

    def _get_command_args(self, button):
        import json

        filename = self._get_edited_path(button)
        executable = self._get_executable(button)
        fps = self._get_fps()
        sounds = []
        frame_count = 0

        if os.path.isdir(filename):
            directory = filename
            meta_files = glob.glob1(directory, "*.meta")
            meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''
        else:
            directory, basename = os.path.split(filename)
            meta_file = os.path.join(directory, str(basename.split('.', 1)[0]) + '.meta')
        command = [executable]
        data = {}
        logging.getLogger("kabaret.smks_studio.file").debug("Loading meta: %r" % meta_file)
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            sounds = data.get("sounds", [])
            if data.get("sound"):
                sounds.append(data.get("sound"))
            fps = data.get("frame_rate", fps)

        if data:
            frame_count = data.get('frame_count')
            command += ["--fps=%s" % fps]
        else:
            command.append("--fps=%s" % self._get_fps())
            shot = self._get_shot()
            if shot is not None:
                try:
                    wa_end = shot.montage.nb_frames.get()
                except AttributeError:
                    pass
                else:
                    frame_count = wa_end
        for sound in sounds:
            command += [os.path.join(directory, sound["filename"]), "--begin=%s" % int(sound["offset"]),
                        "--in_point=%s" % sound["source_start"], "--out_point=%s" % sound["source_end"]]
        command.append(filename)
        if self.occ_multiply.get():
            command.append('--blend=multiply')

        if frame_count:
            command += ["--timeline=%s" % frame_count, "--wa_begin=0", "--wa_end=%s" % frame_count]
        return command


class DJVPlayer(EditAction):
    _item = flow.Parent()

    TRACK_PROCESS = False

    ICON = 'djv'

    EDITOR_NAME = 'DJV'

    @classmethod
    def get_default_executable(cls, button):
        return r"R:\third_party\DJV\VALID\bin\djv.exe"

    def _get_edited_path(self, button):
        path = self._item.get_first_frame_full_path()
        path = path.replace('/', '\\')
        return path

    def _get_edited_object(self):
        return self._item


class RVPlayer(EditAction):
    _item = flow.Parent()

    TRACK_PROCESS = False

    ICON = "rv"

    EDITOR_NAME = "RV"

    @classmethod
    def get_default_executable(cls, button):
        return r"C:\software\OpenRV\bin\rv.exe"

    def _get_edited_path(self, button):
        path = self._item.get_first_frame_full_path()
        path = path.replace("/", "\\")
        return path

    def _get_edited_object(self):
        return self._item


class VersionChoice(flow.values.ChoiceValue):
    DEFAULT = '<Last Version>'

    _player_action = flow.Parent()

    def __init__(self, parent, name):
        super(VersionChoice, self).__init__(parent, name)
        self._versions = []

    @classmethod
    def get_default_value(cls):
        return cls.DEFAULT

    def choices(self):
        self._versions = self._player_action._get_versioned_folder().get_versions()
        return self._versions

    def set_new_version(self):
        self.set(self.choices()[0])

    def get(self):
        v = super(VersionChoice, self).get()
        if not self._versions:
            self._versions = self.choices()
        if self._versions and v not in self._versions:
            v = self._versions[0]
        return v

    def set(self, value):
        choices = self.choices()
        if value not in choices:
            value = choices[0]
        super(VersionChoice, self).set(value)

    def resolve_version(self):
        v = super(VersionChoice, self).get()
        if not self._versions:
            self._versions = self.choices()
        if self._versions and v not in self._versions:
            v = self._versions[0]
        return v


class RVPlayerVersions(RVPlayer):
    '''
    NB: This will only work with png images :/
    '''

    EDITOR_NAME = 'RVPlayer Versions'

    version = flow.Param('', VersionChoice)

    CANCEL, OK = 'Cancel', 'Play'

    def allow_context(self, context):
        folder = self._get_versioned_folder()
        return os.path.isdir(folder.path())

    def needs_dialog(self):
        return True

    def _get_versioned_folder(self):
        raise NotImplementedError()

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def _get_edited_path(self, button):
        folder = self._get_versioned_folder()
        if self.version.get_default_value() and self.version.get():
            return folder.get_version_path(version=self.version.get(), in_repo=True)
        return ''

    def _get_command_args(self, button):
        '''
        Override command args to get image sequences in 
        '''
        filename = os.path.normpath(self._get_edited_path(button))
        if os.path.isdir(filename):
            filenames = [re.sub("\.([0-9]+)\.", ".#.", frame) for frame in get_image_sequences_from_dir(filename)]
        else:
            filenames = [filename]

        executable = self._get_executable(button)
        if not executable:
            raise RuntimeError("Cannot find executable for %s" % self.name())        
        if not os.path.exists(filename):
            raise RuntimeError("The file/folder %r does not exist!"
                               % filename)
        if not filenames:
            raise RuntimeError("Could not find any image sequences in the following folder: %r. \
                               Check output products" % filename)
        command_args = [executable]
        command_args.extend(filenames)
        return command_args


class MrViewer(EditAction):
    ICON = 'mrviewer'

    EDITOR_NAME = 'MrViewer'

    _item = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return r'R:\third_party\mrViewer\VALID\bin\mrViewer.exe'

    def _get_edited_object(self):
        return None

    def get_frames_range(self):
        return 0, 0

    def _get_edited_path(self, button):
        return self._item.get_first_frame_full_path()

    def _get_to_open(self, button):
        return [self._get_edited_path(button)]

    def _get_command_args(self, button):
        fps = self.get_image_settings().frame_rate.get()
        to_open = self._get_to_open(button)
        executable = self._get_executable(button)
        cmd = [executable, '--fps', str(fps)] + to_open
        range = self.get_frames_range()
        if range[0] != range[1]:
            cmd.append('%s-%s' % range)
        return cmd

    def get_image_settings(self):
        parent = self._mng.parent
        while parent is not None:
            try:
                return parent.get_image_settings()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent
        return self.root().project().get_settings().image


class MrViewerReels(MrViewer):
    PLAY_SEQ = '- Play Sequence -'
    VERSIONS_STACK = '- Versions Stack -'
    MODES = (
        PLAY_SEQ,
        VERSIONS_STACK
    )

    def _get_reel_folder(self):
        project = self.root().project()
        work_path = os.path.dirname(self._item.get_first_frame_full_path())
        repo, sub = project.get_repo_path(work_path)
        return repo + sub

    def get_buttons(self):
        self.message.set('Select what you want to load')

        d = self._get_reel_folder()
        reels = [i.split('.', 1)[0] for i in glob.glob1(d, '*.reel')]
        reels.insert(0, self.PLAY_SEQ)
        reels.append(self.VERSIONS_STACK)
        return reels

    def _get_to_open(self, button):
        to_open = []
        if button not in self.MODES:
            to_open = [os.path.join(self._get_reel_folder(), button + '.reel')]
        else:
            if button == self.PLAY_SEQ:
                # to_open = [self._item.get_first_frame_full_path()]
                raise ValueError('Unknown button %r' % (button,))
        return to_open
