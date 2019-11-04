# lib imports

import glob
import os
import shutil
import logging

import kabaret.flow as flow
from .entry import Entry
from ..path import FolderMixin
from .. import url_to_path

# smks_studio.flow.neopipe imports
from ...action.edit_action import EditAction, ExploreEditAction, ExtensionBasedEditAction, TextEditorsAction
from ..video import VLC, QuickTime, MediaPlayerClassic


class ExploreBrowserAction(ExploreEditAction):

    def _get_edited_path(self, button):
        browser = self._file
        path = self._get_longest_existing_dir_path(
            browser.get_root_path().replace('//', '/')
        )
        return path


class _ConnectFileToFolderConnectAction(flow.ConnectAction):
    
    ACTION_NAME = '!!!ABSTRACT CLASS!!!'
    
    _browser = flow.Parent()

    def filter_url(self, urls):
        urls = [url_to_path(url.replace('file:', '')) for url in urls]
        return [url for url in urls if os.path.exists(url)]

    def accept_label(self, objects, urls):
        urls = self.filter_url(urls)
        if urls:
            return '%s %i File(s) here' % (self.ACTION_NAME, len(urls))
        return None

    def run(self, objects, urls):
        urls = self.filter_url(urls)
        self._do_it(urls)

    def _do_it(self, urls):
        raise NotImplementedError


class CopyFileToFolderConnectAction(_ConnectFileToFolderConnectAction):

    ACTION_NAME = 'Copy'

    def _do_it(self, urls):
        for path in urls:
            self._browser.copy_file_here(path)
        self._browser.refresh_cache()
        self._browser.touch()


class MoveFileToFolderConnectAction(_ConnectFileToFolderConnectAction):
    
    ACTION_NAME = 'Move /!\\'

    def _do_it(self, urls):
        for path in urls:
            self._browser.move_file_here(path)
        self._browser.refresh_cache()
        self._browser.touch()


class CreateSubfolderAction(flow.Action):
    
    _browser = flow.Parent()
    
    folder_name = flow.Param('SubFolder')

    def get_buttons(self):
        return ['Create']

    def needs_dialog(self):
        return True
    
    def run(self, button):
        if button != 'Create':
            self.message.set('Unknow button %r' % (button,))
            return self.get_result(close=False)
        
        path = self._browser.get_import_path()+'/'+self.folder_name.get()
        if os.path.exists(path):
            self.message.set('The path\n%s\nalready exists!' % (path,))
            return self.get_result(close=False)
        os.makedirs(path) 
        self._browser.touch()


class InitializeFolderAction(flow.Action):
    _browser = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        path = self._browser.get_import_path()
        if os.path.exists(path):
            pass
        os.makedirs(path)
        self._browser.touch()


class ImportFileAction(flow.Action):

    _dest_directory = flow.Parent()
    last_directory = flow.Param('').ui(hidden=True)

    def __init__(self, parent, name):
        super(ImportFileAction, self).__init__(parent, name)
        if not self.last_directory.get():
            self.last_directory.set(os.path.expanduser('~'))

    def allow_context(self, context):
        destination_folder = self._dest_directory.path.get()
        return destination_folder and (os.path.isdir(destination_folder) or not os.path.exists(destination_folder))

    def needs_dialog(self):
        return False

    def run(self, button):
        import shutil
        from qtpy import QtWidgets

        filename, ok = QtWidgets.QFileDialog.getOpenFileName(None, "Import File",  self.last_directory.get())
        if ok is not False and filename:
            if os.path.exists(filename):
                self.last_directory.set(os.path.dirname(filename))
            self._dest_directory.copy_file_here(filename)
            self._dest_directory.refresh_cache()
            self._dest_directory.touch()


