# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging
import glob
import json
import tempfile
import shutil
import datetime

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksMap
from smks_kabaret.utils import copy_child

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, BaseInput
from smks_studio.flow.common.action.video import ConvertVideo, ConversionPreset
from smks_studio.flow.common.file.video import Video
from smks_studio.flow.common.file.path import FileMixin, FolderMixin

from smks_studio.flow.common.task.product_task import ProductTask

from ..casting.asset_actor_input import AssetActorInput
from ..dispatcher import DispatcherTaskMixin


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
        self._inputs.touch()


class ShotInputs(Inputs):
    _task = flow.Parent()
    _shot = flow.Parent(3)

    _add_input_from_asset_connection = flow.Child(AddAssetAsInputConnectAction)
    update_from_casting_action = flow.Child(UpdateInputsFromCastingAction).ui(label="Update From Casting")

    def __init__(self, parent, name):
        super(ShotInputs, self).__init__(parent, name)
        # if len(self) < len(self._shot.casting):
        #     self.update_from_casting()

    def make_name(self, asset, id):
        return "%s_id%s" % (asset.name(), id)

    def get_input_from_asset(self, asset, id=None):
        if id is not None:
            try:
                return self.get_mapped(self.make_name(asset, id))
            except flow.MappedNameError:
                return None
        else:
            asset_name = asset.name()
            for name in self.mapped_names():
                if name.startswith(asset_name):
                    input = self.get_mapped(name)
                    if input.asset.get() == asset:
                        return input
        return None

    def update_from_casting(self):
        existing = set(self.mapped_names())
        if self._task.enabled_casting_actor_types():
            for name in self._shot.casting.mapped_names():
                if name in existing:
                    input = self.get_mapped(name)
                    item = self._shot.casting.get_mapped(name)
                    input.enabled.set(item.enabled.get())
                    existing.remove(input.name())
                else:
                    item = self._shot.casting.get_mapped(name)
                    try:
                        existing.remove(self._add_input_from_asset(item.casted.get(), item.cast_id.get()).name())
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
        input_name = "%s_id%s" % (asset.name(), cast_id)
        return self.has_mapped_name(input_name)

    def remove_asset(self, asset, cast_id):
        cast_id = str(cast_id)
        asset_name = asset.name() if isinstance(asset, flow.Object) else asset
        for existing_name in self.mapped_names():
            if cast_id not in existing_name:
                continue
            if asset_name in existing_name:
                input = self.get_mapped(existing_name)
                if isinstance(input, AssetActorInput) and input.asset.get().name() == asset_name\
                        and (not cast_id or cast_id == self.get_mapped(existing_name).cast_id.get()):
                    self.remove(existing_name)
                    return

    def add_input_from_asset(self, asset, cast_id=None):
        """
        :rtype: AssetActorInput
        """
        cast_id = str(cast_id) if cast_id else ''
        for existing_name in self.mapped_names():
            if cast_id:
                if cast_id not in existing_name:
                    continue
            if asset.name() in existing_name:
                input = self.get_mapped(existing_name)
                if isinstance(input, AssetActorInput) and input.asset.get() == asset\
                        and (not cast_id or cast_id == self.get_mapped(existing_name).cast_id.get()):
                    return input
        return self._add_input_from_asset(asset, cast_id)

    def add_input_from_casting_items(self, casting_items):
        """
        :param casting_items: list of dict (asset, cast_id)
        :return:
        """
        inputs = []
        for item in casting_items:
            cast_id = str(item['cast_id'])
            asset = item['asset']
            for existing_name in self.mapped_names():
                if cast_id not in existing_name or cast_id != self.get_mapped(existing_name).cast_id.get():
                    continue
                if asset.name() in existing_name:
                    input = self.get_mapped(existing_name)
                    if isinstance(input, AssetActorInput) and input.asset.get() == asset:
                        inputs.append(input)
                        continue
            inputs.append(self._add_input_from_asset(asset, cast_id))
        return inputs

    def _add_input_from_asset(self, asset, cast_id=None):
        """
        :rtype: AssetActorInput
        """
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


class BurninOptions(flow.values.MultiChoiceValue):

    _bab = flow.Parent(2)

    def choices(self):
        return self._bab.BURNIN_OPTIONS


