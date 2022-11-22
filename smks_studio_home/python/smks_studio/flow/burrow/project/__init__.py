"""
BurrowProject

.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>

"""

import getpass
import os
import logging
import shutil

from kabaret import flow

from smks_kabaret.flow import SmksMap, SmksObject, SmksAction

from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.common.settings import BaseSettings
from smks_studio.flow.common.settings.image import (
    ImageSettings, ImageExtensionValue, BlenderEngineValue, RenderDeviceValue
)
from smks_studio.flow.common.jobs.batch import Batches

from smks_studio.flow.common.file.maya import MayaBinaryScene
from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.file.blender import BlenderCommonResource, BlenderRenderSet
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.file import Folder, File
from smks_studio.flow.common.action.video import ConversionPresets
from smks_studio.flow.common.file.substance import SubstanceCommonProject
from smks_studio.flow.common.file.json_file import JsonCommonResource, JsonFile
from smks_kabaret.values.choices import SmksChoiceValue

from smks_studio.flow.burrow.project.shot.film import Films

from smks_studio.flow.common.action.edit_action import TextEditorsAction

from .shot import Shots
from .asset import Assets
from .admin import Admin
from .launchers import Launchers


def register_work_files():
    """
    Register default Work Types
    """
    from smks_studio.flow.common.task.product_task import ProductTask
    from ..work_files.blender.lookdev import BlenderLookdevWork
    from ..work_files.maya.setup import MayaSetupWork

    ProductTask.register_work_file_class(MayaSetupWork)
    ProductTask.register_work_file_class(BlenderLookdevWork)


def register_products():
    """
    Register default Product Types
    """
    from smks_studio.flow.common.task.product_task import ProductTask
    from ..products.blender.surfacing import BlenderSurfacing
    from ..products.images import TexturesFolderProduct
    from ..products.maya import MayaProduct
    from ..products.blender import BlenderProduct
    from ..products.images.render import RenderProduct
    from .asset.setup import SetupProduct

    ProductTask.register_product_file_class(BlenderSurfacing)
    ProductTask.register_product_file_class(TexturesFolderProduct)
    ProductTask.register_product_file_class(RenderProduct)
    ProductTask.register_product_file_class(MayaProduct)
    ProductTask.register_product_file_class(SetupProduct)
    ProductTask.register_product_file_class(BlenderProduct)


class ProductsReferences(SmksMap):

    @classmethod
    def mapped_type(cls):
        return SmksObject


class TexturesLib(Folder):
    """
    Textures folders
    # TODO: seems to be an ordinary folder but with the method add_file, we should move this method in Folder and
    # remove this class
    """

    files = flow.HashParam()

    def add_file(self, source_path, subfolder):
        destination_dir = os.path.join(self.path(), subfolder)
        try:
            os.makedirs(destination_dir)
        except OSError:
            pass
        basename = os.path.basename(source_path)
        destination = os.path.join(destination_dir, basename)
        shutil.copyfile(source_path, destination)

        # TODO: seems this line is not really necessary (files attributes is not used
        self.files.set_key(os.path.relpath(destination, self.path()), source_path)
        return destination


class AnimLib(Folder):
    """
    Folder for Studio lib, is this class relevant ? I don't think...
    """
    pass


class Library(SmksObject, FolderMixin):
    ICON = 'folder'
    textures_lib = flow.Child(TexturesLib)
    anim = flow.Child(AnimLib)


class LookdevRenderSet(BlenderScene):
    """
    Render Set which should be integrated to Lookdev Blender scenes
    """

    def path_dirname(self):
        return os.path.join(super(LookdevRenderSet, self).path_dirname(), "lookdev")


class MayaMissingActor(MayaBinaryScene):
    """
    Fake asset to represent assets which are not ready to be used in a shot scene
    """

    def path_dirname(self):
        return os.path.join(super(MayaMissingActor, self).path_dirname(), "actors")


class ProductTypes(flow.values.MultiChoiceValue):
    """
    Choice for available product types
    # TODO: should be in product module ?
    """

    STRICT_CHOICES = False

    def __init__(self, parent, name):
        super(ProductTypes, self).__init__(parent, name)
        self._choices = dict()

    def choices(self):
        from smks_studio.flow.common.task.product_task import ProductTask
        if not self._choices:
            for type in ProductTask.AVAILABLE_PRODUCT_TYPES:
                self._choices[type.type_name()] = type
        return self._choices

    def get_types(self):
        return [self._choices[typename] for typename in self.get()]


