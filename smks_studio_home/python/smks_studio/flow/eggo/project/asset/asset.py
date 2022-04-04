"""
The Asset Module list all steps for asset creation
"""
import os
from collections import OrderedDict

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksAction, SmksDynamicMap

# smks_studio.flow imports
from smks_studio.flow.common.file.versioning import PublishFilesAction
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.file.cloning import CloneAction
from smks_studio.flow.eggo.task import Task

from .mod import Mod
from .setup import Setup
from .for_anim import ForAnim
from .anim import Anim
from .surfacing import Surfacing
from .outputs import Outputs


class RemoveAssetAction(SmksAction):
    ICON = 'delete'

    SHOW_IN_PARENT_INLINE = False  # to avoid it on the "Go back to Asset" buttons...

    _asset = flow.Parent()
    _assets = flow.Parent(2)

    asset_name = flow.Param()

    def get_buttons(self):
        self.message.set('')
        self.asset_name.set('')
        return ['Remove this Asset']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != 'Remove this Asset':
            return
        if self.asset_name.get() != self._asset.name():
            self.message.set('Sorry, wrong password.')
            return

        self.message.set('Removing Asset.')
        asset_name = self._asset.name()
        self._assets.remove(asset_name)
        return


class AssetSourcesFolder(Browser):
    asset = flow.Parent()

    def get_root_path(self):
        return self.asset.path() + '/' + self.name()


class PublishAllAction(PublishFilesAction):
    _asset = flow.Parent()

    def files(self):
        asset = self._asset
        return [
            asset.tasks.get_task_of_type(Mod).ztl_files,
            asset.tasks.get_task_of_type(Mod).fbx_files,
            asset.tasks.get_task_of_type(Mod).scene,
            asset.tasks.get_task_of_type(Setup).scene,
            asset.tasks.get_task_of_type(ForAnim).scene,
            asset.tasks.get_task_of_type(Anim).scene,
            asset.tasks.get_task_of_type(Outputs).fbx,
        ]


class GrabAction(CloneAction):
    _asset = flow.Parent()
    from_asset = flow.Connection()
    with_cases = flow.Param(True).ui(editor='bool')
    with_maps = flow.Param(True).ui(editor='bool')

    def files(self, asset):
        sources = [
            asset.mod.scene,
            asset.setup.scene,
            asset.fx_setup.hair.scene,
            asset.fx_setup.facial.scene,
            asset.fx_setup.cfx_setup.scene,
            asset.shad_render.stage,
            asset.shad_render.vsl,
            asset.shad_anim.for_anim_scene,
            asset.shad_anim.static_cache,
        ]
        return sources

    def sources(self):
        from_asset = self.from_asset.get()
        sources = self.files(from_asset)
        if self.with_cases.get():
            cases = [from_asset.shad_render.goto_work_case.get_existing_case(),
                     from_asset.shad_render.goto_use_case.get_existing_case()]
            for case in cases:
                if case:
                    case.grab_from_shot.from_shot.set(case)
                    sources = sources + [case.lighting.stage, case.lighting.scene]
        return sources

    def destinations(self):
        to_asset = self._asset

        destinations = self.files(to_asset)
        if self.with_cases.get():
            for case in self.ensure_cases_exists():
                if case:
                    destinations = destinations + [case.lighting.stage, case.lighting.scene]
        return destinations

    def replacements(self):
        """
        :return: list of tuple (original_text, replacing_text) which define which replacements should be processed
        """
        from_asset = self.from_asset.get()
        # \\\\\\\\ = \\\\ as regex string then = \\ when interpreted in regex
        replacements = [(from_asset.path_dirname().replace('\\', '(\\\\\\\\|/)'),
                         self._asset.path_dirname().replace('\\', '/')),
                        ("(?<![a-zA-Z])" + from_asset.name() + "(?![a-zA-Z])", self._asset.name())]

        if self.with_cases.get():
            dst_cases = self.ensure_cases_exists()
            src_cases = [from_asset.shad_render.goto_work_case.get_existing_case(),
                         from_asset.shad_render.goto_use_case.get_existing_case()]
            for i, dst_case in enumerate(dst_cases):
                src_case = src_cases[i]
                if src_case and dst_case:
                    replacements.insert(0, (src_case.lighting.path().replace('\\', '(\\\\\\\\|/)'),
                                            dst_case.lighting.path().replace('\\', '/'),))

        if self.from_asset.get().root().project() != self._asset.root().project():
            replacements.append(("(?<![a-zA-Z])" + from_asset.root().project().name() + "(?![a-zA-Z])",
                                 self._asset.root().project().name()))
        return replacements

    def paths(self):
        import re
        paths = super(GrabAction, self).paths()

        if self.with_maps.get():
            from_asset = self.from_asset.get()
            to_asset = self._asset

            source_name = from_asset.name()
            dst_name = to_asset.name()
            replacer = re.compile(re.escape(source_name), re.IGNORECASE)

            src_maps_path = from_asset.shad_render.maps.rvs_path()
            dst_maps_path = to_asset.shad_render.maps.rvs_path()
            for root, dirs, files in os.walk(src_maps_path):
                for file in files:
                    basename = os.path.basename(file)
                    if 'autosave' in basename:
                        continue
                    if basename.startswith('.'):
                        continue
                    if os.path.splitext(basename)[-1] in ('.db',):
                        continue
                    dirname = os.path.basename(os.path.dirname(file))
                    if 'WIP' in dirname:
                        continue
                    if dirname.startswith('.'):
                        continue
                    file_path = os.path.join(root, file)
                    rel_path = replacer.sub(dst_name, os.path.relpath(file_path, src_maps_path))
                    paths.append((file_path, os.path.join(dst_maps_path, rel_path)))
        return paths

    def ensure_cases_exists(self):
        from_asset = self.from_asset.get()
        to_asset = self._asset

        cases = [(from_asset.shad_render.goto_work_case, to_asset.shad_render.goto_work_case),
                 (from_asset.shad_render.goto_use_case, to_asset.shad_render.goto_use_case)]
        d_cases = []
        for s_case, d_case in cases:
            if s_case.get_existing_case():
                d_cases.append(d_case.create_case())
        return d_cases

    def run(self, button):
        if button != self.CANCEL:
            if not self.from_asset.get():
                self.status.set("Status:\n" +
                                "<font color='orange'>Please set an asset from which we should grab</font>")
                return self.get_result(close=False)
        return super(GrabAction, self).run(button)


