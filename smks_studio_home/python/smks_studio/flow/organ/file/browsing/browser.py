# lib imports

import glob
import os
import shutil
import logging

import kabaret.flow as flow

import smks_kabaret.flow as smks_flow

from .entry import Entry
from ..path import FolderMixin
from .. import url_to_path

# smks_studio.flow.neopipe imports
from ...action.edit_action import EditAction, ExploreEditAction, ExtensionBasedEditAction, TextEditorsAction
from ...action.blender import BlenderEdit

from ..video import VLC, QuickTime, MediaPlayerClassic, ConvertVideoAction


IMG_EXTS = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png']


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
            self.message.set('The path %s already exists!' % (path,))
            return self.get_result(close=False)
        os.makedirs(path) 
        self._browser.touch()


class InitializeFolderAction(flow.Action):
    _browser = flow.Parent()

    def allow_context(self, context):
        destination_folder = self._browser.path.get()
        return not os.path.isdir(destination_folder)

    def needs_dialog(self):
        return False

    def run(self, button):
        path = self._browser.get_import_path()
        if os.path.exists(path):
            pass
        os.makedirs(path)
        self._browser.touch()


class ImportFileAction(flow.Action):

    ICON = 'pull'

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


class Browser(smks_flow.SmksDynamicMap):

    ICON = 'folder'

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


class ExportToVideoAction(ConvertVideoAction):

    _item = flow.Parent()

    def source_path(self):
        return self._item.full_path.get()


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
            meta_file = os.path.join(directory, str(basename.split('.', 1)[0]) + '.meta')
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
                try:
                    wa_end = shot.montage.nb_frames.get()
                except AttributeError:
                    pass
                else:
                    command += ["--timeline=%s" % wa_end, "--wa_begin=0", "--wa_end=%s" % wa_end]
        if self.occ_multiply.get():
            command.append('--blend=multiply')
        return command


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
    def get_images_folder(folder):
        files = os.listdir(folder)
        if not any((BABImageType._is_image(filename) for filename in files)) and "rgba" in files:
            return os.path.join(folder, "rgba")
        return folder

    @staticmethod
    def _blast_folder(shot):
        return shot.anim.blast.folder.get_valid_dirname()

    @staticmethod
    def _lighting_folder(shot):
        layers = sorted(shot.lighting.layers.mapped_names())
        if not layers:
            return ""
        if "Render_RGB" in layers:
            products = shot.lighting.layers.get_mapped("Render_RGB").products()
        else:
            products = shot.lighting.layers.get_mapped(layers[0]).products()
        if not products:
            return ""
        for product_name in products:
            if ".rgb" in product_name:
                folder = products[product_name][1]
                return folder
        product_names = list(sorted(products.keys()))
        return products[product_names[0]][1]

    @staticmethod
    def _compo_folder(shot):
        if "Out" in shot.comp.layers.mapped_names():
            folder = shot.comp.layers.get_mapped("Out").get_valid_dirname()
        else:
            folder = shot.comp.layers.mapped_items()[0].get_valid_dirname()
        return BABImageType.get_images_folder(folder)

    @staticmethod
    def _polish_folder(shot):
        return shot.polish.render.get_valid_dirname()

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


class ExportBABAction(flow.Action):

    preset = flow.Param("Default")
    output_path = flow.Param("")

    CANCEL, OK = "Cancel", "Export !"

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return []

    def run(self, button):
        if button == self.CANCEL:
            return
        print("You click on me ! Awesome ! %s" % self.output_path.get())