class WhichToSend(flow.values.ChoiceValue):

    _make_bab = flow.Parent()

    NONE, RAW, BURNED = 'Do Not Send', 'Raw BAB', 'Burned BAB'
    CHOICES = [NONE, BURNED, RAW]

    def _choices(self):
        if self._make_bab.make_raw_n_burned_bab.get():
            return self.CHOICES
        burnin_options = self._make_bab.burnin_options.get()
        if burnin_options:
            return [self.NONE, self.BURNED]
        return [self.NONE, self.RAW]

    def choices(self):
        return self._choices()

    def get(self):
        value = super(WhichToSend, self).get()
        choices = self._choices()
        if value not in choices:
            return choices[-1]
        return value


class MakeBAB(SmksAction):

    icon = 'sequence'

    _sequence = flow.Parent(4)
    _task = flow.Parent(2)
    _bab = flow.Parent()

    burnin_options = flow.Param([], BurninOptions).watched()
    make_raw_n_burned_bab = flow.BoolParam(False).ui(tooltip="If checked, two bab are made,"
                                                             " one with burnin and one without").watched()
    size_font = flow.Param(15)
    logo_ratio = flow.Param(0.05)

    change_status = flow.BoolParam(False)
    conversion_preset = flow.Param("", ConversionPreset)

    # add _ at the end because send_to_prod_tracker was a boolean
    send_to_prod_tracker_ = flow.Param(WhichToSend.NONE, WhichToSend)

    OK = "Launch the rabbid !"
    DEFAULT_MESSAGE = "Want you send a preview to the production tracker ?"

    def process(self):
        burn_in = self.burnin_options.get()
        if self.make_raw_n_burned_bab.get():
            if not burn_in:
                burn_in = ['Range', 'Frame', 'Date', 'Version']
            self._bab.build(burn_in_options=None, size_font=self.size_font.get(),
                            logo_ratio=self.logo_ratio.get(),
                            conversion_preset=self.conversion_preset.get_preset())
        self._bab.build(burn_in_options=burn_in, size_font=self.size_font.get(), logo_ratio=self.logo_ratio.get(),
                        conversion_preset=self.conversion_preset.get_preset())

        if self.make_raw_n_burned_bab.get() or not burn_in:
            vs_system = self.root().project().versioning_system()
            burned_version = [ver for ver in self._bab.burned.get_valid_versions() if ver != 'HEAD'][-1]
            raw_version = [ver for ver in self._bab.raw.get_valid_versions() if ver != 'HEAD'][-1]
            vs_system.add_version_to_version(self._bab, "MATCHING_BURNED_%s" % burned_version, "HEAD")
            vs_system.add_version_to_version(self._bab.burned, "MATCHING_RAW_%s" % raw_version, "HEAD")

        if self.send_to_prod_tracker_.get() != WhichToSend.NONE:
            self._bab.send_to_prod_tracker(change_status=self.change_status.get(),
                                           burned=self.send_to_prod_tracker_.get() == WhichToSend.BURNED)

    def run(self, button):
        import threading

        if button is self.CANCEL:
            return
        threading.Thread(target=self.process).start()

    def child_value_changed(self, child_value):
        if child_value in (self.burnin_options, self.make_raw_n_burned_bab):
            self.send_to_prod_tracker_.touch()
            return
        return super(MakeBAB, self).child_value_changed(child_value)


class BurnedBAB(Video):

    _bab = flow.Parent()
    _task = flow.Parent(2)
    _sequence = flow.Parent(4)

    def path_dirname(self):
        return self._bab.path_dirname()

    def path_basename(self):
        basename = self._basename.get()
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        if basename:
            return basename + ext
        return "%s_%s_BURNED" % (self._sequence.name(), self._task.name()) + ext