class AssetCategoryChoice(flow.values.ChoiceValue):
    """
    For EGGO assets we need to select a category between : Eggo, Enemy, Boss, Item and Level_*
    """

    _parent = flow.Parent()

    CHOICES = []

    def asset_type(self):
        print(type(self._parent))
        return type(self._parent).__name__.rsplit('.', 1)[-1]

    def choices(self):
        type = self.asset_type()
        if type == 'Char':
            choices = ['Eggo', 'Enemy', 'Boss']
        elif type == 'Env':
            choices = ['Generic', 'Level_1', 'Level_2', 'Level_3', 'Level_4', 'Level_5']
        elif type == 'Prop':
            choices = ['Generic', 'Level_1', 'Level_2', 'Level_3', 'Level_4', 'Level_5']
        elif type == 'Item':
            choices = ['Generic']
        else:
            choices = []
        return choices


class AssetTasks(SmksDynamicMap, FolderMixin):
    """
    Tasks map with inline display
    """
    _tasks_group = flow.Parent(2)
    _asset = flow.Parent()

    with flow.group("filter"):  # TODO: check if needed and if it is, take it there
        '''toggle_show_done = flow.Child(ToggleShowDoneAction)  # type: ToggleShowDoneAction
        toggle_show_assigned = flow.Child(ToggleShowAssignedAction)  # type: ToggleShowAssignedAction
        toggle_show_omit = flow.Child(ToggleShowOmitAction)  # type: ToggleShowOmitAction'''

    def __init__(self, parent, name):
        super(AssetTasks, self).__init__(parent, name)
        self._show_done = False
        self._show_assigned = False
        self._show_omit = False

        self.tasks_type = self._asset.get_tasks_types()

    @classmethod
    def mapped_type(cls):
        return Task

    def mapped_names(self, page_num=0, page_size=None):
        return self.tasks_type.keys()

    def get_task_of_type(self, task_type, create=False, strict=False):
        """
        :param type task_type:
        :param bool create: create a task of this type if not exists
        :param bool strict: if True, find exactly this type and not a subclass
        :rtype: smks_studio.flow.common.task.product_task.ProductTask
        """
        for name in self.mapped_names():
            item = self.get_mapped(name)
            if not strict and isinstance(item, task_type):
                return item
            elif type(item) is task_type:
                return item
        if create:
            if self.has_mapped_name(task_type.TYPENAME):
                self.change_type(task_type.TYPENAME, task_type)
                return self.get_mapped(task_type.TYPENAME)
            return self.add(task_type.TYPENAME, task_type)
        return None

    def path_basename(self):
        return super(AssetTasks, self).path_basename().upper()

    def _get_mapped_item_type(self, mapped_name):
        """
        Returns the type of the given mapped item.
        NB: The GUI assumes that the returned type is a subclass
        of mapped_type().

        """
        return self.tasks_type[mapped_name]

    def _filter_item(self, item_name, filters, extra_filters):
        if item_name.lower() == 'asset_status':
            return None
        item = super(AssetTasks, self)._filter_item(item_name, filters, extra_filters)
        if item:
            if not self._show_done and item.status.get() == 'DONE':
                return None
        return item

    def columns(self):
        return ["Title"]

    def path(self):
        return self.path_dirname()

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.name()
        ))

    def _fill_row_style(self, style, task, row):
        style['icon'] = task.get_icon_ref()

    def add_task(self, task_name, task_type):
        if self.has_mapped_name(task_name):
            return
        else:
            self.add(task_name, task_type)
        self.touch()