class BABBlenderContext(flow.Object):

    _bab_action = flow.Parent()

    export = flow.Child(ExportBABAction)

    @classmethod
    def get_pattern_from_sequence_directory(cls, source_path):
        pattern = ''
        start_number, end_number = -1, -1
        if os.path.isdir(source_path):
            files = os.listdir(source_path)
        elif os.path.isfile(source_path):
            files = [os.path.basename(source_path)]
        else:
            return ""
        for file in files:
            if any((file.endswith(ext) for ext in IMG_EXTS)):
                for i in range(len(file)-1, 0, -1):
                    if file[i].isdigit():
                        end_number = start_number = i
                        while file[start_number].isdigit():
                            start_number = start_number - 1
                        break
                if start_number > 0:
                    pattern = file[:start_number+1] + '%' + '0%dd' % (end_number-start_number) + file[end_number+1:]
                break
        logging.getLogger("kabaret.blender").info("Find pattern for %r:%r" % (source_path, pattern))
        return pattern

    def load_images_clip(self, seqs, source_path, start, end, name="Seq", position=0):
        if os.path.isfile(source_path):
            directory = os.path.dirname(source_path)
        else:
            directory = source_path
        pattern = self.get_pattern_from_sequence_directory(source_path)
        if not pattern:
            return None
        logging.getLogger("kabaret.blender").info("Import %r:%r" % (name, os.path.abspath(os.path.join(directory, pattern % start))))
        image_seq = seqs.new_image(name=name,
                                   filepath=os.path.abspath(os.path.join(directory, pattern % start)), channel=2,
                                   frame_start=position)
        image_seq.frame_final_duration = 1
        for i in range(int(start) + 1, int(end) + 1):
            image_seq.elements.append(pattern % i)
        image_seq.blend_type = 'ALPHA_OVER'

        return image_seq

    def apply_settings(self, settings):
        import bpy

        bpy.context.scene.render.fps = settings.get('frame_rate', 25)
        bpy.context.scene.render.resolution_x = settings.get('width', 960)
        bpy.context.scene.render.resolution_y = settings.get('height', 540)
        bpy.context.scene.render.image_settings.file_format = 'FFMPEG'
        bpy.context.scene.render.image_settings.color_mode = 'RGB'
        bpy.context.scene.render.use_placeholder = True
        bpy.context.scene.render.ffmpeg.format = 'QUICKTIME'
        bpy.context.scene.render.ffmpeg.codec = 'H264'
        bpy.context.scene.render.ffmpeg.audio_codec = 'MP3'

    def import_media(self, argv):
        import bpy
        import time
        frame_end = 0
        seqs = bpy.context.scene.sequence_editor.sequences

        for path, start, end, name, position in self._bab_action.get_images(argv):
            logging.getLogger('kabaret.blender').info("Load images %r %r %r %r %r" % (path, start, end, name, position))

            clip = self.load_images_clip(seqs, path, start, end, name, start)
            if clip:
                clip.use_proxy = True
                clip.proxy.build_25 = False
                clip.proxy.build_50 = True
                clip.proxy.build_75 = False
                clip.proxy.build_100 = True
                frame_end = max(frame_end, end)
                time.sleep(0.05)

        bpy.context.scene.frame_end = frame_end
        logging.getLogger('kabaret.blender').info("Images imported !")

    def load(self):
        import sys
        import os
        import bpy
        import time

        argv = sys.argv
        argv = argv[argv.index("--") + 1:]

        session = self.root().session()
        session.create_view(bl_space_type="SEQUENCE_EDITOR")

        settings = self._bab_action.get_settings()
        self.apply_settings(settings)

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True

        bpy.context.preferences.system.memory_cache_limit = 12288
        proxy_dir = os.path.expanduser("~/Documents/blender/cache/%s" % self.root().project().name())
        try:
            os.makedirs(proxy_dir)
        except OSError:
            pass
        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'
        bpy.context.scene.sequence_editor.proxy_dir = proxy_dir

        self.import_media(argv)
        time.sleep(1)


class BABBlenderEdit(BlenderEdit):

    _blender_context = flow.Child(BABBlenderContext)

    OK = 'Open BAB'

    def allow_context(self, context):
        try:
            next(iter(self.get_images([])))
            return True
        except StopIteration:
            return False

    def get_images(self, argv):
        """
        :param argv: arguments passed to Blender
        :return: list of tuples describing images sequences to load ( path, start, end, name, position )
        """
        raise NotImplementedError()

    def get_settings(self):
        """
        :return: bab settings dict
        """
        return NotImplementedError()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.OK]

    def _get_context_node(self, button):
        return self._blender_context

    def get_environment_dict(self, button, for_rendering=False):
        import smks_studio
        env = super(BABBlenderEdit, self).get_environment_dict(button, for_rendering)
        env["KABARET_CONTEXT_OID"] = str(self._blender_context.oid())
        env["PYTHONPATH"] = os.path.dirname(os.path.dirname(smks_studio.__file__))
        return env

    def _get_blender_arguments(self, button):
        return []

    def get_blender(self, button):
        executable = self._get_executable(button)

        blender_dir = os.path.join(os.path.dirname(executable))
        for element in os.listdir(blender_dir):
            if element.startswith("2."):
                blender_dir = os.path.join(blender_dir, element)
                break
        return executable, blender_dir

    def _get_command_args(self, button):
        from smks_studio.flow.organ.organ_procs.blender import run_startup
        import smks_studio.flow.organ.organ_procs.blender.bab as bab_template
        import shutil

        executable, blender_dir = self.get_blender(button)

        template_directory = os.path.join(blender_dir, "scripts", "startup", "bl_app_templates_system", "SMKS_BAB")
        if os.path.isdir(template_directory):
            shutil.rmtree(template_directory)
        try:
            os.makedirs(os.path.dirname(template_directory))
        except OSError:
            pass

        shutil.copytree(os.path.dirname(bab_template.__file__), template_directory)

        return [executable, "--app-template", "SMKS_BAB", "--python",
                run_startup.__file__.replace(".pyc", ".py"), "--"] + self._get_blender_arguments(button)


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
        if choices and v not in choices:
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

    def _get_edited_path(self, button):
        return ''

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
    convert = flow.Child(ExportToVideoAction).ui(label='Convert to Video...', group='More Actions')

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
        if not self._entry:
            return ''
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
