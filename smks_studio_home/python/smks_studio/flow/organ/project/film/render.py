"""
Render Module, contains rendering folder and Muster submit actions
"""

import os
import contextlib
import logging

import kabaret.flow as flow

from smks_kabaret.flow import SmksAction

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.browsing.browser import PDPlayer, DJVPlayer, MrViewer
from smks_studio.flow.common.action.blender import BABBlenderEdit, BABBlenderContext
from smks_studio.flow.common.action.nuke import NukePlayer
from smks_studio.flow.common.action.edit_action import ExploreEditAction

from smks_studio.flow.muster import submit as muster_submit


class FolderChoice(flow.values.ChoiceValue):

    STRICT_CHOICES = False
    
    _layer = flow.Parent(2)
    
    def __init__(self, parent, name):
        super(FolderChoice, self).__init__(parent, name)
        self._folders_cache = dict()
        self.set(None)
        self.set_default_value(None)
    
    def choices(self, update=False):
        if not self._folders_cache:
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


class RenderLayerPlayer(PDPlayer):

    _render_layer = flow.Parent()
    layer = flow.Param('', FolderChoice)

    def action_brief(self):
        return "Open images sequence with PDPlayer"

    def allow_context(self, context):
        return os.path.dirname(self._render_layer.path_dirname())
    
    def needs_dialog(self):
        return len(self.layer.choices()) > 1

    def get_buttons(self):
        buttons = super(RenderLayerPlayer, self).get_buttons()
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
        return super(RenderLayerPlayer, self)._get_edited_path(button)


class BlenderAction(flow.Action):

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ["Cancel", "OK"]

    def run(self, button):
        logger = logging.getLogger('kabaret.smks_studio.blender')
        logger.info("Yolo")


class RenderLayerBlenderContext(BABBlenderContext):
    export = flow.Child(BlenderAction)
    a_param = flow.Param("")


class RenderLayerBlenderEdit(BABBlenderEdit):

    _layer = flow.Parent(2)
    _shot_task = flow.Parent(4)

    _blender_context = flow.Child(RenderLayerBlenderContext)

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

    BLENDER, DJV, NUKE, MR_VIEWER = 'Blender', "DJV", "Nuke", "MrViewer"
    CHOICES = [BLENDER, DJV, NUKE, MR_VIEWER]

    @classmethod
    def default(cls):
        return cls.CHOICES[0]


class RenderLayerNukePlayer(NukePlayer):

    _open_with = flow.Parent()

    def _get_edited_path(self, button):
        from smks_studio.flow.common.file import get_nuke_sequence_pattern
        path = self._open_with.get_images()[1]
        return get_nuke_sequence_pattern(path)

    def get_frames_range(self):
        images = self._open_with.get_images()
        return images[2], images[3]


class RenderLayerDJVPlayer(DJVPlayer):

    _open_with = flow.Parent()

    def _get_edited_path(self, button):
        return self._open_with.get_images()[1]


class RenderLayerMRViewer(MrViewer):

    _open_with = flow.Parent()

    def _get_edited_path(self, button):
        from smks_studio.flow.common.file import get_sequence_pattern
        path = self._open_with.get_images()[1]
        return get_sequence_pattern(path)

    def get_environment_dict(self, button, for_rendering=False):
        env_dict = super(RenderLayerMRViewer, self).get_environment_dict( button, for_rendering)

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

    _nuke_player = flow.Child(RenderLayerNukePlayer)
    _mr_viewer = flow.Child(RenderLayerMRViewer)
    _djview = flow.Child(RenderLayerDJVPlayer)
    _blender = flow.Child(RenderLayerBlenderEdit)

    player = flow.Param(PlayerProgramChoice.default(), PlayerProgramChoice)

    OK = 'Open'

    def needs_dialog(self):
        return True

    def action_brief(self):
        return "Open images sequence chosen player"

    def get_settings_dict(self):
        return self._shot_task.get_settings().as_dict()

    def get_settings(self):
        return self._shot_task.get_settings()

    def get_images(self):
        products = self._layer.products(direct_path=True, update=True)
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


