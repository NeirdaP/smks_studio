"""
Render Module, contains rendering folder and Muster submit actions
"""

import os
import logging
import re

import kabaret.flow as flow

from smks_kabaret.flow import SmksAction
from smks_kabaret.utils import find_attr_in_parents

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.reviewable import ReviewableFolder, ExportSequenceAction
from smks_studio.flow.common.action.images import PDPlayer, DJVPlayer, MrViewer, RVPlayer
from smks_studio.flow.common.action.blender import BABBlenderEdit, BABBlenderContext
from smks_studio.flow.common.action.nuke import NukePlayer
from smks_studio.flow.common.file.versioning import ValidateLastVersionAction


class FolderChoice(flow.values.ChoiceValue):
    STRICT_CHOICES = False

    _layer = flow.Parent(2)

    def __init__(self, parent, name):
        super(FolderChoice, self).__init__(parent, name)
        self._folders_cache = dict()
        self._folder_path = None
        self.set(None)
        self.set_default_value(None)

    def choices(self, update=False):
        read_path = self._layer.get_direct_read_path(in_repo=True)
        if not self._folders_cache or read_path != self._folder_path:
            self._folder_path = read_path
            self._folders_cache = self._layer.products(update=update)
            if not self._folders_cache:
                logging.getLogger('kabaret.smks_studio').debug("No available sequence")
                return dict()
            if not self.get():
                self.set_default_value(next(iter(self._folders_cache.keys())))
                for pass_folder in RenderFolder.DEFAULT_PASS:
                    if pass_folder in self._folders_cache:
                        self.set_default_value(pass_folder)
                        break
        return sorted(self._folders_cache.keys())

    def get_folder_path(self):
        if not self._folders_cache:
            raise RuntimeError("Cannot find any folders")
        return self._folders_cache[self.get()][1]


class RenderFolderPlayer(PDPlayer):
    _render_layer = flow.Parent()
    layer = flow.Param('', FolderChoice)

    def action_brief(self):
        return "Open images sequence with PDPlayer"

    def allow_context(self, context):
        return os.path.dirname(self._render_layer.path_dirname())

    def needs_dialog(self):
        return len(self.layer.choices()) > 1

    def get_buttons(self):
        buttons = super(RenderFolderPlayer, self).get_buttons()
        if not len(self.layer.choices(update=True)):
            self.message.set("Cannot find any sequence to open :'(")
            return [self.CANCEL]
        if buttons:
            return buttons
        return [self.CANCEL, self.OK]

    def _get_edited_path(self, button):
        if len(self.layer.choices()) > 1 and self.layer.get():
            path = self.layer.get_folder_path()
            path = path.replace('/', '\\')
            return path
        path = self._render_layer.path()
        if len(os.listdir(path)) > 1:
            return path
        vs_system = self.root().project().versioning_system()
        rev_name = vs_system.get_head_revision(self._render_layer)
        head_path = vs_system.get_revision_path(self._render_layer, rev_name)
        if os.path.isdir(head_path) and len(os.listdir(head_path)) > 1:
            return head_path
        try:
            return os.path.dirname(self._render_layer.default_product()[1])
        except:
            pass
        return self._render_layer.get_direct_read_path()


class BlenderAction(flow.Action):

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ["Cancel", "OK"]

    def run(self, button):
        logger = logging.getLogger('kabaret.smks_studio.blender')
        logger.info("Yolo")


class RenderFolderBlenderContext(BABBlenderContext):
    export = flow.Child(BlenderAction)
    a_param = flow.Param("")


class RenderFolderBlenderEdit(BABBlenderEdit):
    _layer = flow.Parent(2)
    _shot_task = flow.Parent(4)

    _blender_context = flow.Child(RenderFolderBlenderContext)

    def get_settings_dict(self):
        return self._shot_task.get_settings().as_dict()

    def get_images(self, argv):
        products = self._layer.products(update=True)
        if not products:
            return ""
        for product_name in products:
            if ".rgb" in product_name:
                folder = products[product_name][1]
                return folder
        product_names = list(sorted(products.keys()))
        product = products[product_names[0]]
        settings = self.get_settings_dict()
        return [(product[1], product[2], product[3], product[0], 0,
                 {'color_space': settings.get('rendering_color_space')})]

    def _get_edited_object(self):
        return None


class PlayerProgramChoice(flow.values.ChoiceValue):
    BLENDER, DJV, NUKE, MR_VIEWER, RV = 'Blender', "DJV", "Nuke", "MrViewer", "RV"
    CHOICES = [BLENDER, DJV, NUKE, MR_VIEWER, RV]

    @classmethod
    def get_default(cls):
        return cls.CHOICES[0]