class BABGroup(Video):

    ICON = 'sequence'
    BURNIN_OPTIONS = [
        "Range", "Frame",
        "Version", "Date",
        'User',
        "Camera", "Lens",
    ]

    _task = flow.Parent()
    _sequence = flow.Parent(3)

    burned = flow.Child(BurnedBAB)
    make_bab = flow.Child(MakeBAB)

    def path_basename(self):
        basename = self._basename.get()
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        if basename:
            return basename + ext
        return "%s_%s" % (self._sequence.name(), self._task.name()) + ext

    def path(self):
        path = super(BABGroup, self).path()
        if not os.path.exists(path):
            burned = self.burned.path()
            if os.path.isfile(burned):
                return burned
        return path

    def _fill_ui(self, ui):
        ui['hidden'] = not self._sequence.is_sequence()

    def build(self, burn_in_options=None, size_font=15, logo_ratio=0.05, conversion_preset=None, max_threads=5):
        import threading
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern, get_sequence_glob_pattern, file_modification_date

        from smks_studio.utils.image import burn_text, is_image
        from smks_studio.utils.file import get_frame_id

        images = []
        sounds = []
        threads = []

        if burn_in_options:
            bab_version = self.burned.compute_new_version()
        else:
            bab_version = self.compute_new_version()
        
        if not burn_in_options:
            burn_in_options = set()

        project = self.root().project()
        if burn_in_options:
            bab = self.burned
        else:
            bab = self

        fps = project.get_settings().image.frame_rate.get()
        resolution = project.get_settings().image.get_resolution()
        logger = logging.getLogger('kabaret.smks_studio.bab.%s' % bab.path_basename())
        logger.info("%s Video Conversion starting" % bab.path_basename())
        layer = ''

        for shot in self._sequence.get_sequence_shots():
            try:
                shot_task = shot.get_task(self._task.name())
            except flow.MappedNameError:
                continue
            shot_images = None
            shot_sounds = []
            image_version = 'unknown'

            default_product = shot_task.default_images_product()
            product = None
            try:
                shot_images = default_product.folder.default_product(force_update=True)
            except Exception as e:
                import traceback
                logger.debug(str(e))
            else:
                product = default_product

            if not shot_images:
                for product in shot_task.products.mapped_items():
                    try:
                        shot_images = product.folder.default_product(force_update=True)
                        if not shot_images:
                            shot_images = product.folder.products(True, True)[0]
                    except (AttributeError, IndexError, KeyError):
                        continue
                    break

            if product:
                image_versions = product.folder.get_valid_versions()
                for version in image_versions:
                    if version == 'HEAD':
                        image_versions.remove(version)
                image_version = image_versions[0]

                try:
                    layer = product.get_main_exr_layer()
                except AttributeError:
                    pass

            if shot_images:
                source_path = get_ffmpeg_sequence_pattern(shot_images[1])
                start = shot_images[2]
                duration = shot_images[3] - shot_images[2] + 1

                source_dir, source_pattern = os.path.split(source_path)
                if not os.path.isdir(source_dir):
                    continue
                meta_files = glob.glob1(source_dir, "*.meta")
                meta_file = os.path.join(source_dir, meta_files[0]) if meta_files else ''

                data = {}
                logger.debug("Loading meta: %r" % meta_file)
                camera = 'unknown'
                lens = 'unknown'
                user = 'unknown'

                if os.path.exists(meta_file):
                    with open(meta_file) as fp:
                        data = json.load(fp)

                    for sound in shot_sounds:
                        sound["offset"] = shot.montage.first.get()
                        sound["path"] = os.path.join(source_dir, sound["filename"])
                        sound["source_end"] = int(sound.get("source_end", 0))
                        sound["source_start"] = int(sound.get("source_start", 0))
                        sounds.append(sound)
                    fps = data.get("frame_rate", fps)

                if data:
                    duration = data.get('frame_count')

                if burn_in_options:
                    frames_info = data.get('frame_data', dict())
                    if not isinstance(frames_info, dict):
                        frames_info = dict()

                    burned_path = tempfile.mkdtemp(suffix="BURNED")
                    max = len(os.listdir(source_dir))
                    logger.info("[%s] Burning metadata\nprogress:0" % bab.path_basename())
                    for i, file in enumerate(sorted(os.listdir(source_dir))):
                        logger.info("[%s, %s] Burning metadata\nprogress:%s" % (bab.path_basename(), shot.name(), 100 * i / max))
                        dst = os.path.join(burned_path, 'burned_' + file)
                        src = os.path.join(source_dir, file)
                        shutil.copyfile(src, dst)
                        if is_image(file):
                            try:
                                frame = get_frame_id(file)
                            except ValueError:
                                continue
                            frame_info = frames_info.get(str(frame)) or frames_info.get(frame, dict())
                            date = datetime.datetime.fromtimestamp(file_modification_date(src)).strftime('%Y/%m/%d %Hh%M')
                            info = [
                                "Range:%s -> %s" % (start, start+duration),
                                "Frame:%s" % get_frame_id(file),
                                "User:%s" % user,
                                "Version:BAB %s  Image %s" % (bab_version, image_version),
                                "Date:%s" % date,
                                "Camera:%s" % frame_info.get('camera', camera),
                                "Lens:%s" % frame_info.get('camera_focal', lens),
                            ]
                            info = ["%s" % shot.name()] + [i for i in info if i.split(':', 1)[0] in burn_in_options]

                            if len(threads) > max_threads:
                                thread = threads.pop(0)
                                thread.join()

                            thread = threading.Thread(target=burn_text, args=[dst, '\n'.join(info), dst],
                                             kwargs=dict(
                                                 align_x='right',
                                                 size_font=size_font,
                                                 supa_logo_size=(logo_ratio, logo_ratio)
                                             ))
                            thread.start()
                            threads.append(thread)

                    logger.info("[%s, %s] Burning metadata\nprogress:100" % (bab.path_basename(), shot.name()))
                    source_path = os.path.join(burned_path, 'burned_' + os.path.basename(source_path))

                images.append(dict(
                    path=source_path,
                    images_start=start, duration=duration, fps=fps,
                    edit_start=shot.montage.first.get()
                ))

            if not shot_sounds:
                for sound_path in shot.get_sounds():
                    sound = dict()
                    sound["offset"] = shot.montage.first.get()
                    sound["path"] = sound_path
                    sounds.append(sound)

        for thread in threads:
            thread.join()

        format = 'mp4'
        if conversion_preset:
            parameters = conversion_preset.get_parameters()
            if parameters.get('output_video_format'):
                format = parameters['output_video_format']
                del parameters['output_video_format']
            if parameters.get('frame_rate'):
                del parameters['frame_rate']
            if parameters.get('resolution'):
                del parameters['resolution']
            self.type.set(format)
        else:
            parameters = dict()
            if self.path().endswith('.mov'):
                parameters["output_video_format"] = "mov"
                parameters["output_pixel_format"] = "yuv422p"
                parameters["output_video_codec"] = "prores"
                parameters["output_encode_mode"] = "veryslow"
            else:
                parameters["output_pixel_format"] = "yuv420p"
                parameters["output_video_codec"] = "libx264"

        logger.info("%s Video Conversion, running ffmpeg converter..." % bab.path_basename())
        preview = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
        ConvertVideo.convert_multi_sequences(images, preview, format, resolution=resolution,
                                             duration=self._sequence.montage.nb_frames.get(),
                                             sounds=sounds, layer=layer, **parameters)
        logger.info("%s Video Converted" % bab.path_basename())

        bab.add_to_versioning()
        shutil.copyfile(preview, bab.path())
        bab.do_publish("New BAB", True)

    def send_to_prod_tracker(self, burned=False, change_status=False, other_task=None):
        bab = self.burned if burned else self

        project = self.root().project()
        if other_task:
            task = other_task
        else:
            task = self._task
        id = task._prod_tracker_id.get()
        prod_tracker = project.production_tracker_client()

        task_status = "Supervisor review" if change_status else None
        prod_tracker.add_preview(id, bab.path(), task_status=task_status)
        logging.getLogger("kabaret.smks_studio.maya").info("BAB has been sent to prod tracker !")


