import os

from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction
from smks_studio.flow.organ.utils.flow_utils import ActionMirror

from smks_studio.flow.organ.project.film.blast import PlayBlastGroup
from smks_studio.flow.organ.action.edit_action import ExploreEditAction
from smks_studio.flow.organ.action.maya_client_actions import MayaContext, SupaSaveClientAction
from smks_studio.flow.organ.file.browsing.browser import PDPlayer, VLC, MrViewerBABs

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.project.film.casting import FXCasting
from .cfx_scene import ForCFXScene, CFXScene, InitCFXSCeneGroup, InitForCFXSceneGroup
from .cfx_export import CFXExportCache, ExportCFXGroup, CFX_EXPORT_SET

from smks_studio.flow.organ.project.film.anim import ShowPlayBlastManager
from .fx_task import FXTask


class OnValidateCfxSceneParams(SmksObject):

    ICON = 'rvs_valid'
    export_cfx = flow.Param(True).ui(editor='bool')
    update_shot_cook = flow.Param(False).ui(editor='bool')


class InitCFXAction(SmksAction):

    ICON = 'init-file'

    _cfx = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self._cfx.cfx.exists.get():
            self.message.set("You're about to <font color='white'><b>reset</b></font> CFX scene")
        else:
            self.message.set("You're about to initialize CFX scene")
        return super(InitCFXAction, self).get_buttons()

    def run(self, button):
        if button == 'Cancel':
            return
        self._cfx.init_for_cfx.submit.run_without_confirm(also_init_cfx=True)


class UpdateCFXAction(SmksAction):
    ICON = 'init-file'

    _cfx = flow.Parent()

    def allow_context(self, context):
        return self._cfx.for_cfx.exists.get()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You're about to update CFX scene")
        return super(UpdateCFXAction, self).get_buttons()

    def run(self, button):
        if button == 'Cancel':
            return
        self._cfx.init_for_cfx.submit.run_without_confirm()


class UpdateCFXCacheAction(SmksAction):
    ICON = 'alembic'

    _cfx = flow.Parent()

    def allow_context(self, context):
        return self._cfx.cfx.exists.get()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You're about to update Alembic cache from CFX")
        return super(UpdateCFXCacheAction, self).get_buttons()

    def run(self, button):
        if button == 'Cancel':
            return
        self._cfx.export_cfx.submit.run_without_confirm()


class GoToLastInitJobAction(flow.Action):

    _cfx = flow.Parent()

    def allow_context(self, context):
        return len(self._cfx.init_for_cfx.jobs.mapped_names()) >= 1

    def needs_dialog(self):
        return False

    def run(self, button):
        jobs = self._cfx.init_for_cfx.jobs
        last_for_cfx_jobs = jobs.get_mapped(jobs.mapped_names()[-1])
        jobs = self._cfx.init_cfx.jobs
        if jobs.mapped_names():
            last_scene_job = jobs.get_mapped(jobs.mapped_names()[-1])
            if last_scene_job.timestamp.get() > last_for_cfx_jobs.timestamp.get():
                return self.get_result(goto=last_scene_job.oid())
        return self.get_result(goto=last_for_cfx_jobs.oid())


class GoToLastExportJobAction(flow.Action):

    _cfx = flow.Parent()

    def allow_context(self, context):
        return len(self._cfx.export_cfx.jobs.mapped_names())

    def needs_dialog(self):
        return False

    def run(self, button):
        jobs = self._cfx.export_cfx.jobs
        return self.get_result(goto=jobs.get_mapped(jobs.mapped_names()[-1]).oid())


class CreateCFXExportSetAction(SmksAction):

    def get_buttons(self):
        self.message.set('This will create a %r selection set if needed.' % CFX_EXPORT_SET)
        return ['Go']

    def run(self, button):
        import smks_studio.flow.organ.organ_procs.assets as maya_module

        maya_module.add_selection_to_set(CFX_EXPORT_SET)
        return self.get_result(close=True)


class ShowCFXPlayBlastManager(ShowPlayBlastManager):
    _task = flow.Parent(2)

    def get_scene(self):
        return self._task.cfx

    def compute_child_value(self, child_value):
        if child_value == self.montage_range:
            self.montage_range.set(self._anim.get_montage().get_range_with_preroll())
        else:
            super(ShowPlayBlastManager, self).compute_child_value(child_value)


