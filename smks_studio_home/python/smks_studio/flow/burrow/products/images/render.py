# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction, SmksRelative

from smks_studio.flow.common.file.blast import BlastPlayAction
from smks_studio.flow.common.file.file import Versionable, File, Folder
from smks_studio.flow.common.file.render_folder import RenderFolder as _RenderFolder, \
    PlayerProgramChoice
from smks_studio.flow.common.file.video import Video
from smks_studio.flow.common.action.video import VideoPlayerChoice
from smks_studio.flow.common.action.images import VersionChoice
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.browsing.browser import PDPlayer

from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct
from smks_studio.flow.burrow.products.images import SendShotToProdTracker, SendAssetToProdTracker
from smks_studio.flow.common.action.video import ConvertVideo

from . import SendToProdTracker


class ExploreRenderLayersAction(ExploreEditAction):

    def _get_edited_path(self, button):
        render_layers = self._file
        path = self._get_longest_existing_dir_path(
            render_layers.path().replace('//', '/')
        )
        return path


class LayerChoice(flow.values.ChoiceValue):
    STRICT_CHOICES = False

    _open_render = flow.Parent()

    def __init__(self, parent, name):
        super(LayerChoice, self).__init__(parent, name)
        self._folders_cache = dict()
        self.set(None)
        self.set_default_value(None)

    def refresh(self):
        self._folders_cache = dict()
        self.set(None)
        self.choices(update=True)

    def choices(self, update=False):
        if not self._folders_cache or update:
            self._folders_cache = dict()
            layer_name = self._open_render.folder.get()

            if not self._open_render.get_layers().has_mapped_name(layer_name):
                return dict()
            layer = self._open_render.get_layers().get_mapped(layer_name)
            self._folders_cache = layer.products(update=update)
            if not self._folders_cache:
                logging.getLogger('kabaret.smks_studio').debug("No available sequence")
                return dict()
            if not self.get():
                self.set_default_value(next(iter(self._folders_cache.keys())))
                for pass_folder in RenderFolder.DEFAULT_PASS:
                    if pass_folder in self._folders_cache:
                        self.set_default_value(pass_folder)
                        break
                self.set(self._default_value)
        return sorted(self._folders_cache.keys())

    def get_folder(self):
        if not self._folders_cache:
            if not self.choices(True):
                raise RuntimeError("Cannot find any folders")
        folder = self._folders_cache[self.get()][1]
        if os.path.isfile(folder):
            folder = os.path.dirname(folder)
        return folder.replace('\\', '/')


class RenderChoice(flow.values.ChoiceValue):
    STRICT_CHOICES = False
    _open_render = flow.Parent()

    def __init__(self, name, parent):
        super(RenderChoice, self).__init__(name, parent)
        self.layers = []
        self.set(None)
        self.set_default_value(None)

    def choices(self, update=False):
        if not self.layers or update:
            self.layers = []
            layers = self._open_render.get_layers()
            renders = layers.mapped_names()
            if renders:
                for render_name in renders:
                    try:
                        layer = layers.get_mapped(render_name)
                    except flow.MappedNameError:
                        layers.update_items()
                    else:
                        products = layer.products(update=update)
                        if products:
                            self.layers.append(layer.name())
        return self.layers


class OpenRenderLayer(PDPlayer):
    _layers = flow.Parent()

    folder = flow.Param("", RenderChoice).watched(True)
    layer = flow.Param("", LayerChoice)

    CANCEL_BTN = 'Cancel'

    def action_brief(self):
        return "Open images sequence with PDPlayer"

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        content = self.folder.choices(update=True)
        if content:
            self.layer.refresh()
            self.layer.touch()
            self.message.set("Choose a folder:")
            return [self.CANCEL_BTN, 'PDPlayer']
        self.message.set("No folder to open :(...")
        return [self.CANCEL_BTN]

    def _get_edited_path(self, button):
        return self.layer.get_folder()

    def get_layers(self):
        return self._layers

    def child_value_changed(self, child_value):
        if child_value is self.folder:
            self.layer.refresh()
            self.layer.touch()
        else:
            super(OpenRenderLayer, self).child_value_changed(child_value)


class RenderFolder(_RenderFolder):
    product = flow.Parent()

    def path_basename(self):
        _basename = self._basename.get()
        
        name = self.product.name()
        if _basename:
            name = _basename

        name_first_part = "_".join(name.split("_")[:2])
        name_second_part = "_".join(name.split("_")[3:])
        shorter_name = "_".join([name_first_part, name_second_part])

        return shorter_name

    def get_extension(self):
        settings = self.root().project().get_settings()
        return settings.rendering.extension.get()


class RenderVideo(Video):
    _product = flow.Parent()

    def path_basename(self):
        basename = self._parent.name()
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''
        return basename + ext


class OpenWithAction(ActionMirror):
    _product = flow.Parent()

    player = flow.Param(PlayerProgramChoice.get_default(), PlayerProgramChoice)

    def __init__(self, parent, name):
        super(OpenWithAction, self).__init__(parent, name)
        self.set_mirrored_action(self._product.file.open_with)