class Browser(flow.DynamicMap):

    _show_sequences = flow.Param(True).ui(editor='bool').ui(hidden=True)
    create = flow.Child(InitializeFolderAction)
    create_subfolder = flow.Child(CreateSubfolderAction)
    explore = flow.Child(ExploreBrowserAction)
    import_file = flow.Child(ImportFileAction)

    _copy_file_here = flow.Child(CopyFileToFolderConnectAction)
    _move_file_here = flow.Child(MoveFileToFolderConnectAction)
    
    path = flow.Computed()

    @classmethod
    def mapped_type(cls):
        return BrowserItem

    def __init__(self, parent, name):
        super(Browser, self).__init__(parent, name)
        self._entry_cache = {}
        self._current_element_count = 0

    def __len__(self):
        """
        avoid refresh cache while we just asking number of items
        """
        self.ensure_cache_is_updated()
        return len(self._entry_cache)

    def get_root_path(self):
        '''
        Subclasses must implemented this and return the path to browse.
        '''
        raise NotImplementedError()

    def compute_child_value(self, child_value):
        if child_value == self.path:
            self.path.set(self.get_root_path())
        else:
            super(Browser, self).compute_child_value(child_value)

    def refresh_cache(self):
        self.clear()
        path = self.path.get()
        self._current_element_count = len(os.listdir(path))
        entry = Entry.from_path(path, path, '')
        content = entry.content(show_sequences=self._show_sequences.get())

        # content.sort(cmp=lambda a, b: a.basename < b.basename)
        for i, e in enumerate(content):
            attr_name = 'C%04i' % (i,)
            self._entry_cache[attr_name] = e

    def ensure_cache_is_updated(self):
        if not os.path.exists(self.path.get()):
            return
        if self._current_element_count != len(os.listdir(self.path.get())):
            self.refresh_cache()

    def has_mapped_name(self, name):
        self.ensure_cache_is_updated()
        return name in self._entry_cache.keys()

    def mapped_names(self, page_num=0, page_size=None):
        self.ensure_cache_is_updated()
        return sorted(self._entry_cache.keys())

    def _configure_child(self, child):
        child.set_file_entry(self._entry_cache[child.name()])

    def columns(self):
        return ['File', 'Modif. Date']

    def _fill_row_cells(self, row, item):
        from time import strftime, gmtime
        from ..file import File

        row['File'] = item.display_name.get()
        modif = File.file_modification_date(item.full_path.get())
        if modif:
            modif = strftime("%d %b %Y %H:%M:%S", gmtime(modif))
        else:
            modif = 'x'
        row['Modif. Date'] = modif

        # row['Creation. Date'] = strftime("%d %b %Y %H:%M:%S", gmtime(File.file_creation_date(item.full_path.get())))

    def _fill_row_style(self, style, item, row):
        super(Browser, self)._fill_row_style(style, item, row)
        if not os.path.exists(item.full_path.get()):
            style['icon'] = 'dead_file'

    def _get_mapped_item_type(self, mapped_name):
        if self._entry_cache[mapped_name].is_seq():
            return SeqItem

        elif self._entry_cache[mapped_name].is_dir():
            return DirItem

        else:
            return FileItem

    def get_import_path(self):
        return self.path.get()

    def prepare_destination_path(self, path):
        dst = self.get_import_path()
        try:
            os.makedirs(dst)
        except OSError:
            pass
        destination_file = os.path.join(dst, os.path.basename(path))
        if os.path.exists(destination_file):
            base, ext = os.path.splitext(destination_file)
            i = 1
            backup = base + ".%04d" % i + ext
            while os.path.exists(backup):
                i = i + 1
                backup = base + ".%04d" % i + ext
            shutil.copyfile(destination_file, backup)
        return destination_file

    def copy_file_here(self, path):
        shutil.copyfile(path, self.prepare_destination_path(path))

    def move_file_here(self, path):
        shutil.move(path, self.prepare_destination_path(path))

    def clear(self):
        item_names = self._entry_cache.keys()
        for name in item_names:
            try:
                self._mng.destroy_child(name)
            except flow.MissingChildError:
                pass  # not yet instantiated
        self._entry_cache.clear()

        
class OpenAction(ExtensionBasedEditAction):

    def _get_edited_path(self, button):
        path = self._file.full_path.get()
        return path.replace('/', '\\')