class HookEdit(TextEditorsAction):

    def allow_context(self, context):
        return True

    def run(self, button):
        edited_path = self._get_edited_path(button)
        if not os.path.isfile(edited_path):
            try:
                os.makedirs(os.path.dirname(edited_path))
            except OSError:
                pass
            open(edited_path, 'w')
        return super(HookEdit, self).run(button)


class HookScript(File):
    """
    Hook which can be executed in an init process for the chosen product type
    # TODO: should have its own module ?
    # TODO: add an BoolParam to select the version to use
    """

    ICON = 'python'

    product_types = flow.Param([], ProductTypes)
    edit = flow.Child(HookEdit)

    def path_extension(self):
        return 'py'

    def get_product_types(self):
        return self.product_types.get()

    def apply(self, flow_object):
        script_filename = self.get_direct_read_path()
        if not os.path.isfile(script_filename):
            return

        namespace = dict(
            __file__=script_filename,
            flow_object=flow_object,
            project=self.root().project()
        )
        try:
            exec(open(script_filename).read(), namespace, namespace)
        except:
            import traceback
            traceback.print_exc()


class AddHookAction(SmksAction):

    _hooks = flow.Parent()
    hook_name = flow.Param("")

    DEFAULT_MESSAGE = "Add new hook"
    OK = "Add"

    def run(self, button):
        if button is self.CANCEL:
            return
        if not self.hook_name.get():
            return self.set_error_message("Please set a hook name")
        self._hooks.add(self.hook_name.get())
        self._hooks.touch()


class HookScriptsMap(SmksMap, FolderMixin):
    """
    See :class:`HookScript`
    """

    ICON = 'python'

    add_hook = flow.Child(AddHookAction)

    @classmethod
    def mapped_type(cls):
        return HookScript

    def columns(self):
        return ['Name', 'Summary']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Summary'] = item.summary()

    def get_hooks(self, for_product):
        hooks = []
        for hook in self.mapped_items():
            if for_product.type_name() in hook.get_product_types():
                hooks.append(hook)
        return hooks


class RemoveJsonAction(SmksAction):
    _json = flow.Parent()

    def run(self, button):
        if button == self.CANCEL:
            return
        self._json.remove()


class CommonResourceJsonFile(JsonFile):
    _map = flow.Parent()
    remove_action = flow.Child(RemoveJsonAction).ui(hidden=True).ui(label="remove")

    def remove(self):
        self._map.remove(self.name())


class RenderManAovs(CommonResourceJsonFile):
    ICON = "renderman"


class MayaRenderSettings(CommonResourceJsonFile):
    ICON = "maya"


