# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.file.file import Versionable, File, Folder
from smks_studio.flow.common.file.video import ConvertVideo, ConversionPreset
from smks_studio.flow.common.file.render_folder import RenderFolder as _RenderFolder

from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.browsing.browser import PDPlayer

from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct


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


class SendToProdTracker(SmksAction):

    _product = flow.Parent()
    _task = flow.Parent(3)
    _tasks = flow.Parent(4)

    conversion_preset = flow.Param("", ConversionPreset).watched()

    OK = "Launch the rabbid !"
    DEFAULT_MESSAGE = "Want you send a preview to the production tracker ?"

    def run(self, button):
        import tempfile
        from smks_studio.utils.file import get_sequence_pattern

        if button is self.CANCEL:
            return
        id = self._task._prod_tracker_id.get()
        if id:
            project = self.root().project()
            preset = self.conversion_preset.get_preset()
            prod_tracker = project.production_tracker_client()

            frame_rate = project.get_settings().image.frame_rate.get()
            format = 'mp4'
            if preset:
                parameters = preset.get_parameters()
                if parameters.get('frame_rate'):
                    frame_rate = parameters['frame_rate']
                    del parameters['frame_rate']
                if parameters.get('output_video_format'):
                    format = parameters['output_video_format']
                    del parameters['output_video_format']
            else:
                parameters = dict()
            product = self._product.folder.default_product()
            if not product:
                product = self._product.folder.products(True, True)
                if not product:
                    raise RuntimeError("Cannot find images !")
                product = product[0]
            source_path = get_sequence_pattern(product[1])
            start = product[2]
            duration = product[3] - product[2]

            preview = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
            ConvertVideo.convert_sequence(source_path, start, duration, frame_rate, preview, format, **parameters)
            try:
                prod_tracker.add_preview(id, preview)
            except:
                asset_status = self._tasks.get_mapped("Asset_status")
                if asset_status._prod_tracker_id.get():
                    prod_tracker.add_preview(asset_status._prod_tracker_id.get(), preview)


class RenderProduct(FolderProduct):
    FAMILY = 'Rendered'

    update_action = flow.Child(flow.Action).ui(hidden=True)
    files_list = flow.HashParam().ui(hidden=True)
    send_to_prod_tracker = flow.Child(SendToProdTracker)

    def _injection_provider(self, slot_name, default_type):
        if default_type is Versionable:
            return RenderFolder
        return super(RenderProduct, self)._injection_provider(slot_name, default_type)

    def on_validate(self, file):
        super(RenderProduct, self).on_validate(file)
        self.send_to_prod_tracker.run('')

    def update_from_source(self, source):
        return