class TextEditAction(TextEditorsAction):

    def _get_edited_path(self, button):
        path = self._file.full_path.get()
        return path.replace('/', '\\')


class ExploreItem(ExploreEditAction):

    def _get_edited_path(self, button):
        path = self._file.full_path.get()
        path = self._get_longest_existing_dir_path(path.replace('//', '/'))
        return path


class ConversionPreset(flow.values.ChoiceValue):

    def choices(self):
        admin = self.root().project().admin
        return admin.conversion_presets.mapped_names()

    def get_preset(self):
        admin = self.root().project().admin
        return admin.conversion_presets.get_mapped(self.get())

    def default(self):
        return self.choices()[0]


class ConvertVideoAction(EditAction):

    _item = flow.Parent()

    conversion_preset = flow.Param("", ConversionPreset).watched()
    export_path = flow.Param("")
    export_name = flow.Param("")

    FAIL, CANCEL, OK = "Cancel", "Hmmm finally, Don't do that", "Time to Export !"

    def needs_dialog(self):
        return True

    def source_path(self):
        return self._item.full_path.get()

    def get_buttons(self):
        import os
        from ..video import ConvertVideo

        if not self.conversion_preset.choices():
            self.message.set("<font color='red'>There is no preset</font>")
            return [self.FAIL]

        if not self.conversion_preset.get():
            self.conversion_preset.set(self.conversion_preset.default())

        preset = self.conversion_preset.get_preset()

        path = self.source_path()
        mins, seconds = "<minutes>", "<seconds>"
        width, height = preset.frame_width.get(), preset.frame_height.get()
        if self.export_name.get():
            basename = self.export_name.get().split('[')[0]
        else:
            basename = os.path.basename(path)
        if os.path.isdir(path):
            frame_rate = preset.frame_rate.get()
            info = ConvertVideo.get_sequence_info(path, frame_rate)
            if info:
                mins, seconds = info['minutes'], info['seconds']
                if not width:
                    width = info.get("width", width)
                    height = info.get("height", height)
            else:
                try:
                    seconds = len([filename for filename in os.listdir(path)
                                   if not filename.startswith('.') and not filename.endswith('.db')]) / int(frame_rate)
                except OSError:
                    seconds = 0
                mins, seconds = ('%02d' % int(seconds / 60)), ('%02d' % (seconds % 60))
        else:
            info = ConvertVideo.get_video_info(path)
            if info:
                mins, seconds = info['minutes'], info['seconds']
                if not width:
                    width = info.get("width", width)
                    height = info.get("height", height)
        preset = self.conversion_preset.get_preset()
        self.export_name.set("%s[%sx%s_%smin%s].%s" % (
                                 basename, width, height,
                                 mins, seconds, preset.output_video_format.get_format().lower()
                             ))
        self.export_path.set(os.path.dirname(path))
        self.message.set("Convert %r to:" % path)
        return [self.CANCEL, self.OK]

    def child_value_changed(self, child_value):
        if child_value is self.conversion_preset:
            import re
            preset = self.conversion_preset.get_preset()
            export_name = self.export_name.get()
            match = re.search("\d+x\d+", export_name)
            if match:
                export_name = export_name.replace(match.group(), "%dx%d" % (preset.frame_width.get(), preset.frame_height.get()))
                self.export_name.set(export_name)
            return
        return super(ConvertVideoAction, self).child_value_changed(child_value)

    def allow_context(self, context):
        import os
        path = self.source_path()
        return os.path.isdir(path) or path.endswith('.mov') or path.endswith('.mp4') or path.endswith('.avi')

    def _get_edited_path(self, button):
        path = self.source_path()
        return path

    @classmethod
    def get_default_executable(cls, button):
        from ..video import ConvertVideo
        return ConvertVideo.executable()

    def _get_executable(self, button):
        return self.get_default_executable(button)

    def _get_command_args(self, button):
        from ..video import ConvertVideo
        from datetime import datetime

        export_path = os.path.join(self.export_path.get(), datetime.now().strftime("Export_%y_%m_%d__%H_%M"),
                                   self.export_name.get())
        preset = self.conversion_preset.get_preset()

        args = ConvertVideo.build_command_args(self._get_edited_path(button), export_path, **preset.get_parameters())
        logging.getLogger('kabaret.organ.file').debug(repr(args))
        return args

    def run(self, button):
        import subprocess

        if button in [self.CANCEL, self.FAIL]:
            return

        if '<' in self.export_name.get() or '>' in self.export_name.get():
            self.message.set("<font color='red'>Please set a valid filename !</font>")
            return self.get_result(close=False)

        self.message.set('Running the %s.' % (self.EDITOR_NAME,))

        command_args = self._get_command_args(button)
        command_args = ['start', 'cmd', '/K'] + command_args  # use /K instead of /C to keep shell open ?
        popen = subprocess.Popen(command_args, shell=True, env=os.environ)
        if self.TRACK_PROCESS:
            self.popen = popen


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
    occ_multiply = flow.Param(False).ui(editor='bool')

    _item = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return 'I:/bin/Pdplayer/pdplayer.exe'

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
        if os.path.isdir(filename):
            directory = filename
            meta_files = glob.glob1(directory, "*.meta")
            meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''
        else:
            directory, basename = os.path.split(filename)
            meta_file = os.path.join(directory, basename.split('.', 1)[0] + '.meta')
        command = [executable]
        data = {}
        logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            sound = data.get("sound")
            if sound:
                sound_path = os.path.join(directory, sound["filename"])
                command += [sound_path, "--begin=%s" % (int(sound["offset"]) + 3),
                            "--in_point=%s" % sound["source_start"], "--out_point=%s" % sound["source_end"]]
        command.append(filename)
        if data:
            command += ["--fps=%s" % self._get_fps(), "--timeline=%s" % data.get('frame_count'), "--wa_begin=0",
                        "--wa_end=%s" % data.get('frame_count')]
        else:
            command.append("--fps=%s" % self._get_fps())
            shot = self._get_shot()
            if shot:
                wa_end = shot.montage.nb_frames.get()
                command += ["--timeline=%s" % wa_end, "--wa_begin=0", "--wa_end=%s" % wa_end]
        if self.occ_multiply.get():
            command.append('--blend=multiply')
        return command