class RenderFolder(ReviewableFolder):

    render = flow.Parent(2)
    open_with = flow.Child(OpenRenderWith).ui(label="Open With...")
    open = flow.Child(RenderLayerPlayer)
    basename = flow.Param('').ui(editable=False)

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

        return film_name+'_'+seq_name+'_'+shot_name+'-render-'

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


class ExploreRenderLayersAction(ExploreEditAction):

    def _get_edited_path(self, button):
        render_layers = self._file
        path = self._get_longest_existing_dir_path(
            render_layers.path().replace('//', '/')
        )
        return path


class RefreshRenderLayersAction(flow.Action):
    # SHOW_IN_PARENT_INLINE = False
    _render_layers = flow.Parent()

    def needs_dialog(self):
        return True

    def run(self, button):
        self.message.set('Refreshing')
        self._render_layers._refresh(self._progress)
        self.message.set('')
        return self.get_result()

    def _progress(self, nb_step, curr_step, msg):
        self.message.set('Reading Folder: %s (%s/%s' % (nb_step, curr_step, msg))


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


class RenderFolders(flow.Map, FolderMixin):
    ICON = 'folder'

    render = flow.Parent()

    explore = flow.Child(ExploreRenderLayersAction)
    open_render = flow.Child(OpenRenderLayer).ui(hidden=True)

    @classmethod
    def mapped_type(cls):
        return RenderFolder

    def __init__(self, parent, name):
        super(RenderFolders, self).__init__(parent, name)

    def mapped_names(self, page_num=0, page_size=None):
        if not self._mapped_names.len():
            self.update_items()
        return super(RenderFolders, self).mapped_names()

    def update_items(self):
        item_names = self._mapped_names.get()

        self._mapped_names.revert_to_default()
        self._mapped_types.set({})

        for name in item_names:
            try:
                self._mng.destroy_child(name)
            except flow.MissingChildError:
                pass

        path = self.path()
        if not os.path.isdir(path):
            return

        prefix = self.mapped_type().get_layer_folder_prefix_for_layers(self)
        folders = [i for i in os.listdir(path) if os.path.isdir(os.path.join(path, i))]
        for f in folders:
            if f.startswith(prefix):
                self.add_folder(f)

    def make_key(self, name):
        return 'F_' + name.replace('.', '').replace('-', '_')

    def add_folder(self, basename, mapped_type=None):
        name = self.make_key(basename)
        folder = self.add(name, mapped_type)
        folder.basename.set(basename)
        return folder

    def get_folder(self, basename, create=False):
        name = self.make_key(basename)
        try:
            return self.get_mapped(name)
        except flow.MappedNameError:
            if create:
                return self.add_folder(basename)
            raise KeyError("There is no folder with name %r" % basename)

    def has_mapped_name(self, name):
        if not name.startswith('F_'):
            name = self.make_key(name)
        return super(RenderFolders, self).has_mapped_name(name)

    def get_mapped(self, name):
        if not name.startswith('F_'):
            name = self.make_key(name)
        return super(RenderFolders, self).get_mapped(name)

    def columns(self):
        return ['Layer Name', 'Validated']

    def rows(self):
        rows = []
        vs_system = self.root().project().versioning_system()
        prefix = self.mapped_type().get_layer_folder_prefix_for_layers(self)
        prefix_len = len(prefix)
        for item in self.mapped_items():
            row = {
                'Layer Name': item.path_basename()[prefix_len:],
                'Validated': not vs_system.is_validated(item) and 'X' or '',
            }
            style = {'icon': item.ICON}
            row['_style'] = style
            self._fill_row_style(style, item, row)
            rows.append((item.oid(), row))
        return rows

    def get_all_layers(self):
        return [self.get_mapped(name) for name in self.mapped_names()]

    def object_from_path(self, path):
        for child in self.mapped_items():
            try:
                result = child.object_from_path(path)
            except (AttributeError, TypeError):
                pass
            else:
                if result:
                    return result
        return None

    def default_product(self, direct_path=False):
        """
        :return: [layer_name, first_frame_path, start, end, oid]
        """
        if self.has_mapped_name('Render_RGB'):
            return self.get_mapped('Render_RGB').default_product(direct_path)
        if self.has_mapped_name('Out'):
            return self.get_mapped('Out').default_product(direct_path)
        return self.mapped_items()[0].default_product(direct_path)

    def products(self, direct_path=False, update=False):
        """
        :return: dict of (layer_name, [layer_name, first_frame_path, start, end, oid])
        """
        products = dict()
        for layer in self.mapped_items():
            for key, product in layer.products(direct_path, update).items():
                products[layer.name() + '.' + key] = product
        return products

    def products_names(self):
        """
        :return: dict of (layer_name, [layer_name, first_frame_path, start, end, oid])
        """
        products = []
        for layer in self.mapped_items():
            for key in layer.products().keys():
                products.append(layer.name() + '.' + key)
        return products


