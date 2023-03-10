"""
BurrowProject

.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>

"""

import getpass
import logging
import os
import shutil

from kabaret import flow

from smks_kabaret.flow import SmksMap, SmksObject, SmksAction
from smks_studio.flow.burrow.project.settings import Settings
from smks_studio.flow.burrow.project.shot.film import Films
from smks_studio.flow.common.file.blender import BlenderCommonResource, BlenderRenderSet
from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.file.file import Folder, File
from smks_studio.flow.common.action.video import ConversionPresets
from smks_studio.flow.common.file.json_file import JsonCommonResource, JsonFile
from smks_studio.flow.burrow.project.shot.film import Films
from smks_studio.flow.common.action.edit_action import TextEditorsAction
from .shot import Shots
from .asset import Assets
from smks_studio.flow.common.file.json_file import JsonCommonResource
from smks_studio.flow.common.file.maya import MayaBinaryScene
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.substance import SubstanceCommonProject
from smks_studio.flow.common.jobs.batch import Batches
from smks_studio.flow.common.project import SmksProject
from .admin import Admin
from .asset import Assets
from .launchers import Launchers
from smks_studio.flow.burrow.project.shot.edit import Edit


def register_work_files():
    """
    Register default Work Types
    """
    from smks_studio.flow.common.task.product_task import ProductTask
    from ..work_files.blender.shading import BlenderShadingWork
    from ..work_files.maya.rig import MayaRigWork

    ProductTask.register_work_file_class(MayaRigWork)
    ProductTask.register_work_file_class(BlenderShadingWork)


def register_products():
    """
    Register default Product Types
    """
    from smks_studio.flow.common.task.product_task import ProductTask
    from ..products.blender.texturing import BlenderTexturing
    from ..products.images import TexturesFolderProduct
    from ..products.maya import MayaProduct
    from ..products.blender import BlenderProduct
    from ..products.images.render import RenderProduct
    from .asset.rig import MayaAnimActor

    ProductTask.register_product_file_class(BlenderTexturing)
    ProductTask.register_product_file_class(TexturesFolderProduct)
    ProductTask.register_product_file_class(RenderProduct)
    ProductTask.register_product_file_class(MayaProduct)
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


class ShadingRenderSet(BlenderScene):
    """
    Render Set which should be integrated to Shading Blender scenes
    """

    def path_dirname(self):
        return os.path.join(super(ShadingRenderSet, self).path_dirname(), "shading")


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


class MayaAov(CommonResourceJsonFile):
    ICON = "maya"
    aov_list = flow.Parent()  # type: MayaAovsMap
    is_default = flow.BoolParam().watched()

    def child_value_changed(self, child_value):
        if child_value.get() is True:
            self.aov_list.mapped_items()
            for i in self.aov_list.mapped_items():
                if i is not self:
                    i.is_default.set(False)


class MayaRenderSettings(CommonResourceJsonFile):
    ICON = "maya"
    aov_list = flow.Parent()  # type: MayaAovsMap
    is_default = flow.BoolParam().watched()

    def child_value_changed(self, child_value):
        if child_value.get() is True:
            self.aov_list.mapped_items()
            for i in self.aov_list.mapped_items():
                if i is not self:
                    i.is_default.set(False)


class JsonMap(SmksMap, FolderMixin):

    @classmethod
    def mapped_type(cls):
        return JsonCommonResource

    def columns(self):
        return["Name", "Description", "Default"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Description"] = item.get_description() or "No description"
        row["Default"] = ""

    # FIXME: 'Check' icon doesn't appears in the GUI
    def _fill_row_style(self, style, item, row):
        if item.is_default.get():
            style["Default_icon"] = ("icons.flow", "check")


class MayaRenderSettingsMap(JsonMap):
    ICON = "maya"

    @classmethod
    def mapped_type(cls):
        return MayaRenderSettings

    def get_default(self):
        for i in self.mapped_items():
            if i.is_default.get():
                return i
        return None


class DropMayaAov(flow.ConnectAction):
    _aovs_map = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, MayaAov) and not o.oid().startswith(self._aovs_map.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return "Add {}".format(', '.join(labels))

    def run(self, objects, urls):
        for o in objects:
            if not o.oid().startswith(self._aovs_map.oid()):
                new_aov = self._aovs_map.add(o.name())
                new_aov.add_to_versioning()
                shutil.copyfile(o.get_direct_read_path(), new_aov.get_direct_write_path())
                new_aov.do_publish("", True)
        self._aovs_map.touch()


class MayaAovsMap(SmksMap, FolderMixin):
    ICON = "maya"

    _drop_aov = flow.Child(DropMayaAov)

    @classmethod
    def mapped_type(cls):
        return MayaAov

    def columns(self):
        return["Name", "Description", "Default"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Description"] = item.get_description() or "No description"
        row["Default"] = ""

    def _fill_row_style(self, style, item: MayaAov, row):
        if item.is_default.get():
            style['Default_icon'] = ('icons.flow', 'check')

    def get_default(self):
        for i in self.mapped_items():
            if i.is_default.get():
                return i
        return None


class AovLibraryDummy(SmksObject):
    pass


class RenderSettingsDummy(SmksObject):
    pass


class CommonResources(SmksObject, FolderMixin):
    ICON = 'bank'

    with flow.group("Shading"):
        shading_render_set = flow.Child(BlenderRenderSet)
        shading_render_set_character = flow.Child(BlenderRenderSet)
        texturing_base_file = flow.Child(SubstanceCommonProject)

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
                "aov_library": MayaAovsMap,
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


class BurrowProject(SmksProject):
    """
    Burrow home page, like Organ, it is mainly a list of assets and films with some settings.

    To initialize it, please refer to this page
    https://www.notion.so/supamonks/Burrow-2231f19a01604014bf07dca45588d433
    """
    open = flow.Child(Launchers).ui(hidden=True)

    products = flow.Child(ProductsReferences).ui(hidden=True)
    assets = flow.Child(Assets).ui(expanded=True, show_filter=True, columns_width=(25, 8, 8, 15, 15, 8),
                                   default_height=250, auto_fit=False)  # type: Assets

    films = flow.Child(Films).ui(expanded=True, show_filter=True)  # type: Films
    common_resources = flow.Child(CommonResources)  # type: CommonResources

    with flow.group('Tech'):
        batches = flow.Child(Batches)  # type: Batches
        conversion_presets = flow.Child(ConversionPresets)  # type: ConversionPresets
        settings = flow.Child(Settings).ui(label="Movie Settings")  # type: Settings
        admin = flow.Child(Admin) .ui(label="Project Administration") # type: Admin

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

    def initialize_project(self, progress_visitor=None):
        self.admin.versioning_system.system.set("Versa")
        self.admin.versioning_system.versa_system.initialize()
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