class BABPDPlayer(PDPlayer):

    def _get_edited_paths(self, button):
        return [self._get_edited_path(button)]

    def _get_command_args(self, button):

        import json

        files = self._get_edited_paths(button)
        executable = self._get_executable(button)
        command = [executable]

        sounds = set()
        begin = 0
        fps = self._get_fps()
        wa_end = 0
        for filename in files:
            if os.path.isdir(filename):
                directory = filename
                meta_files = glob.glob1(directory, "*.meta")
                meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''
            else:
                directory, basename = os.path.split(filename)
                meta_file = os.path.join(directory, basename.split('.', 1)[0] + '.meta')
            data = {}
            if os.path.exists(meta_file):
                with open(meta_file) as fp:
                    data = json.load(fp)
                sound = data.get("sound")
                if sound and sound["filename"] not in sounds:
                    sound_path = os.path.join(directory, sound["filename"])
                    command += [sound_path, "--begin=%s" % (int(sound["offset"]) + 3),
                                "--in_point=%s" % sound["source_start"], "--out_point=%s" % sound["source_end"]]
                    sounds.add(sound["filename"])
            command.append(filename)

            if data:
                wa_end = begin + int(data.get('frame_count'))
                fps = data.get('frame_rate', fps)
            else:
                shot = self._get_shot()
                if not shot:
                    continue
                fps = shot.get_settings().image.frame_rate.get()
                wa_end = begin + int(shot.montage.nb_frames.get())

            command += ["--begin=%d" % begin]
            if self.occ_multiply.get():
                command.append('--blend=multiply')
            begin = wa_end + 1
        command += ["--timeline=%d" % wa_end, "--fps=%s" % fps, "--wa_begin=0", "--wa_end=%d" % wa_end]
        return command