class RenderFolderNukePlayer(NukePlayer):
    _open_with = flow.Parent()

    def _get_edited_path(self, button):
        from smks_studio.flow.common.file import get_nuke_sequence_pattern
        return get_nuke_sequence_pattern(list(self._open_with.get_versioned_images())[0])

    def get_frames_range(self):
        images = self._open_with.get_images()
        return images[2], images[3]


class RenderFolderDJVPlayer(DJVPlayer):
    _open_with = flow.Parent()

    def _get_edited_path(self, button):
        return list(self._open_with.get_versioned_images())[0]
    
class RenderFolderRVPlayer(RVPlayer):
    _open_with = flow.Parent()
    
    def _get_command_args(self, button):
        '''
        Override command args to get image sequences in 
        '''
        filenames = [re.sub("\.([0-9]+)\.", ".#.", frame) for frame in self._open_with.get_versioned_images()]
        executable = self._get_executable(button)
        if not executable:
            raise RuntimeError("Cannot find executable for %s" % self.name())        
        if not filenames:
            raise RuntimeError("Could not find any image sequences in the following folder: %r. \
                               Check output products" % filenames)
        res = [executable]
        res.extend(filenames)
        return res

class RenderFolderMRViewer(MrViewer):
    _open_with = flow.Parent()

    def _get_edited_path(self, button):
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern
        return get_ffmpeg_sequence_pattern(list(self._open_with.get_versioned_images())[0])

    def get_environment_dict(self, button, for_rendering=False):
        env_dict = super(RenderFolderMRViewer, self).get_environment_dict(button, for_rendering)

        try:
            image_settings = self._open_with.get_settings().image.as_dict()
        except AttributeError:
            return

        color_config = image_settings.get("ocio_config_file")
        if not color_config or not os.path.exists(color_config):
            return
        env_dict['MRV_OCIO_8bits_ICS'] = 'Utility - sRGB - Texture'
        env_dict['MRV_OCIO_16bits_ICS'] = image_settings.get("rendering_color_space")
        env_dict['MRV_OCIO_32bits_ICS'] = image_settings.get("rendering_color_space")
        env_dict['MRV_OCIO_float_ICS'] = image_settings.get("rendering_color_space")
        env_dict['MRV_ODT_CTL_DISPLAY_TRANSFORM'] = image_settings.get("monitor_color_space")

        return env_dict

    def get_frames_range(self):
        images = self._open_with.get_images()
        return images[2], images[3]