class ShotProductTask(ProductTask):

    _shot = flow.Parent(2)
    inputs = copy_child(ProductTask.inputs, ShotInputs).ui(show_filter=True)
    outputs = copy_child(ProductTask.outputs).ui(show_filter=True)  # type: SmksMap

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

    def get_maya_settings(self):
        settings = self.get_settings().maya.as_dict()
        first, last = self._shot.get_montage().get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    @classmethod
    def enabled_casting_actor_types(cls):
        return []

    def copy_actor_inputs_from_task(self, other_task):
        """
        copy compatible actor inputs from an other task to self.inputs
        :param ShotProductTask other_task:
        """
        enabled_actors = self.enabled_casting_actor_types()

        for input in other_task.inputs.mapped_items():
            if isinstance(input, AssetActorInput) \
                    and input.actor.get_actor_type() in enabled_actors:
                new_input = self.inputs.add_input_from_asset(input.asset.get(), input.cast_id.get())
                new_input.actor.set(input.actor.get())
                new_input.version.set(input.version.get())

    def allow_bab(self):
        return False

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(ShotProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self.get_shot().name().title(), self.name().title())

    def get_shot(self):
        """
        :return: Get the parent shot
        :rtype: smks_studio.flow.burrow.project.shot.Shot
        """
        return self._shot

    def get_settings(self):
        return self.get_shot().get_settings()

    def get_casting_info(self, base_casting=None):
        return self.get_shot().get_casting_info()

    def get_shots_info(self, base_casting=None):
        return self.get_shot().get_shots_info(base_casting)

    def set_shots_info(self, info):
        return self.get_shot().set_shots_info(info)

    def get_montage(self):
        return self.get_shot().montage

    def get_casting(self):
        return self.get_shot().get_casting()

    def get_prod_tracker_task(self):
        """
        Gets the task infos from prod tracker, if it can't find anything, returns None
        :return: prod tracker's task dict, if nothing was found in prod tracker, returns None
        :rtype: dict or None
        """
        from smks_studio.flow.common.prod_trackers import InvalidIDError

        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")

        prod_tracker = self.root().project().production_tracker_client()

        shot = self.get_shot()
        if shot.is_sequence():
            sequence = shot
            film = sequence.get_film()
            try:
                task_dict = prod_tracker.get_task_by_episode_sequence_shot_name(
                    task_name=self.name(),
                    episode_name=film.name(),
                    sequence_name=sequence.name(),
                    shot_name=self.root().project().admin.production_tracker.sequence_name.get(),
                    name_comparator=self.conform_name_for_prod_tracker
                )
                return task_dict
            except InvalidIDError as e:
                logger.debug(e)
                return

        else:
            film = shot.get_film()
            sequence = shot.get_sequence()
            try:
                task_dict = prod_tracker.get_task_by_episode_sequence_shot_name(
                    task_name=self.name(),
                    episode_name=film.name(),
                    sequence_name=sequence.name(),
                    shot_name=shot.name(),
                    name_comparator=self.conform_name_for_prod_tracker
                )
                return task_dict
            except InvalidIDError as e:
                logger.debug(e)
                return

    def send_product_to_task(self, product, task_types=None):
        from smks_studio.flow.burrow.products.maya.baked import MayaActorAnimBaked
        from smks_studio.flow.burrow.products.maya.baked import MayaActorLayoutBaked

        for task_type in task_types:
            task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
            task.inputs.update_from_casting()

            # Add as inputs
            input = task.inputs.add_input_from_product(product)

            # write inputs attribute from product
            if isinstance(product, MayaActorAnimBaked):
                input.namespace.set(product.namespace.get())
            elif isinstance(product, MayaActorLayoutBaked):
                input.namespace.set(product.assets_linked.get())


