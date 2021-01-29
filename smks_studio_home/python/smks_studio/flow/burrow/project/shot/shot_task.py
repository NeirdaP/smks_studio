# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_kabaret.utils import copy_child

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, BaseInput
from smks_studio.flow.common.file.video import ConvertVideo, ConversionPreset

from smks_studio.flow.common.task.product_task import ProductTask

from ..casting.asset_actor_input import AssetActorInput


class AddAssetAsInputConnectAction(flow.ConnectAction):

    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        from ..asset import Asset
        from ..casting import CastingItem

        files = []
        for o in objects:
            if isinstance(o, Asset) or isinstance(o, CastingItem):
                files.append(o)
        if files:
            return "Add %i assets" % len(files)
        return None

    def run(self, objects, urls):
        from ..asset import Asset
        from ..casting import CastingItem

        for asset in objects:
            cast_id = None
            if isinstance(asset, CastingItem):
                cast_id = asset.cast_id.get()
                asset = asset.asset.get()
            if not isinstance(asset, Asset):
                continue
            self._inputs.add_input_from_asset(asset, cast_id)
        self._inputs.touch()


class UpdateInputsFromCastingAction(SmksAction):

    _inputs = flow.Parent()
    _task = flow.Parent(2)
    _shot = flow.Parent(4)

    def allow_context(self, context):
        return self._task.enabled_casting_actor_types() and self._shot.casting.mapped_names()

    def run(self, button):
        self._inputs.update_from_casting()


class ShotInputs(Inputs):
    _task = flow.Parent()
    _shot = flow.Parent(3)

    _add_input_from_asset_connection = flow.Child(AddAssetAsInputConnectAction)
    update_from_casting_action = flow.Child(UpdateInputsFromCastingAction).ui(label="Update From Casting")

    def __init__(self, parent, name):
        super(ShotInputs, self).__init__(parent, name)
        if len(self) < len(self._shot.casting):
            self.update_from_casting()

    def update_from_casting(self):
        existing = set(self.mapped_names())
        if self._task.enabled_casting_actor_types():
            for item in self._shot.casting.mapped_items():
                asset = item.asset.get()
                if asset and not self.has_asset(item.asset.get(), item.cast_id.get()):
                    try:
                        existing.remove(self.add_input_from_asset(item.asset.get(), item.cast_id.get()).name())
                    except (ValueError, KeyError):
                        pass
        for name in existing:
            if isinstance(self.get_mapped(name), AssetActorInput):
                self.remove(name)

    def get_next_id(self, asset):
        names = self.mapped_names()
        max_index = 0
        for name in names:
            item = self.get_mapped(name)
            if not isinstance(item, AssetActorInput):
                continue
            if not item.asset.get() or item.asset.get() != asset:
                continue
            index = item.cast_id.get() or 0
            max_index = max(max_index, index)
        return max_index + 1

    def has_asset(self, asset, cast_id):
        input_name = "%s_id%s" % (asset.name, cast_id)
        return self.has_mapped_name(input_name)

    def add_input_from_asset(self, asset, cast_id=None):
        cast_id = str(cast_id) if cast_id else ''
        for existing_name in self.mapped_names():
            if cast_id:
                if cast_id not in existing_name:
                    continue
            if asset.name() in existing_name:
                input = self.get_mapped(existing_name)
                if isinstance(input, AssetActorInput) and input.asset.get() == asset\
                        and (not cast_id or cast_id != self.get_mapped(existing_name).cast_id.get()):
                    return input
        input_name = asset.name()
        if cast_id:
            input_name = "%s_id%s" % (input_name, cast_id)
        else:
            cast_id = self.get_next_id(asset)
        input = self.add(input_name, AssetActorInput)
        input.namespace.set(input_name)
        input.cast_id.set(cast_id)
        input.asset.set(asset)
        return input