class OpenRenderWith(SmksAction):
    ICON = 'eye'

    _layer = flow.Parent()
    _shot_task = flow.Parent(3)

    _nuke_player = flow.Child(RenderFolderNukePlayer)
    _mr_viewer = flow.Child(RenderFolderMRViewer)
    _djview = flow.Child(RenderFolderDJVPlayer)
    _blender = flow.Child(RenderFolderBlenderEdit)
    _rv = flow.Child(RenderFolderRVPlayer)

    player = flow.Param(PlayerProgramChoice.get_default(), PlayerProgramChoice)

    OK = 'Open'

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.version = None
    
    def set_version(self, version):
        self.version = version

    def needs_dialog(self):
        return True

    def action_brief(self):
        return "Open images sequence chosen player"

    def get_settings_dict(self):
        return self.get_settings().as_dict()

    def get_settings(self):
        try:
            return self._shot_task.get_settings()
        except AttributeError:
            return find_attr_in_parents(self._shot_task, "get_settings")()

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
                frame_ranges[basename] = os.path.join(path, frame)
        return frame_ranges.values()

    def get_versioned_images(self):
        return self.get_img_seqs_from_dir(self.version)

    def get_images(self):
        products = self._layer.products(direct_path=True, update=True, ensure_version=False)
        if not products:
            return ""
        for product_name in products:
            if ".rgb" in product_name.lower():
                folder = products[product_name][1]
                return folder
        product_names = list(sorted(products.keys()))
        product = products[product_names[0]]
        settings = self.get_settings_dict()
        return (product[0], product[1], product[2], product[3], 0,
                {'color_space': settings.get('rendering_color_space')})

    def get_buttons(self):
        images = self.get_images()
        self.message.set("Open %s - %s with:" % (images[0], images[1]))
        return super(OpenRenderWith, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        if self.player.get() == PlayerProgramChoice.NUKE:
            return self._nuke_player.run('')
        if self.player.get() == PlayerProgramChoice.DJV:
            return self._djview.run('')
        if self.player.get() == PlayerProgramChoice.BLENDER:
            return self._blender.run('')
        if self.player.get() == PlayerProgramChoice.MR_VIEWER:
            return self._mr_viewer.run('')
        if self.player.get() == PlayerProgramChoice.RV:
            return self._rv.run('')

class ValidateLastVersionNoDialogAction(ValidateLastVersionAction):
    """
    Override of the ValidateLastVersionAction to permit to select multiple layers and validate them in one action
    """

    _folder = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        if self._folder.can_publish()[0]:
            self._folder.do_publish("Publish from Validate", True)
        else:
            self._folder.do_validate_last_version()
        self._folder.touch()


class CreateNewRenderVersionAction(SmksAction):
    """
    Ask to the versioning to create a new named version and copy the path
    of the new directory to the clipboard
    """

    _task = flow.Parent(2)
    _folder = flow.Parent()  # type: RenderFolder

    OK = 'Create'
    DEFAULT_MESSAGE = "Create a new version"

    def get_buttons(self):
        buttons = super(CreateNewRenderVersionAction, self).get_buttons()
        version = self._folder.compute_new_version()
        try:
            render_source = self._folder.get_render_source()
        except NotImplementedError:
            logging.getLogger("kabaret.smks_studio.render").debug(
                "self._folder.get_render_source not implemented !"
            )
            self.message.set("Create version <b>{}</b>".format(
                version
            ))
        else:
            self.message.set("Create version <b>{}</b> and add this version flag to {}".format(
                version, os.path.basename(render_source.path())
            ))
        return buttons

    def run(self, button):
        from smks_studio.utils import clipboard
        vs_system = self.root().project().versioning_system()

        self._folder.add_to_versioning()
        version = self._folder.compute_new_version()
        path = self._folder.create_new_version(version, False)
        clipboard.copy(path)
        try:
            render_source = self._folder.get_render_source()
        except NotImplementedError:
            logging.getLogger("kabaret.smks_studio.render").debug(
                "DEV: please punish a dev for not having implemented "
                "self._folder.get_render_source()"
            )
        else:
            vs_system.add_version_to_version(
                render_source, version, vs_system.get_valid_version()
            )

        logging.getLogger("kabaret.smks_studio.file").info(
            "New folder {} has been created\nIt has been copied to the clipboard".format(
                os.path.basename(path)
            )
        )
        self._task.touch()



class ExportFolderAction(ExportSequenceAction):
    """
    Export a layer into a video
    """
    layer = flow.Param("", FolderChoice)

    def get_images_product(self):
        layer = self.layer.get()
        if len(self.layer.choices()) > 1 and layer:
            return self._folder.products(direct_path=True)[layer]
        return super(ExportFolderAction, self).get_images_product()


class RenderFolder(ReviewableFolder):
    """
    Reviewable Folder planned for rendering, it provides for instance
    some actions to read the images sequence. It also handles layer folders
    """

    render = flow.Parent(2)

    create_new_version_action = flow.Child(CreateNewRenderVersionAction)
    open_with = flow.Child(OpenRenderWith).ui(label="Open With...")
    open = flow.Child(RenderFolderPlayer)
    export = flow.Child(ExportFolderAction)
    basename = flow.Param('').ui(editable=False)

    with flow.group('versioning'):
        # Override of the validate_last_version action of Versionable class
        validate_last_version = flow.Child(ValidateLastVersionNoDialogAction)

    DEFAULT_PASS = ('rgb', 'rgba')

    @classmethod
    def get_layer_folder_prefix_for_layers(cls, layers):
        shot = layers.render.shot
        return cls.get_layer_folder_prefix_for_shot(shot)

    @classmethod
    def get_layer_folder_prefix_for_shot(cls, shot):
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name + '_' + seq_name + '_' + shot_name + '-render-'

    @classmethod
    def find_sequence_folders(cls, path, extension):
        import os
        import fnmatch

        result = set()
        if not os.path.isdir(path):
            return []
        for file in os.listdir(path):
            if fnmatch.fnmatch(file, '*.%s' % extension):
                result.add('.')
            else:
                subfolder = os.path.join(path, file)
                if os.path.isdir(subfolder):
                    for subfile in os.listdir(os.path.join(path, file)):
                        if fnmatch.fnmatch(subfile, '*.%s' % extension):
                            result.add(file)
                            break
        return list(result)

    def get_render_source(self):
        """
        :return: the file from which we do the render
        :rtype: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def path_basename(self):
        basename = self.basename.get()
        if not basename:
            shot = self.render.shot
            return self.get_layer_folder_prefix_for_shot(shot) + self.name()
        return basename

    def get_first_frame_full_path(self):
        folders = self.find_sequence_folders(self.path(), self.get_extension())
        if folders:
            for pass_folder in self.DEFAULT_PASS:
                if pass_folder in folders:
                    return os.path.join(self.path(), pass_folder)
            return os.path.join(self.path(), folders[0])
        return self.path()

    def get_extension(self):
        return self.render.render.settings.sequence_settings.extension.resolved()