class RenderSettings(muster_submit.VrakSettingsGroup):

    cam_names = flow.Param('', muster_submit.CamNamesValue)

    def reset(self):
        super(RenderSettings, self).reset()
        self.cam_names.reset()

    def as_dict(self, namespace=None):
        settings = super(RenderSettings, self).as_dict(namespace)
        settings.update(self._with_namespace(namespace, dict(
            cam_names=self.cam_names.resolved(),
        )))
        return settings


class GoToRenderSettingsAction(flow.Action):

    render = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self.render.submit.oid())


class LightingVersionChoice(muster_submit.SubmitVersion):

    def choices(self):
        from smks_studio.flow.common.file import file_modification_date

        if self._last_update == 0:
            return super(LightingVersionChoice, self).choices()

        result = None
        lighting_scene = self.get_muster_group().get_render_file_object()
        vrak_stage = lighting_scene._shot_task.stage
        file_date_vrak = file_modification_date(vrak_stage.path())

        bake_archive = lighting_scene._shot_task.shot.bake.archive
        file_date_bake = file_modification_date(bake_archive.path())

        file_date = max(file_date_vrak, file_date_bake)
        if file_date > self._last_update:
            self._last_update = 0  # force refresh
            result = super(LightingVersionChoice, self).choices()
            self._last_update = file_date
            return result

        return super(LightingVersionChoice, self).choices()


class RenderSubmitAction(muster_submit.SubmitAction):

    job_settings = flow.Child(muster_submit.JobSettingsGroup)
    render_settings = flow.Child(RenderSettings)

    sequence_settings = flow.Child(muster_submit.SequenceSettingsGroup)
    image_settings = flow.Child(muster_submit.ImageSettingsGroup)

    version = flow.Param(muster_submit.SubmitVersion.DEFAULT, LightingVersionChoice)

    def __init__(self, parent, name):
        super(RenderSubmitAction, self).__init__(parent, name)

    def get_shot(self):
        return self._muster_group.render.shot

    def get_montage(self):
        return self.get_shot().montage

    def reset(self):
        self.job_settings.reset()
        self.render_settings.reset()
        self.sequence_settings.reset()
        self.image_settings.reset()
        self.version.reset()

    def as_dict(self):
        settings = dict(
            version=self.version.resolved()
        )
        settings.update(self.job_settings.as_dict('job'))
        settings.update(self.render_settings.as_dict('render'))
        settings.update(self.sequence_settings.as_dict('sequence'))
        settings.update(self.image_settings.as_dict('image'))
        return settings

    @contextlib.contextmanager
    def configure_draft(self):
        current_job = self.job_settings.values()
        current_seq = self.sequence_settings.values()
        self.sequence_settings.step.set(int(self.sequence_settings.duration() * 0.1))
        self.job_settings.packet_size.set(1)
        error = None
        try:
            yield
        except Exception as e:
            error = e
        finally:
            self.job_settings.set_dict(current_job)
            self.sequence_settings.set_dict(current_seq)
        if error:
            raise error