class SendToProdTracker(SmksAction):

    _sequence = flow.Parent(4)
    _task = flow.Parent(2)

    conversion_preset = flow.Param("", ConversionPreset).watched()

    OK = "Launch the rabbid !"
    DEFAULT_MESSAGE = "Want you send a preview to the production tracker ?"

    def _fill_ui(self, ui):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        ui["icon"] = prod_tracker.ICON

    def run(self, button):
        raise NotImplementedError()
        import glob
        import json
        import tempfile
        from smks_studio.utils.file import get_sequence_pattern, get_sequence_glob_pattern

        if button is self.CANCEL:
            return
        id = self._task._prod_tracker_id.get()

        if id:
            images = []
            project = self.root().project()
            preset = self.conversion_preset.get_preset()
            prod_tracker = project.production_tracker_client()
            for shot in self._sequence.get_sequence_shots():
                try:
                    shot_task = shot.get_task(self._task.name())
                except flow.MappedNameError:
                    continue
                shot_images = None
                for product in shot_task.products.mapped_items():
                    try:
                        shot_images = product.folder.default_product(force_update=True)
                        if not shot_images:
                            shot_images = product.folder.products(True, True)[0]
                    except (AttributeError, IndexError):
                        continue
                    if shot_images:
                        break

                if not shot_images:
                    continue
                source_path = get_sequence_pattern(shot_images[1])
                start = shot_images[2]
                duration = shot_images[3] - shot_images[2] + 1

                sounds = []
                fps = project.get_settings().image.frame_rate.get()

                directory = os.path.dirname(source_path)
                meta_files = glob.glob1(directory, "*.meta")
                meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

                data = {}
                logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
                if os.path.exists(meta_file):
                    with open(meta_file) as fp:
                        data = json.load(fp)
                    sounds = data.get("sounds", [])
                    if data.get("sound"):
                        sounds.append(data.get("sound"))
                    for i in range(len(sounds)):
                        sounds[i]["path"] = os.path.join(directory, sounds[i]["filename"])
                    fps = data.get("frame_rate", fps)

                if data:
                    duration = data.get('frame_count')

                format = 'mp4'
                if preset:
                    parameters = preset.get_parameters()
                    if parameters.get('output_video_format'):
                        format = parameters['output_video_format']
                        del parameters['output_video_format']
                else:
                    parameters = dict()

            preview = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
            ConvertVideo.convert_sequence(source_path, start, duration, fps, preview, format, sounds=sounds, **parameters)
            try:
                prod_tracker.add_preview(id, preview)
            except:
                asset_status = self._tasks.get_mapped("Asset_status")
                if asset_status._prod_tracker_id.get():
                    prod_tracker.add_preview(asset_status._prod_tracker_id.get(), preview)
            logging.getLogger("kabaret.smks_studio.blast").info("Blast %s has been sended to prod tracker !" %
                                                                self._product.folder.get_valid_versions())


class BABGroup(flow.Object):

    ICON = 'sequence'

    _task = flow.Parent()
    _shot = flow.Parent(3)

    send_to_prod_tracker = flow.Child(SendToProdTracker)

    def _fill_ui(self, ui):
        if not self._task.allow_bab() or self._shot.shot.get():
            ui['hidden'] = True


class ShotProductTask(ProductTask):

    _shot = flow.Parent(2)
    inputs = copy_child(ProductTask.inputs, ShotInputs)
    bab = flow.Child(BABGroup)
    
    def __init__(self, parent, name):
        super(ShotProductTask, self).__init__(parent, name)
        if not self.works.mapped_names():
            work_type = self.get_default_work_type()
            if work_type:
                self.works.add('', work_type)
        if not self.outputs.mapped_names():
            product_type = self.get_default_product_type()
            if product_type:
                self.outputs.add('', product_type)

    @classmethod
    def enabled_casting_actor_types(cls):
        return []

    def allow_bab(self):
        return False

    def env_namespace(self):
        return 'Default'

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(ShotProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self._shot.name().title(), self.name().title())

    def get_shot(self):
        return self._shot