class VersionChoice(flow.values.ChoiceValue):
    DEFAULT = '<New Version>'

    _player_action = flow.Parent()

    def choices(self):
        versions = self._player_action._get_versioned_folder().get_incremental_versions()
        return versions

    def set_new_version(self):
        self.set(self.choices()[0])

    def get(self):
        v = super(VersionChoice, self).get()
        choices = self.choices()
        if v not in choices:
            v = choices[0]
        return v

    def set(self, value):
        choices = self.choices()
        if value not in choices:
            value = choices[0]
        super(VersionChoice, self).set(value)

    def resolve_version(self):
        value = self.get()
        if value == self.DEFAULT:
            value = self.choices()[0]
        return value


class PDPlayerVersions(PDPlayer):
    '''
    NB: This will only work with png images :/
    '''

    EDITOR_NAME = 'PDPlayer Versions'

    version = flow.Param('', VersionChoice)

    CANCEL, OK = 'Cancel', 'Play'

    def needs_dialog(self):
        return True

    def _get_versioned_folder(self):
        raise NotImplementedError()

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def _get_edited_path(self, button):
        folder = self._get_versioned_folder()
        return folder.get_version_folder(self.version.get(), in_repo=True)

        
class Hannah(EditAction):

    TRACK_PROCESS = False

    ICON = 'hannah'

    _item = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return r'I:\bin\SMKS_BIN\HannaH\latest\hannah.exe'

    def _get_edited_path(self, button):
        path = self._item.full_path.get()
        return path

    def _get_command_args(self, button):
        filename = self._get_edited_path(button)
        executable = self._get_executable(button)
        return [executable, '-m', filename]


class SpeedGrade(EditAction):

    ICON = 'speedgrade'

    EDITOR_NAME = 'SpeedGrade'

    _item = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return 'I:/bin/SpeedGrade/bin/SpeedGradeDI.exe',

    def _get_edited_path(self, button):
        return self._item.get_first_frame_full_path()


class MrViewer(EditAction):

    ICON = 'mrviewer'
    
    EDITOR_NAME = 'MrViewer'
    
    _item = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return 'I:/bin/mrViewer-v3.7.0-Windows-64/bin/mrViewer.exe'

    def _get_edited_object(self):
        return None
    
    def _get_to_open(self, button):
        return [self._item.get_first_frame_full_path()]

    def _get_command_args(self, button):
        fps = self.get_image_settings().frame_rate.get()
        to_open = self._get_to_open(button)
        executable = self._get_executable(button)
        return [executable, '--fps', str(fps)]+to_open

    def get_image_settings(self):
        parent = self._mng.parent
        while parent is not None:
            try:
                return parent.get_image_settings()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent
        return self.root().project().admin.default_settings.maya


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
        return repo+sub
    
    def get_buttons(self):
        self.message.set('Select what you want to load')
        
        d = self._get_reel_folder()
        reels = [ i.split('.',1)[0] for i in glob.glob1(d, '*.reel') ]
        reels.insert(0, self.PLAY_SEQ)
        # eels.append(self.UPDATED_BABS)
        reels.append(self.VERSIONS_STACK)
        return reels
    
    def _get_to_open(self, button):
        to_open = []
        if button not in self.MODES:
            to_open = [os.path.join(self._get_reel_folder(), button+'.reel')]
        else:
            if button == self.PLAY_SEQ:
                # to_open = [self._item.get_first_frame_full_path()]
                raise ValueError('Unknown button %r' % (button,))
        return to_open
            
