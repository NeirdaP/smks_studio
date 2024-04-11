# lib imports

import glob
import os
import shutil
import logging

import kabaret.flow as flow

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
        logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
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


class BABPDPlayer(PDPlayer):

    def _get_edited_paths(self, button):
        return [self._get_edited_path(button)]

    def _get_source_info(self, button):
        from collections import OrderedDict

        info = dict()
        shot = self._get_shot()
        if shot:
            info["frame_start"] = 0
            info["frame_rate"] = shot.get_settings().image.frame_rate.get()
        return OrderedDict((
            (path, info) for path in self._get_edited_paths(button)
        ))

    def _get_command_args(self, button):
        import json
        import logging

        logger = logging.getLogger("kabaret.smks_studio.bab")
        executable = self._get_executable(button)
        command = [executable]

        sounds = set()
        begin = 0
        fps = self._get_fps()
        wa_end = 0

        info = self._get_source_info(button)

        for filename in info.keys():
            if not os.path.exists(filename):
                continue
            if os.path.isdir(filename):
                directory = filename
                meta_files = glob.glob1(directory, "*.meta")
                meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''
            else:
                directory, basename = os.path.split(filename)
                meta_file = os.path.join(directory, str(basename.split('.', 1)[0]) + '.meta')
            file_info = info[filename]
            if os.path.exists(meta_file):
                with open(meta_file) as fp:
                    data = json.load(fp)
            else:
                if not file_info:
                    logger.warning("Cannot find sequence info")
                data = {}
            data.update(file_info)
            sound = data.get("sound")

            if sound and sound["filename"] not in sounds:
                sound_path = os.path.join(directory, sound["filename"])
                command += [sound_path, "--begin=%s" % (int(sound["offset"]) + 3),
                            "--in_point=%s" % sound["source_start"], "--out_point=%s" % sound["source_end"]]
                sounds.add(sound["filename"])

            command.append(filename)

            fps = data.get('frame_rate', fps)

            begin = data.get('frame_start', begin)
            command += ["--begin=%d" % begin]
            if self.occ_multiply.get():
                command.append('--blend=multiply')
            wa_end = begin + int(data.get('frame_count', 0))
            begin = wa_end
        command += ["--timeline=%d" % wa_end, "--fps=%s" % fps, "--wa_begin=0", "--wa_end=%d" % wa_end]
        return command


class BABImageType(flow.values.ChoiceValue):

    BLAST, LIGHTING, COMPO, POLISH, ALL = "Blast", "Lighting", "Compo", "Polish", "Maxi Best-Of"
    CHOICES = [BLAST, LIGHTING, COMPO, POLISH, ALL]

    def __init__(self, parent, name):
        super(BABImageType, self).__init__(parent, name)
        self.enable_all = True

    @classmethod
    def default(cls):
        return cls.BLAST

    @staticmethod
    def _is_image(filename):
        return any((filename.endswith(extension) for extension in IMG_EXTS))

    @staticmethod
    def _blast_folder(shot):
        return shot.anim.blast.folder.get_valid_dirname(), dict()

    @staticmethod
    def _lighting_folder(shot):
        layers = shot.lighting.layers
        if not layers.mapped_names():
            return "", dict()
        product = layers.default_product()
        if not product:
            return "", dict()
        settings = shot.get_settings().as_dict()
        return os.path.dirname(product[1]),\
               {'colorspace': settings.get('rendering_color_space')}

    @staticmethod
    def _compo_folder(shot):
        layers = shot.lighting.layers
        if not layers.mapped_names():
            return "", dict()
        product = layers.default_product()
        if not product:
            return "", dict()
        settings = shot.get_settings().as_dict()
        return os.path.dirname(product[1]),\
               {'colorspace': settings.get('rendering_color_space')}

    @staticmethod
    def _polish_folder(shot):
        settings = shot.get_settings().as_dict()
        return shot.polish.render.get_valid_dirname(), {'colorspace': settings.get('delivery_color_space')}

    def folder_getter(self, type=None):
        if type is None or type not in self.CHOICES:
            type = self.get()
        if type == BABImageType.LIGHTING:
            return self._lighting_folder
        if type == BABImageType.COMPO:
            return self._compo_folder
        if type == BABImageType.POLISH:
            return self._polish_folder
        return self._blast_folder

    def all_folder_getters(self):
        return [(type, self.folder_getter(type)) for type in self.CHOICES[:-1]]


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
    
    def get_img_seqs_from_dir(self, path):
        # Given a directory of images, parse out the image sequences and return as list
        import re
        if not os.path.isdir(path):
            return
        frame_ranges = {}
        extensions = ["exr", "png", "jpg", "jpeg", "tiff", "tga", "hdr", "sgi", "dpx"]
        
        # Get all the files matching name.frame.ext
        pattern = ".*\.([0-9]+)\.({0})$".format("|".join(extensions))    
        frames = [f for f in os.listdir(path) if re.search(pattern, f)]
        for frame in frames:
            basename = ".".join(frame.split(".")[:-2])
            # Add unique img sequences to dict
            if basename not in frame_ranges:
                frame_ranges[basename] = os.path.join(path, re.sub("\.([0-9]+)\.", ".#.", frame))
        return frame_ranges.values()
    
    def _get_command_args(self, button):
        '''
        Override command args to get image sequences in 
        '''
        filename = os.path.normpath(self._get_edited_path(button))
        if os.path.isdir(filename):
            filenames = self.get_img_seqs_from_dir(filename)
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
        res = [executable]
        res.extend(filenames)
        return res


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
        # eels.append(self.UPDATED_BABS)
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

        seqs = seq._mng.parent  # to be compatible with organ AND minus :/
        seq_names = sorted(seqs.mapped_names())
        seq_index = seq_names.index(seq.name())

        prev_seq_name = seq_names[max(0, seq_index - 1)]
        prev_seq = seqs.get_mapped(prev_seq_name)

        next_seq_name = seq_names[min(len(seq_names) - 1, seq_index + 1)]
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
            seq, shot_name = all_shots[center - 2]
            prev_shots.append(seq.shots.get_mapped(shot_name))
        else:
            prev_shots.append(None)
        if center > 0:
            seq, shot_name = all_shots[center - 1]
            prev_shots.append(seq.shots.get_mapped(shot_name))
        else:
            prev_shots.append(None)

        next_shots = []
        if center < nb - 1:
            seq, shot_name = all_shots[center + 1]
            next_shots.append(seq.shots.get_mapped(shot_name))
        else:
            prev_shots.append(None)
        if center < nb - 2:
            seq, shot_name = all_shots[center + 2]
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
            l = 'audio: ' + sound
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