class VersionedOpenWithAction(OpenWithAction):
    version = flow.Param('', VersionChoice)

    def _get_versioned_folder(self):
        return self._product.folder
    
    def run(self, button):
        folder = self._get_versioned_folder()
        
        if self.version.get_default_value() and self.version.get():
            version_path = folder.get_version_path(version=self.version.get(), in_repo=True)
        self._mirrored.set_version(version_path)
        
        if button is self.CANCEL:
            return
        if self.player.get() == PlayerProgramChoice.NUKE:
            return self._mirrored._nuke_player.run('')
        if self.player.get() == PlayerProgramChoice.DJV:
            return self._mirrored._djview.run('')
        if self.player.get() == PlayerProgramChoice.BLENDER:
            return self._mirrored._blender.run('')
        if self.player.get() == PlayerProgramChoice.MR_VIEWER:
            return self._mirrored._mr_viewer.run('')
        if self.player.get() == PlayerProgramChoice.RV:
            return self._mirrored._rv.run('')
        

class OpenVideoWithAction(ActionMirror):
    _product = flow.Parent()

    player = flow.Param(VideoPlayerChoice.get_default(), VideoPlayerChoice)

    def __init__(self, parent, name):
        super(OpenVideoWithAction, self).__init__(parent, name)
        self.set_mirrored_action(self._product.movie.play)

    def allow_context(self, context):
        return os.path.exists(self._product.movie.path())


class InitializeRenderProductFolderAction(SmksAction):
    """
    Creates the folder product and add it to the versioning
    """

    _product = flow.Parent()

    def run(self, button):
        self._product.file.add_to_versioning()
        self._product.touch()
        logging.getLogger("kabaret.smks_studio.burrow").info("{} created !".format(
            self._product.file_path()
        ))


class RenderProduct(FolderProduct):
    TYPENAME = 'Rendered'

    publish = SmksRelative(default_type=flow.Action)
    open_with = flow.Child(VersionedOpenWithAction)
    play = flow.Child(BlastPlayAction)    
    play_video = flow.Child(OpenVideoWithAction)
    initialize_folder = flow.Child(InitializeRenderProductFolderAction)
    generate_action = flow.Child(flow.Object).ui(hidden=True)
    files_list = flow.HashParam().ui(hidden=True)
    send_to_prod_tracker = flow.Child(SendToProdTracker)
    movie = flow.Child(RenderVideo)  # type: RenderVideo

    def _injection_provider(self, slot_name, default_type):
        if default_type is Versionable:
            return RenderFolder
        return super(RenderProduct, self)._injection_provider(slot_name, default_type)

    def get_child_relative_oid(self, relation):
        if relation is RenderProduct.publish:
            return self.file.publish.oid()
        else:
            return super(RenderProduct, self).get_child_relative_oid(relation)

    def get_color_space(self):
        """
        :return: the colorspace of the images if known, return empty string by default
        to let determine it in other ways
        (see smks_studio.flow.common.file.image.ImageConverter.get_color_space)
        """
        self.logger.debug("Not Implemented Warning: {}.get_colorspace".format(self))
        return ""

    def on_validate(self, file):
        import threading
        import time

        if file is self.folder:
            super(RenderProduct, self).on_validate(file)
            threading.Thread(target=self.folder.update_products_list).start()
            time.sleep(2)

    def update_from_source(self, source, wait_timeout=0):
        return

    def get_main_exr_layer(self):
        return ""

    def get_direct_read_path(self, revision_path=False, in_repo=False, ensure_version=True, version=""):
        if not os.path.isdir(self.folder.path()) and os.path.isfile(self.movie.path()):
            return self.movie.get_direct_read_path(revision_path, in_repo, ensure_version, version=version)
        return super(RenderProduct, self).get_direct_read_path(revision_path, in_repo, ensure_version, version=version)

    def create_new_render_folder(self, also_validate=False):
        vs_system = self.root().project().versioning_system()
        new_version = self.folder.compute_new_version()

        self.folder.create_new_version(new_version, also_validate=also_validate)
        path = vs_system.get_path(self.folder, version=new_version, in_repo=False)

        return new_version, path

    def summary(self):
        if not os.path.isdir(self.folder.path()):
            return self.movie.summary()
        return super(RenderProduct, self).summary()


class SendLightingToProdTracker(SendShotToProdTracker):
    """
    Override of SendShotToProdTracker to get the sounds from the shot, and disable burn in
    as it is not supported on EXRs
    """
    _shot = flow.Parent(5)

    def get_sounds(self, source_path="", start=1, duration=100):
        return [dict(path=sound) for sound in self._shot.get_sounds()]