class MrViewerBABs(MrViewer):
    
    use_5_shots = flow.Param(False).ui(editor='bool')
    
    def _get_bab_shots(self, center_shot):
        '''
        Returns two lists: prev_shots and next_shots.
        Both have 2 item, either None or a shot.
        '''
        # NB: this will only return shots from one sequence before center_shot and
        # one after... Fuck minus project and those sequence with one shot (the BAB5
        # will not have 5 shot in case of 2 consecutive sequences w/ only one shot...)

        seq = center_shot.sequence

        seqs = seq._mng.parent # to be compatible with organ AND minus :/
        seq_names = sorted(seqs.mapped_names())
        seq_index = seq_names.index(seq.name())

        prev_seq_name = seq_names[max(0, seq_index-1)]
        prev_seq = seqs.get_mapped(prev_seq_name)

        next_seq_name = seq_names[min(len(seq_names)-1, seq_index+1)]
        next_seq = seqs.get_mapped(next_seq_name)

        all_shots = [
            (prev_seq, name) for name in sorted(prev_seq.shots.mapped_names())
        ]
        all_shots.extend(
            (seq, name) for name in sorted(seq.shots.mapped_names())
        )
        all_shots.extend(
            (next_seq, name) for name in sorted(next_seq.shots.mapped_names())
        )

        center = all_shots.index((seq, center_shot.name()))
        nb = len(all_shots)

        prev_shots = []
        if center > 1:
            seq, shot_name = all_shots[center-2]
            prev_shots.append(seq.shots.get_mapped(shot_name))
        else:
            prev_shots.append(None)
        if center > 0:
            seq, shot_name = all_shots[center-1]
            prev_shots.append(seq.shots.get_mapped(shot_name))
        else:
            prev_shots.append(None)

        next_shots = []
        if center < nb-1:
            seq, shot_name = all_shots[center+1]
            next_shots.append(seq.shots.get_mapped(shot_name))
        else:
            prev_shots.append(None)
        if center < nb-2:
            seq, shot_name = all_shots[center+2]
            next_shots.append(seq.shots.get_mapped(shot_name))
        else:
            prev_shots.append(None)

        logging.getLogger('kabaret.smks_studio.file').debug('----- FOUND SHOTS:')
        for seq, sn in all_shots:
            logging.getLogger('kabaret.smks_studio.file').debug(' '.join((seq.name(), sn)))
        logging.getLogger('kabaret.smks_studio.file').debug('\n'.join((
            '------------------',
            'CENTER: ' + str(center),
            'PREV: ' + str([s and s.name() or repr(s) for s in prev_shots]),
            'NEXT: ' + str([s and s.name() or repr(s) for s in next_shots])
        )))

        return prev_shots, next_shots
    
    def _get_bab_center_shot(self):
        raise NotImplementedError()
    
    def OLD_get_bab_shots(self, center_shot):
        # Did not want to debug this so I made another one, see _get_bab_shots(self, center_shot)
        
        seq = center_shot.sequence
        seqs = seq._mng.parent # to be compatible with organ AND minus :/
        shot_names = sorted(seq.shots.mapped_names())
        center = shot_names.index(center_shot.name())
                        
        prev_names = shot_names[max(0,center-2):center]
        prev_shots = [ seq.shots.get_mapped(n) for n in prev_names ] 
        
        if center < 2:
            seq_names = sorted(seqs.mapped_names())
            seq_index = seq_names.index(seq.name())
            prev_seq_name = seq_names[max(0, seq_index-1)]
            prev_seq = seqs.get_mapped(prev_seq_name)
            prev_shot_names = prev_seq.shots.mapped_names()
            prev_shots.insert(0, prev_seq.shots.get_mapped(prev_shot_names[-1]))
            if center == 0 and len(prev_shot_names)<2:
                # get yet another seq :/
                prev_seq_name = seq_names[max(0, seq_index-2)]
                prev_seq = seqs.get_mapped(prev_seq_name)
                prev_shot_names = prev_seq.shots.mapped_names()
                prev_shots.insert(0, prev_seq.shots.get_mapped(prev_shot_names[-1]))
            else:
                prev_shots.insert(0, prev_seq.shots.get_mapped(prev_shot_names[-2]))
                
        next_names = shot_names[center+1: max(0,center+3)]
        next_shots = [ seq.shots.get_mapped(n) for n in next_names ] 

        if center > len(shot_names)-2:
            seq_names = sorted(seqs.mapped_names())
            seq_index = seq_names.index(seq.name())
            next_seq_name = seq_names[max(0, seq_index+1)]
            next_seq = seqs.get_mapped(next_seq_name)
            next_shot_names = next_seq.shots.mapped_names()
            next_shots.append(next_seq.shots.get_mapped(next_shot_names[0]))
            try:
                next_shots.append(next_seq.shots.get_mapped(next_shot_names[1]))
            except:
                pass 

        return prev_shots, next_shots
    
    def _get_shot_valid_blast_path(self, shot):
        raise NotImplementedError()
    
    def _get_shot_sound(self, shot):
        raise NotImplementedError()
    
    def _get_blast_seq_path(self, blast_path):
        raise NotImplementedError()
    
    def _get_to_open(self, button):
        return self._get_updated_bab_reels(button)

    def _get_reel_folder(self, button):
        raise NotImplementedError()
    
    def _get_updated_bab_reels(self, blast_path):
        path = self._get_reel_folder(blast_path)
        
        this_shot = self._get_bab_center_shot()
        prev_shots, next_shots = self._get_bab_shots(this_shot)
        
        def get_shot_reel_content(s):
            if s is None:
                return []
            montage_first = s.montage.first.get()
            montage_last = s.montage.last.get()
            content = [
                '"%s" %i %i %i %i' %
                (self._get_shot_valid_blast_path(s), montage_first, montage_last, montage_first, montage_last)
            ]
            shot_sound = self._get_shot_sound(s)
            if shot_sound:
                content.append(
                    'audio: ' + shot_sound
                )
            return content
        
        bab3_content = [
            '#',
            '# mrViewer BAB Reel',
            '#',
            '# Created by %s' % (self.oid(),),
            '#',
            '',
            'Version 2.0',
        ]
        bab5_content = list(bab3_content)
        
        # PREV SHOTS
        for shot in prev_shots:
            lines = get_shot_reel_content(shot)
            bab5_content.extend(lines)
        
        lines = get_shot_reel_content(prev_shots[-1])
        bab3_content.extend(lines)
        
        # BLAST
        first = this_shot.montage.first.get()
        last = this_shot.montage.last.get()
        if os.path.isdir(path):
            blast_path = self._get_blast_seq_path(blast_path)
        else:
            blast_path = blast_path 
        line = '"%s" %i %i %i %i' % (
                blast_path, 
                first, last, first, last
            )
        sound = self._get_shot_sound(this_shot)
        bab5_content.append(line)
        bab3_content.append(line)
        if sound:
            l = 'audio: '+sound
            bab5_content.append(l)
            bab3_content.append(l)
        
        # NEXT SHOTS
        for shot in next_shots:
            lines = get_shot_reel_content(shot)
            bab5_content.extend(lines)

        lines = get_shot_reel_content(next_shots[0])
        bab3_content.extend(lines)
            

        bab3_content.append('EDL\n')
        bab3 = os.path.join(path, 'BAB3.reel')
        with open(bab3, 'w') as fh:
            fh.write('\n'.join(bab3_content))
            
        bab5_content.append('EDL\n')
        bab5 = os.path.join(path, 'BAB5.reel')
        with open(bab5, 'w') as fh:
            fh.write('\n'.join(bab5_content))
        
        if self.use_5_shots.get():
            return [bab3, bab5]
        return [bab3]