class LightingMusterSubmit(muster_submit.MusterSubmitGroup):

    render = flow.Parent()

    goto_settings = flow.Child(GoToRenderSettingsAction)
    submit = flow.Child(RenderSubmitAction)

    def get_settings(self):
        return self.submit

    def get_image_settings(self):
        return self.render.shot.sequence.film.get_settings().image

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.cam_names'):
            return '<font color=red>!!! MISSING CAMERA NAME !!!</font><br>(do you even have a CAM in the casting ?!?)<br>'

    def get_setting_names_for_job_row(self):
        return ['version', 'render.vrak_render_eids']

    def get_shot(self):
        return self.render.shot

    def get_render_file_object(self):
        return self.get_shot().lighting.scene

    def get_vrak_object(self):
        return self.get_shot().lighting.stage

    def get_render_folders(self):
        return self.render.layers

    def get_dept(self):
        return 'Lighting'

    def get_default_extension(self):
        return self.get_shot().get_settings().lighting_render.extension.get()

    def get_environment(self, scene_object):
        return scene_object.maya_edit.get_environment()

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            scene_object, vrak_object, render_folders, maya_project_path,
            settings_dict, environment, muster_template_params
    ):
        version = settings_dict['version']
        render_eids = settings_dict['render.vrak_render_eids']
        cam_names = settings_dict['render.cam_names'].split(' ')
        vrak_render_layer = settings_dict['render.vrak_render_layer']
        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        image_extension = settings_dict['sequence.extension']
        image_width = settings_dict['image.width']
        image_height = settings_dict['image.height']
        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']

        template_id = int(environment.muster_template.get_template_id())

        if template_id < 5:  # Mental Ray
            job_ids = muster.submit_mental_ray_job(
                template_id, dept, project_tools_path,
                scene_object, render_folders, version, maya_project_path,
                cam_names=cam_names, render_layers=[vrak_render_layer],
                first=first, last=last, step=step, image_extension=image_extension,
                image_width=image_width, image_height=image_height, environment=environment,
                template_params=muster_template_params, pools=pools, priority=priority,
                packet_size=packet_size, paused=paused
            )
        else:
            job_ids = muster.submit_vray_job(
                template_id, dept, project_tools_path,
                scene_object, vrak_object, render_folders, version, maya_project_path,
                render_eids, cam_names=cam_names, vrak_render_layer=vrak_render_layer,
                first=first, last=last, step=step, image_extension=image_extension,
                image_width=image_width, image_height=image_height, environment=environment,
                template_params=muster_template_params, pools=pools, priority=priority,
                packet_size=packet_size, paused=paused
            )
        return job_ids

    def _sync_from_last_job(self, logger):
        if self.jobs.mapped_names():
            last_job = self.jobs.mapped_items()[-1]
            settings = last_job.settings.get()

            if not settings or 'render.cam_names' not in settings:
                logger('Sync of ', self.oid(), ' failed, cannot find settings')
                return

            cam_names = settings['render.cam_names']
            vrak_render_eids = settings['render.vrak_render_eids']

            extension = settings.get('sequence.extension')
            pools = settings.get('job.pool')
            priority = settings.get('job.priority')
            packet_size = settings.get('job.packet_size')
            paused = settings.get('job.paused')

            self.submit.job_settings.pool.set(pools)
            self.submit.job_settings.priority.set(priority)
            self.submit.job_settings.packet_size.set(packet_size)
            self.submit.job_settings.paused.set(paused)

            self.submit.render_settings.cam_names.set(cam_names)
            self.submit.render_settings.vrak_render_eids.set(vrak_render_eids)
            self.submit.sequence_settings.extension.set(extension)

            logger('Sync', self.oid(), 'done')