class SetLightingToProdTracker(SendToProdTracker):
    """
    Override of SendShotToProdTracker to get the sounds from the shot, and disable burn in
    as it is not supported on EXRs
    """
    _film = flow.Parent(5)

    # def get_sounds(self, source_path="", start=1, duration=100):
    #     return [dict(path=sound) for sound in self._shot.get_sounds()]

    def generate_supa_burnin_command(
        self, date, version, user, fps,
        start_frame, end_frame, camera_name=None,
        camera_lens=None, timecode=False, input_color="", output_color=""
    ):
        """
        WARNING: you need to define the output manually at the end of the command
        :param timecode:
        :param camera_lens:
        :param date:
        :param version:
        :param user:
        :param camera_name:
        :param fps:
        :param start_frame:
        :param end_frame:
        :param str input_color:
        :param str output_color:
        :return: burnin options, extra width, extra height
        """
        from kabaret.app import resources
        #sequence_name = self._sequence.name()
        #shot_name = self._shot.name()
        project_name = self._film.name()
        task_name = self._task.name()

        # Replace "\\" by "/" and ":" by "\:" for FFMPEG syntax
        font_bold = resources.get("font", "Montserrat-Bold.ttf").replace("\\", "/")
        font_extrabold = resources.get("font", "Montserrat-ExtraBold.ttf").replace("\\", "/")

        burnin_height = 140
        half_burnin_height = burnin_height/2

        # Padding
        # So there are y padding at the top and h-ih-y a the bottom
        filter = "[0:v]pad=w={H}*iw/ih+iw:h={H}+ih:x={halfH}*iw/ih:y={halfH}:color=black[vid]".format(
            H=burnin_height, halfH=half_burnin_height
        )
        # Date
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=date,
            font=font_bold,
            font_size=15,
            x="40+{}*w/h".format(half_burnin_height),
            y=11
        )
        # Version
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="Version\\: {}".format(version),
            font=font_bold,
            x="40+{}*w/h".format(half_burnin_height),
            y=28,
            font_size=15,
            font_color="white"
        )
        # Username
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="User\\: {}".format(user),
            font=font_bold,
            x="40+{}*w/h".format(half_burnin_height),
            y=47,
            font_size=15,
            font_color="white"
        )
        # Project name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=project_name,
            font=font_extrabold,
            x="(w/2)-(tw/2)",
            y=13,
            font_size=21,
            font_color="white"
        )
        # Task name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=task_name,
            font=font_bold,
            x="(w/2)-(tw/2)",
            y=39,
            font_size=18,
            font_color="white"
        )
        # Frame rate
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="FPS\\: {}".format(fps),
            font=font_bold,
            x="w-w/4",
            y="h-40",
            font_size=18,
            font_color="white"
        )
        if timecode:
            # Timecode
            filter += "," + ConvertVideo.generate_timecode_drawtext_filter(
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="h-35",
                font_size=18,
                font_color="white",
            )
        # Current frame number
        filter += "," + ConvertVideo.generate_frame_drawtext_filter(
            font=font_bold,
            x="w-tw-40-{}*w/h".format(half_burnin_height),
            y="h-56",
            font_size=24,
            font_color="white",
            start_number=start_frame
        )
        # Start-End frame
        filter += "," + ConvertVideo.generate_drawtext_filter(
            font=font_bold,
            x="w-tw-40-{}*w/h".format(half_burnin_height),
            y="h-35",
            font_size=18,
            font_color="white",
            text="{start_frame}-{end_frame}".format(start_frame=start_frame, end_frame=end_frame)
        )

        if camera_lens:
            # Camera lens
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="40",
                font_size=18,
                font_color="white",
                text="Lens\\: {}".format(camera_lens)
            )
        # Camera name
        if camera_name:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                text="Camera\\: {}".format(camera_name),
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="15",
                font_size=18,
                font_color="white"
            )

        # Colorspace
        if input_color:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-tw-40-{}*w/h".format(half_burnin_height),
                y="11",
                font_size=15,
                font_color="white",
                text=input_color
            )
        if output_color:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-tw-40-{}*w/h".format(half_burnin_height),
                y="28",
                font_size=15,
                font_color="white",
                text=output_color
            )
        # Scale and overlay of the logo : it must be set as the 2nd input
        # Here we intentionaly remove the ouput to permit to choose the name after
        filter += ",[logo]scale=-1:45[img],[vid][img]overlay=(W/2)-(w/2):H-57"
        return filter, 0, 0


class SendShadingRenderToProdTracker(SendAssetToProdTracker):
    """
    Override of SendAssetToProdTracker to remove sounds as shading does not have sound
    """


class BlenderLightingRenderProduct(RenderProduct):
    send_to_prod_tracker = flow.Child(SendLightingToProdTracker)

    def __init__(self, parent, name):
        super(BlenderLightingRenderProduct, self).__init__(parent, name)

    def get_main_exr_layer(self):
        return "rgba"


class MayaLightingRenderProduct(RenderProduct):
    send_to_prod_tracker = flow.Child(SendLightingToProdTracker)


class MayaSetLightingRenderProduct(RenderProduct):
    send_to_prod_tracker = flow.Child(SetLightingToProdTracker)


class BlenderShadingRenderProduct(BlenderLightingRenderProduct):
    send_to_prod_tracker = flow.Child(SendShadingRenderToProdTracker)