class ApplyCastingAction(SmksAction):

    ICON = 'casting'
    _cfx_group = flow.Parent(2)

    status = flow.Param('_').ui(editable=False)

    def __init__(self, parent, name):
        super(ApplyCastingAction, self).__init__(parent, name)
        self._logs = []

    def get_buttons(self):
        self._logs = []
        self.message.set('Will add the missing reference to assets in casting.')
        return ['Run', 'Close']

    def _log(self, txt):
        self._logs.append(txt)

    def step(self, txt):
        self._logs.append('# ' + txt)
        self.status.set('WIP: ' + txt)

    def fail(self, txt):
        self._logs.append('# ' + txt)
        self.status.set('RTK: ' + txt)

    def success(self):
        self._logs.append('#> Success !')
        self.status.set('DONE: Success')

    def apply_casting(self):
        import maya.cmds as cmds
        import smks_studio.flow.organ.organ_procs.assets as assets_module
        from .cfx_scene import FOR_CFX_NAMESPACE, CFX_SETUP_PREFIX, SKIP_AUTO_BS_SET

        errors = []

        visited = set()
        job = None

        cmds.delete(cmds.ls("SmksCFX_*", type='blendShape'))
        for item in self._cfx_group.casting.mapped_items():
            if not item.get_usable():
                continue
            bank_name, asset_type, asset_name, \
            ref_index, ref_namespace, for_anim = item.get_anim_casting_infos()
            for_cfx_corresponding = assets_module.ls(FOR_CFX_NAMESPACE + ':*%s*' % asset_name)

            if not for_cfx_corresponding and not job:
                job = self._cfx_group.init_for_cfx.submit.run_without_confirm(also_init_cfx=False)
                assets_module.reload_reference(self._cfx_group.for_cfx.path(), FOR_CFX_NAMESPACE)
                if job:
                    job.wait()
            path = item.asset.get().fx_setup.cfx_setup.scene.get_valid_filename()
            if os.path.isfile(path):
                try:
                    namespace = CFX_SETUP_PREFIX+ref_namespace
                    new_nodes = cmds.listRelatives(assets_module.ensure_is_casted(
                        bank_name, asset_type, asset_name, ref_index,
                        namespace, path, messager=self._log, namespaced_group=True
                    ), allDescendents=True) or []

                    nodes_to_export = set(assets_module.list_set_content(namespace+':'+SKIP_AUTO_BS_SET) or [])
                    assets_module.set_smks_attribute(new_nodes, '', self._log)
                    print(new_nodes, nodes_to_export, list(set(new_nodes) - nodes_to_export))
                    assets_module.set_smks_attribute(list(set(new_nodes) - nodes_to_export), ref_namespace, self._log)
                    assets_module.process_replacement_by_attr('', namespace+':mod',
                                                              False, visited, True, False,
                                                              self._log, 'SmksCFX')
                    assets_module.set_smks_attribute(list(nodes_to_export), ref_namespace, self._log)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    errors.append('Error Checking Asset ref: %s' % e)

            if errors:
                self.fail('\n' + '\n'.join(errors))
            else:
                self.success()

        log = '\n'.join([str(log) for log in self._logs])
        self.message.set(log)
        print(log)
        self.touch()
        self._logs = []

    def run(self, button):
        if button == 'Close':
            return self.get_result(close=True)

        if button == 'Run':
            self.status.set('WIP')
            self.apply_casting()
            return self.get_result(close=False)


class CFXSupaSaveClientAction(SupaSaveClientAction):

    def _get_publish_action(self):
        return self._task.cfx.publish


class CFXSceneTools(MayaContext):
    playblast_manager = flow.Child(ShowCFXPlayBlastManager).ui(label='PlayBlast Manager')
    apply_casting = flow.Child(ApplyCastingAction)
    create_cfx_export_set = flow.Child(CreateCFXExportSetAction)
    supa_save = flow.Child(CFXSupaSaveClientAction)


class CFXPlayBlastGroup(PlayBlastGroup):

    def get_scene(self):
        return self._task.cfx


class OpenSceneAction(ActionMirror):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _cfx_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self._mirrored = self._cfx_parent.cfx.maya_edit


class ClothFX(FXTask):
    ICON = 'cfx'
    HELP_LINK = 'https://sites.google.com/supamonks.com/workflows/cfx'

    _cfx_group = flow.Parent(2)

    with flow.group('config'):
        preroll = flow.Param(50)

    with flow.group("Pipe stuff"):
        for_cfx = flow.Child(ForCFXScene)

    init_cfx_action = flow.Child(InitCFXAction).ui(label="Init CFX")
    open_cfx = flow.Child(OpenSceneAction).ui(hidden=True)
    update_cfx = flow.Child(UpdateCFXAction).ui(hidden=True)
    update_cfx_cache = flow.Child(UpdateCFXCacheAction).ui(label="Export CFX")

    cfx = flow.Child(CFXScene)
    blast = flow.Child(CFXPlayBlastGroup)
    maya_tools = flow.Child(CFXSceneTools).ui(hidden=True)
    cfx_export = flow.Child(CFXExportCache)
    on_validate_cfx_options = flow.Child(OnValidateCfxSceneParams)

    last_init_job = flow.Child(GoToLastInitJobAction).ui(hidden=True)
    last_export_job = flow.Child(GoToLastExportJobAction).ui(hidden=True)

    init_for_cfx = flow.Child(InitForCFXSceneGroup).ui(hidden=True)
    init_cfx = flow.Child(InitCFXSCeneGroup).ui(hidden=True)
    export_cfx = flow.Child(ExportCFXGroup).ui(hidden=True)

    def get_maya_context(self):
        return self.maya_tools

    def env_namespace(self):
        return 'CFX'

    def get_shot(self):
        return self._cfx_group._shot

    def on_validate(self, rvs_file):
        if rvs_file is self.cfx:
            if self.on_validate_cfx_options.export_cfx.get():
                self.export_cfx.submit.run_without_confirm()
        elif rvs_file is self.cfx_export:
            if self.on_validate_cfx_options.update_shot_cook.get():
                self._cfx_group._shot.bake.update_cook()

    def get_casting(self):
        return self.casting


class AddCFXAction(SmksAction):
    ICON = 'add'
    _map = flow.Parent()
    cfx_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.cfx_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddCFXAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.cfx_name.get())
        self._map.touch()


class ClothFXMap(SmksMap, FolderMixin):
    ICON = 'cfx'

    add_cfx = flow.Child(AddCFXAction)

    @classmethod
    def mapped_type(cls):
        return ClothFX