class SendToUnityAction(SmksAction):
    ICON = 'unity'

    _asset = flow.Parent()

    CANCEL, OK = 'Cancel', 'Send'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Do you want to send %s to Unity ?" % self._asset.name())
        return [self.CANCEL, self.OK]

    def run(self, button):
        from smks_studio.flow.eggo.project.asset.unity import send_to_unity

        if button is self.CANCEL:
            return

        unity_project_path = self._asset.project.admin.project_settings.unity_project.get()
        send_to_unity(self._asset, unity_project_path)


class Asset(SmksObject, FolderMixin):
    """
    Asset Object
    """

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/assets"

    ICON = 'asset'

    project = flow.Parent(2)

    comment = flow.Param('')
    category = flow.Param('', AssetCategoryChoice)

    tasks = flow.Child(AssetTasks).ui(inline_view=True, default_height=130, expanded=True)
    send_to_unity = flow.Child(SendToUnityAction)  # type: SendToUnityAction

    grab_from_asset = flow.Child(GrabAction).ui(hidden=True)
    publish_all = flow.Child(PublishAllAction).ui(hidden=True)
    remove_asset = flow.Child(RemoveAssetAction).ui(hidden=True)

    asset_config = flow.Child(flow.Object).ui(hidden=True)  # overriden

    def compute_child_value(self, child_value):
        return super(Asset, self).compute_child_value(child_value)

    def _get_thumbnail_path(self):
        return os.path.join(self.path(), 'thumbnails', self.name() + '_thumbnail.png')

    def asset_type_name(self):
        return self.__class__.__name__.upper()

    def path_dirname(self):
        dirname = super(Asset, self).path_dirname()
        return os.path.join(dirname, self.asset_type_name() + 'S')

    def get_for_anim_path(self):
        return self.tasks.get_task_of_type(ForAnim).scene.get_valid_filename()

    def _sync_with_disk(self, logger):
        logger('   Synced', self.oid())

    def get_extra_files(self, department=None):
        result = self.extras.mapped_items()
        if department:
            result = [extra for extra in result if department in extra.departments.get()]
        return [extra.path() for extra in result]

    def unit_test(self):
        self.tasks.get_task_of_type(Mod).unit_test()
        print(self.name())

    def get_tasks_types(self):
        tasks = OrderedDict([
            ("Modeling", Mod),
            ("Setup", Setup),
            ("Surfacing", Surfacing),
            ("Outputs", Outputs)
        ])

        return tasks


class AssetConfig(SmksObject):
    ICON = 'settings'

    asset = flow.Parent()
    sum_up = flow.Computed(cached=False).ui(editor='label', label='')

    # TODO: remove hair things
    has_hair = flow.Param(False).ui(editor='bool')
    has_cfx = flow.Param(False).ui(editor='bool')

    hair_set_name = flow.Computed().ui(hidden=True)
    scalp_set_name = flow.Computed().ui(hidden=True)

    def compute_child_value(self, child_value):
        if child_value == self.hair_set_name:
            self.hair_set_name.set(
                '%s_HAIR' % (self.asset.name(),)
            )
        elif child_value == self.scalp_set_name:
            self.scalp_set_name.set(
                '%s_SCALP' % (self.asset.name(),)
            )
        elif child_value is self.sum_up:
            self.sum_up.set("<h3>Set names:</h3><ul>"
                            "<li>Hair:\t<b>%s</b></li>"
                            "<li>Scalp:\t<b>%s</b></li>")
        else:
            return super(AssetConfig, self).compute_child_value(child_value)

    def get_render_camera_name(self):
        return None


class BakableAssetConfig(AssetConfig):

    is_static = flow.BoolParam(False).ui(label='Static', tooltip='If checked the asset will be baked in one frame')
    use_shading_scene = flow.BoolParam(False).ui(tooltip='If checked the asset will import shading scene in lighting')


class CharAssetConfig(BakableAssetConfig):
    has_cfx = flow.Param(True).ui(editor='bool').ui(editable=True)


class SetAssetConfig(BakableAssetConfig):
    is_static = flow.BoolParam(True).ui(**BakableAssetConfig.is_static.get_ui())


class Char(Asset):
    asset_config = flow.Child(CharAssetConfig)  # type: CharAssetConfig

    def get_tasks_types(self):
        tasks = OrderedDict([
            ("Modeling", Mod),
            ("Setup", Setup),
            ("ForAnim", ForAnim),
            ("Anim", Anim),
            ("Surfacing", Surfacing),
            ("Outputs", Outputs)
        ])

        return tasks


class Prop(Asset):
    asset_config = flow.Child(BakableAssetConfig)  # type: BakableAssetConfig


class Env(Asset):
    asset_config = flow.Child(SetAssetConfig)  # type: SetAssetConfig


class Item(Asset):
    asset_config = flow.Child(BakableAssetConfig)  # type: BakableAssetConfig


class NoHairAssetConfig(AssetConfig):
    has_hair = flow.Param(False).ui(editor='bool').ui(editable=False)
    has_cfx = flow.Param(False).ui(editor='bool').ui(editable=False)