class ShotDispatcherTask(ShotProductTask, DispatcherTaskMixin):

    """
    Subclass this on shot tasks designed to be rendered on dispatcher
    This provides methods that will be triggered by dispatcher,
    for example sending infos to prod tracker off the rendered images
    """

    def get_prod_tracker_task_id(self):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        task_name = self.get_prod_tracker_render_task_name()
        shot = self.get_shot()
        sequence = shot.get_sequence()
        film = sequence.get_film()
        task = prod_tracker.get_task_by_episode_sequence_shot_name(task_name,
                                                                                   film.name(),
                                                                                   sequence.name(),
                                                                                   shot.name())
        return task["id"]

    def get_prod_tracker_render_task_name(self):
        """
        Implement this by returning the name of the prod tracker task you want to send the infos to
        :return: prod tracker's render task name
        :rtype: str
        """
        raise NotImplementedError()

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

    def get_render_folder(self, basename, create=True):
        """
        For Dispatcher, get the folder object which correspond to the given
        basename, if it does not exist, it will be created if create is True
        :param basename:
        :param create: if True creates the render folder
        :rtype: smks_studio.flow.burrow.products.images.render.RenderFolder
        """
        from smks_studio.flow.burrow.products.images.render import RenderProduct

        name = self.make_folder_key(basename)
        try:
            render = self.products.get_mapped(name)
        except flow.MappedNameError:
            render_product_type = next(
                product_type for product_type in self.available_product_types()
                if issubclass(product_type, RenderProduct)
            )
            if create:
                render = self.products.direct_add_product(name, render_product_type)
            else:
                raise KeyError("There is no folder with name %r" % basename)
        return render.folder

    def get_folder_from_scene_name_and_render_name(self, scene_basename, render_name, create=False):
        """
        For Dispatcher, get the render folder for the the scene name and render name
        :param scene_basename:
        :param render_name:
        :param create: if True creates the render folder
        """
        basename = self.make_folder_name(scene_basename, render_name)
        return self.get_render_folder(basename, create)

    def make_folder_name(self, scene_basename, render_name):
        """
        For Dispatcher, format the render folder name according to the the scene name and
        write node name
        :param scene_basename:
        :param render_name:
        """
        if render_name == "All":
            # default layer for blender, to get retro compatibility, we
            # get the original render folder name
            return "{}-Rendered".format(self._shot.name())
        return "{}-Rendered_{}".format(self._shot.name(), render_name)
