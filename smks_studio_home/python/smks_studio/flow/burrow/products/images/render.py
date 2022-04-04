# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction, SmksRelative

from smks_studio.flow.common.file.file import Versionable, File, Folder
from smks_studio.flow.common.file.render_folder import RenderFolder as _RenderFolder, PlayerProgramChoice
from smks_studio.flow.common.file.video import Video
from smks_studio.flow.common.action.video import VideoPlayerChoice
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.browsing.browser import PDPlayer

from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct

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
        if _basename:
            return _basename
        return self.product.name()

    def get_extension(self):
        settings = self.root().project().get_settings()
        return settings.rendering.extension.get()


class SendRenderToProdTracker(SendToProdTracker):

    burn_in = flow.BoolParam(True)

    def get_product_images_info(self):
        import tempfile
        import shutil
        import datetime
        import logging

        from smks_studio.utils.image import burn_text_blender_rendered

        source_path, start, duration = super(SendRenderToProdTracker, self).get_product_images_info()
        source_dir, source_pattern = os.path.split(source_path)
        if not self.burn_in.get() or not os.path.isdir(source_dir):
            return source_path, start, duration

        burned_path = tempfile.mkdtemp(suffix="BURNED")
        for file in os.listdir(source_dir):
            shutil.copyfile(os.path.join(source_dir, file), os.path.join(burned_path, file))

        source = self._product.main_source.get()
        extra = dict()
        if source:
            if isinstance(source, Versionable):
                source = source._mng.parent
            try:
                muster_jobs = source.muster.jobs
            except AttributeError:
                pass
            else:
                versions = self._product.folder.get_valid_versions()
                for job in muster_jobs.mapped_items():
                    settings = job.settings.get()
                    if settings.get("version") in versions:
                        extra["rendered by"] = job.user.get()
                        extra["rendered at"] = datetime.datetime.fromtimestamp(job.timestamp.get()).strftime('%Y/%m/%d %Hh%M')
                        break
        burn_text_blender_rendered(burned_path, dest=burned_path, extra=extra)
        return os.path.join(burned_path, source_pattern), start, duration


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
    FAMILY = 'Rendered'

    publish = SmksRelative(default_type=flow.Action)
    open_with = flow.Child(OpenWithAction)  # type: OpenWithAction
    play_video = flow.Child(OpenVideoWithAction)  # type: OpenVideoWithAction
    initialize_folder = flow.Child(InitializeRenderProductFolderAction)  # type: InitializeRenderProductFolderAction
    update_action = flow.Child(flow.Object).ui(hidden=True)
    files_list = flow.HashParam().ui(hidden=True)
    send_to_prod_tracker = flow.Child(SendRenderToProdTracker)  # type: SendRenderToProdTracker
    movie = flow.Child(RenderVideo)  # type: RenderVideo

    def _injection_provider(self, slot_name, default_type):
        if default_type is Versionable:
            return RenderFolder
        return super(RenderProduct, self)._injection_provider(slot_name, default_type)

    def get_child_relative_oid(self, relation):
        if relation is RenderProduct.publish:
            return self.file.publish.oid()

    def on_validate(self, file):
        import threading
        import time

        print("ON VALIDATE")

        if file is self.folder:
            super(RenderProduct, self).on_validate(file)
            self.send_to_prod_tracker.force_conversion.set(True)
            threading.Thread(target=self.send_to_prod_tracker.run, args=['']).start()
            time.sleep(2)
            threading.Thread(target=self.folder.update_products_list).start()
            time.sleep(2)
        elif file is self.movie:
            if not os.path.isdir(self.folder.path()):
                self.send_to_prod_tracker.force_conversion.set(False)
                threading.Thread(target=self.send_to_prod_tracker.run, args=['']).start()
                time.sleep(2)

    def update_from_source(self, source, wait_timeout=0):
        return

    def get_main_exr_layer(self):
        return ""

    def get_direct_read_path(self):
        if not os.path.isdir(self.folder.path()) and os.path.isfile(self.movie.path()):
            return self.movie.get_direct_read_path()
        return super(RenderProduct, self).get_direct_read_path()
    
    def summary(self):
        if not os.path.isdir(self.folder.path()):
            return self.movie.summary()
        return super(RenderProduct, self).summary()


class SendBlenderRenderToProdTracker(SendRenderToProdTracker):
    _task = flow.Parent(3)
    _shot = flow.Parent(5)

    burn_in = flow.Param(False).ui(hidden=True)

    def get_sounds(self):
        return [dict(path=sound) for sound in self._shot.get_sounds()]


class BlenderRenderProduct(RenderProduct):

    send_to_prod_tracker = flow.Child(SendBlenderRenderToProdTracker)  # type: SendBlenderRenderToProdTracker

    def __init__(self, parent, name):
        super(BlenderRenderProduct, self).__init__(parent, name)
        self.send_to_prod_tracker.burn_in.set(False)

    def get_main_exr_layer(self):
        return "Master.Combined"