class BrowserItem(flow.Object):

    pd_player = flow.Child(PDPlayer).ui(group='Image Viewers')
    hannah = flow.Child(Hannah).ui(group='Image Viewers')
    speed_grade = flow.Child(SpeedGrade).ui(group='Image Viewers')
    mr_viewer = flow.Child(MrViewer).ui(group='Image Viewers')
    media_player_classic = flow.Child(MediaPlayerClassic).ui(group='Movie Viewers')
    vlc = flow.Child(VLC).ui(group='Movie Viewers')
    quick_time = flow.Child(QuickTime).ui(group='Movie Viewers')
    open = flow.Child(OpenAction).ui(label='Open...', group='Select Action')
    text_edit = flow.Child(TextEditAction).ui(label='Text Edit...', group='Select Action')
    explore = flow.Child(ExploreItem).ui(group='More Actions')
    import_file = flow.Child(ImportFileAction).ui(group='More Actions')
    convert = flow.Child(ConvertVideoAction).ui(label='Convert to Video...', group='More Actions')

    path = flow.Computed()
    full_path = flow.Computed()
    root_path = flow.Computed().ui(hidden=True)
    dirname = flow.Computed().ui(hidden=True)
    basename = flow.Computed().ui(hidden=True)
    padding = flow.Computed().ui(hidden=True)
    extension = flow.Computed().ui(hidden=True)
    display_name = flow.Computed()
    
    def __init__(self, *args, **kwargs):
        super(BrowserItem, self).__init__(*args, **kwargs)
        self._entry = None
    
    def DEBUG(self):
        logging.getLogger('kabaret.smks_studio.file').debug(' '.join((
            str(self._entry.root_path), str(self._entry.dirname), str(self._entry.basename)
        )))
        logging.getLogger('kabaret.smks_studio.file').debug(' '.join((
            str(self._entry.frames) , str(self._entry.first), str(self._entry.last)
        )))
        logging.getLogger('kabaret.smks_studio.file').debug(str(self._entry.is_seq()))
        logging.getLogger('kabaret.smks_studio.file').debug(str(self._entry.is_dir()))
        logging.getLogger('kabaret.smks_studio.file').debug(str(self._entry.has_content()))
        
    def compute_child_value(self, child_value):
        if child_value == self.root_path:
            self.root_path.set(self._entry.root_path)
            return
        
        if child_value == self.dirname:
            self.dirname.set(self._entry.dirname)
            return
        
        if child_value == self.basename:
            self.basename.set(self._entry.basename)
            return
        
        if child_value == self.padding:
            p = 'n/a'
            if self._entry.is_seq():
                p = self._entry.padding_str()
            self.padding.set(p)
            return
        
        if child_value == self.extension:
            self.extension.set(self._entry.extension)
            return
        
        if child_value == self.display_name:
            self.display_name.set(self._entry.display_name())
            return
        
        if child_value == self.full_path:
            self.full_path.set(self._entry.full_path())
            return
        if child_value == self.path:
            self.path.set(self._entry.full_path())
            return
        return super(BrowserItem, self).compute_child_value(child_value)
    
    def set_file_entry(self, entry):
        self._entry = entry

    def is_seq(self):
        return self._entry.is_seq()

    def is_dir(self):
        return self._entry.is_dir()
    
    def get_file_entry(self):
        return self._entry
    
    def get_first_frame_full_path(self):
        return self._entry.get_first_frame().full_path()
    
class ItemBrowser(Browser):
    
    _item = flow.Parent()
    
    def _get_entries(self, progress=None):
        #TODO: USE PROGRESS!!!
        entry = self._item.get_file_entry()

        content = entry.content(show_sequences=self._show_sequences.get())
        attr_names = [ 'C%04i' % (i,) for i, e in enumerate(content) ]
        
        return sorted(zip(attr_names, content))

    def get_root_path(self):
        return self._item.get_file_entry().full_path()

    def get_import_path(self):
        return self._item.get_file_entry().get_folder()


class SeqItemContent(flow.Object):

    ICON = 'sequence'
    
    file_sequence = flow.Parent()
    content = flow.Child(ItemBrowser)

    def get_file_entry(self):
        return self.file_sequence.get_file_entry()


class SeqItem(BrowserItem):
    
    ICON = 'sequence'

    expand = flow.Child(SeqItemContent)


class DirItem(BrowserItem):
    
    ICON = 'folder'

    content = flow.Child(ItemBrowser)


class FileItem(BrowserItem):
    
    ICON = 'file'


class FolderBrowser(Browser, FolderMixin):
    
    def get_root_path(self):
        return FolderMixin.path(self)