class JsonMap(SmksMap, FolderMixin):

    @classmethod
    def mapped_type(cls):
        return JsonCommonResource

    def columns(self):
        return["Name", "Description"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Description"] = item.get_description() or "No description"


class MayaRenderSettingsMap(JsonMap):
    ICON = "maya"

    @classmethod
    def mapped_type(cls):
        return MayaRenderSettings


class RenderManAovsMap(SmksMap, FolderMixin):
    ICON = "renderman"

    @classmethod
    def mapped_type(cls):
        return RenderManAovs

    def columns(self):
        return["Name", "Description"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Description"] = item.get_description() or "No description"


class AovLibraryDummy(File):
    pass


class RenderSettingsDummy(File):
    pass


class CommonResources(SmksObject, FolderMixin):

    ICON = 'bank'

    with flow.group("Lookdev"):
        lookdev_render_set = flow.Child(BlenderRenderSet)
        lookdev_render_set_character = flow.Child(BlenderRenderSet)
        surfacing_base_file = flow.Child(SubstanceCommonProject)

    with flow.group("Lighting"):
        aov_library = flow.Child(AovLibraryDummy).injectable(False)
        render_settings = flow.Child(RenderSettingsDummy).injectable(False)
        render_layers = flow.Child(JsonCommonResource)

    with flow.group("Actors"):
        maya_missing_actor = flow.Child(MayaMissingActor)

    with flow.group("Scripts"):
        hook_scripts = flow.Child(HookScriptsMap)

    library = flow.Child(Library)

    def _injection_provider(self, slot_name, default_type):
        render_software = self.root().project().settings.rendering.render_software
        class_dict = {
            render_software.BLENDER: {
                "aov_library": BlenderCommonResource,
                "render_settings": JsonCommonResource
            },
            render_software.MAYA: {
                "aov_library": RenderManAovsMap,
                "render_settings": MayaRenderSettingsMap
            }
        }
        software_dict = class_dict[render_software.get()]
        if default_type is AovLibraryDummy:
            return software_dict["aov_library"]
        if default_type is RenderSettingsDummy:
            return software_dict["render_settings"]

    def path_basename(self):
        return super(CommonResources, self).path_basename().upper()

    def publish_all(self, message, also_validate=False):
        from smks_studio.flow.common.file.file import Versionable

        for child in self._relations:
            if not isinstance(child, flow.Child):
                continue
            if issubclass(child.related_type, Versionable):
                file = getattr(self, child.name)
                if not file.is_versioned() or file.can_publish()[0]:
                    file.do_publish(message, also_validate)
                    file.touch()

    def get_anim_bank_folder_path(self, create=True):
        path = self.library.anim.path()
        if create:
            try:
                os.makedirs(path)
            except OSError:
                pass
        return path


class NamingConventionChoices(flow.values.ChoiceValue):

    def choices(self):
        from smks_core import naming_conventions
        conventions = naming_conventions.get_convention_names()

        return conventions


# TODO: move all Settings class to settings module (which already exists and has the few classes)
class GlobalSettings(SmksObject):
    """
    * Shots Start Frame: First frame of all shots, if None (not set), shots starts at the frame defined in montage
    * Bake Start Frame: Start frame of bake, if None (not set), the bake use the shot actual range
    * Simulation Preroll: Frames count for the preroll, if set, the bake will take count the this number of frame before
    the actual start frame.
    * Bake Samples: inter frame value (e.g. 0,5 = bake one more frame between two frame (1 - 1,5 - 2 - 2,5...))
    * Auto validate bake: If set to True/On, the Animation alembic cache will be validate after the bake.
    """
    ICON = "settings"

    naming_convention = flow.Param([], NamingConventionChoices)
    shots_start_frame = flow.Param(None)
    bake_start_frame = flow.Param(None)
    bake_samples = flow.IntParam(1)
    simulation_preroll = flow.IntParam(101)

    def reset(self):
        self.shots_start_frame.set(None)
        self.bake_start_frame.set(None)
        self.simulation_preroll.set(101)

    def as_dict(self):
        ret = dict(
            shots_start_frame=self.shots_start_frame.get(),
            bake_start_frame=self.bake_start_frame.get(),
            simulation_preroll=self.simulation_preroll.get(),
        )
        return ret

    def set_settings(self, settings):
        self.shots_start_frame.set(settings.shots_start_frame.get())
        self.bake_start_frame.set(settings.bake_start_frame.get())
        self.simulation_preroll.set(settings.simulation_preroll.get())


class BlenderRenderingSettings(SmksObject):
    engine = flow.Param(BlenderEngineValue.default_value(), BlenderEngineValue)
    device = flow.Param(RenderDeviceValue.default_value(), RenderDeviceValue)


class RenderSoftwareChoice(SmksChoiceValue):
    MAYA = "Maya"
    BLENDER = "Blender"
    CHOICES = [MAYA, BLENDER]


class RenderEngineChoice(SmksChoiceValue):
    RENDERMAN = "Renderman"
    ARNOLD = "Arnold"
    CHOICES = [RENDERMAN, ARNOLD]


class RenderingSettings(SmksObject):
    ICON = 'settings'
    render_software = flow.Param(RenderSoftwareChoice.MAYA, RenderSoftwareChoice)
    format = flow.Param('exr (multichannel)', ImageExtensionValue)
    maya_engine = flow.Param(RenderEngineChoice.ARNOLD, RenderEngineChoice)
    blender_local = flow.Child(BlenderRenderingSettings).ui(expanded=True)
    blender_farm = flow.Child(BlenderRenderingSettings).ui(expanded=True)

    render_ranch_threshold = flow.IntParam(50)

    def reset(self):
        self.format.set('png')

    def as_dict(self):
        from smks_studio.flow.common.action.environment import Environment
        if os.getenv(Environment.SMKS_RENDER_ENV):
            blender_settings = self.blender_farm
        else:
            blender_settings = self.blender_local
        ret = dict(
            render_engine=blender_settings.engine.get(),
            render_format=self.format.get(),
            render_device=blender_settings.device.get(),
        )
        return ret

    def set_settings(self, lighting_render_settings):
        self.format.set(lighting_render_settings.extension.get())


class CompExtensionValue(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    def choices(self):
        import smks_studio.flow.common.dcc_scripts.nuke.py_render.out_config as out_config
        return [''] + out_config.get_config_names()


class CompositingSettings(SmksObject):
    ICON = 'settings'
    format = flow.Param('', CompExtensionValue)

    def as_dict(self):
        ret = dict(
            format=self.format.get(),
        )
        return ret


class MayaSettings(SmksObject):

    _main_settings = flow.Parent()

    ICON = 'settings'

    def __init__(self, parent, name):
        super(MayaSettings, self).__init__(parent, name)
        self.project_path = self.get_maya_project_path()
        self.user_away_path = self.get_user_away_path()

    def as_dict(self):
        ret = dict(
            maya_project_path=self.project_path,
            user_away_path=self.user_away_path,
            height=self._main_settings.image.height.get(),
            width=self._main_settings.image.width.get(),
            frame_rate=self._main_settings.image.frame_rate.get()
        )
        return ret

    def get_maya_project_path(self):
        return os.path.join(self.root().project().get_away_path(), 'MayaProjects').replace('\\', '/')

    def get_user_away_path(self):
        return os.path.join(self.root().project().get_away_path(), 'Users', os.environ['USERNAME'])

    def set_settings(self, settings):
        pass


class BurrowImageSettings(ImageSettings):
    pass


class Settings(BaseSettings):

    image = flow.Child(BurrowImageSettings)
    maya = flow.Child(MayaSettings).ui(hidden=True)
    global_settings = flow.Child(GlobalSettings).ui(label="Global")
    rendering = flow.Child(RenderingSettings)
    compositing = flow.Child(CompositingSettings)

    def set_settings(self, settings):
        super(Settings, self).set_settings(settings)
        self.global_settings.set_settings(settings.global_settings)
        self.rendering.set_settings(settings.rendering)
        self.compositing.set_settings(settings.compositing)

    def as_dict(self):
        result_dict = super(Settings, self).as_dict()
        result_dict.update(self.global_settings.as_dict())
        result_dict.update(self.rendering.as_dict())
        result_dict.update(self.compositing.as_dict())
        return result_dict

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)

    def get_lighting_task_type(self):
        from smks_studio.flow.burrow.project.shot.lighting import BlenderLightingTask, MayaLightingTask
        render_software = self.rendering.render_software.get()
        if render_software == self.rendering.render_software.MAYA:
            return MayaLightingTask
        else:
            return BlenderLightingTask

    def get_lookdev_task_type(self):
        from smks_studio.flow.burrow.project.asset.lookdev import BlenderLookdevTask, MayaLookdevTask
        render_software = self.rendering.render_software.get()
        if render_software == self.rendering.render_software.MAYA:
            return MayaLookdevTask
        else:
            return BlenderLookdevTask


class BurrowProject(SmksProject):
    """
    Burrow home page, like Organ, it is mainly a list of assets and films with some settings.

    To initialize it, please refer to this page
    https://www.notion.so/supamonks/Burrow-2231f19a01604014bf07dca45588d433
    """
    open = flow.Child(Launchers).ui(hidden=True)

    products = flow.Child(ProductsReferences).ui(hidden=True)
    assets = flow.Child(Assets).ui(expanded=True, show_filter=True, columns_width=(25, 8, 8, 15, 15, 8),
                                   default_height=250, auto_fit=False)

    films = flow.Child(Films).ui(expanded=True, show_filter=True)
    common_resources = flow.Child(CommonResources)  # type: CommonResources

    with flow.group('Tech'):
        batches = flow.Child(Batches)  # type: Batches
        conversion_presets = flow.Child(ConversionPresets)  # type: ConversionPresets
        settings = flow.Child(Settings)  # type: Settings
        admin = flow.Child(Admin)  # type: Admin

    def __init__(self, parent, name):
        super(BurrowProject, self).__init__(parent, name)
        self._prod_tracker_attempt = 0
        try:
            # The ProjectRoot (self.root()) is the first thing initialized when opening a project
            # This is the one which instantiate the BurrowProject and at this point
            # it has not the _project attribute yet. So we manually define this attribute to get
            # the update_current_user_tasks working (it need a well-initialized root).
            if not self.root().project():
                self.root()._set_project(self)
        except AttributeError:  # TODO: is this try/except necessary ?
            import traceback
            self.logger.debug(traceback.format_exc())
        else:
            self.update_current_user_tasks()

        register_work_files()
        register_products()

    def get_default_bank(self):
        return self.common_resources

    def get_default_settings(self):
        return self.settings

    def get_user_away_path(self):
        return os.path.join(self.path(), 'Users', getpass.getuser())

    def get_settings(self):
        return self.settings

    def get_launcher_actions_oid(self):
        return self.open.oid()

    def production_tracker_client(self, auto_connect=True):
        """
        return the object which manage the interaction with the production tracker

        :param auto_connect: connect with the production tracker if not connected yet
        :rtype: smks_studio.flow.common.prod_trackers.ProdTrackerClient
        """
        production_tracker = self.admin.production_tracker.system
        if production_tracker.get() == production_tracker.AQUARIUM:
            # Aquarium isn't implemented yet
            client = self.admin.production_tracker.aquarium
            if self._prod_tracker_attempt < 2:
                logging.getLogger('kabaret.smks_studio').error("Production tracker Aquarium is not implemented yet.")
                self._prod_tracker_attempt += 1
            return client
        else:
            client = self.admin.production_tracker.kitsu

        if self._prod_tracker_attempt < 1 and auto_connect and not client.is_connected():
            try:
                client.connect()
            except Exception:
                self._prod_tracker_attempt += 1
                logging.getLogger('kabaret.smks_studio').error("Cannot connect Prod Tracker Client")
            else:
                statuses = self.admin.task_statuses
                relations = statuses._mng.relations()
                for param in relations:
                    if isinstance(param, flow.Param):
                        value = getattr(statuses, param.name)
                        client.ensure_status_exists(value.get())
        return client

    def dispatcher(self):
        """
        return the object which manage the interaction with the dispatcher
        :rtype: smks_studio.flow.common.dispatcher.Dispatcher
        """
        dispatcher = self.admin.dispatcher.system
        if dispatcher.get() == dispatcher.MUSTER:
            client = self.admin.dispatcher.muster
        else:
            client = self.admin.dispatcher.deadline
        return client

    def init_folders(self, progress_visitor=None):
        super(BurrowProject, self).init_folders()
        self.common_resources.publish_all("Initialize Project", True)
    
    def update_current_user_tasks(self):
        return
        # TODO: TOO LONG
        client = self.production_tracker_client()
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            pass
        else:
            user = self.get_user(current_user["name"])
            existing = user.assigned_tasks.mapped_items()
            existing = dict((item._prod_tracker_id.get(), item) for item in existing)
            for task_id, task in client.get_current_user_tasks().items():
                task_object = None
                if task_id in existing:
                    del existing[task_id]
                if task['is_from_shot']:
                    try:
                        task_object = self.shots.get_mapped(task['parent_name'].lower())
                    except flow.MappedNameError:
                        pass
                else:
                    try:
                        task_object = self.assets.get_mapped(task['parent_name'])
                    except flow.MappedNameError:
                        pass
                if task_object:
                    try:
                        task_object = task_object.get_task(task['name'])
                    except Exception as e:
                        logging.getLogger('kabaret.smks_studio.prod_tracker').debug(str(e))
                    else:
                        task_object.assigned.assign(user)
                        task_object.status.set(task['status'])
            for prod_id, task in existing.items():
                task.assigned.reset()

    def versioning_system(self):
        """
        return the object which manage the interaction with the versioning system

        :rtype: smks_studio.flow.common.file.versioning.VersioningSystem
        """
        system_choice = self.admin.versioning_system.system
        if system_choice.get() == system_choice.VERSA:
            return self.admin.versioning_system.versa_system
        return self.admin.versioning_system.reversion_system

    def get_work_path(self):
        return self.path_dirname()

    def get_assets_path(self):
        return self.assets.path()

    def get_shots_path(self):
        return self.shots.path()
