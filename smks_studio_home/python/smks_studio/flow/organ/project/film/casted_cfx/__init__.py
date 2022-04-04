import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksAction
from smks_kabaret.values.overridable import OverridableComputed

from .cfx_export import ExportCFXGroup, CFXExportCache
from .cfx_scene import InitCFXSCeneGroup, CFXScene, CFXPlayBlastGroup, CFXSceneTools
from .for_cfx import InitForCFXSceneGroup, ForCFXScene
from ..casted_task import CastedTask
# smks_studio.flow.organ imports
from smks_studio.flow.common.event_log import EventLog
from smks_studio.utils.html import HtmlInfoLine

from smks_studio.flow.common.jobs.local_job import GoToLastJobAction


class OnValidateCfxSceneParams(SmksObject):

    ICON = 'rvs_valid'
    export_cfx = flow.Param(True).ui(editor='bool')
    update_shot_cook = flow.Param(False).ui(editor='bool')


class InitCFXAction(SmksAction):

    ICON = 'init-file'

    _cfx = flow.Parent()

    def allow_context(self, context):
        return False

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if os.path.exists(self._cfx.cfx.path()):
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
        return os.path.exists(self._cfx.for_cfx.path())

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
        return os.path.exists(self._cfx.cfx.path())

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You're about to update CFX scene")
        return super(UpdateCFXCacheAction, self).get_buttons()

    def run(self, button):
        if button == 'Cancel':
            return
        self._cfx.export_cfx.submit.run_without_confirm()


class GoToLastInitJobAction(GoToLastJobAction):

    _cfx = flow.Parent()

    def jobs_list(self):
        return [self._cfx.init_for_cfx.jobs]


class GoToLastExportJobAction(GoToLastJobAction):

    _cfx = flow.Parent()

    def jobs_list(self):
        return [self._cfx.export_cfx.jobs]


class CastedAssetCFXTask(CastedTask):

    HELP_LINK = 'https://sites.google.com/supamonks.com/workflows/cfx'

    ICON = 'cfx'
    _shot = flow.Parent(3)

    obsolete = flow.Label("<h3><b> Obsolete Task </b></h3>")

    with flow.group('config'):
        active = flow.Param(False).ui(editor="bool")
        preroll = flow.Param(50)
        cfx_set_name = OverridableComputed(None)

    with flow.group("Pipe stuff"):
        for_cfx = flow.Child(ForCFXScene)  # type: ForCFXScene

    init_cfx_action = flow.Child(InitCFXAction).ui(hidden=True, label="Init CFX")
    update_cfx = flow.Child(UpdateCFXAction).ui(hidden=True)
    update_cfx_cache = flow.Child(UpdateCFXAction).ui(hidden=True)

    cfx = flow.Child(CFXScene)  # type: CFXScene
    blast = flow.Child(CFXPlayBlastGroup).ui(hidden=True)
    maya_tools = flow.Child(CFXSceneTools).ui(hidden=True)
    cfx_export = flow.Child(CFXExportCache).ui(hidden=True)
    on_validate_cfx_options = flow.Child(OnValidateCfxSceneParams).ui(hidden=True)

    last_init_job = flow.Child(GoToLastInitJobAction).ui(hidden=True)
    last_export_job = flow.Child(GoToLastExportJobAction).ui(hidden=True)
    
    init_for_cfx = flow.Child(InitForCFXSceneGroup).ui(hidden=True)
    init_cfx = flow.Child(InitCFXSCeneGroup).ui(hidden=True)
    export_cfx = flow.Child(ExportCFXGroup).ui(hidden=True)
    
    log = flow.Child(EventLog).ui(hidden=True)

    def summary(self):
        return "Obsolete"
    
    def compute_child_value(self, child_value):
        if child_value is self.cfx_set_name:
            self.cfx_set_name.set(self._casting_item.get_namespace('_CFX'))
        else:
            return super(CastedAssetCFXTask, self).compute_child_value(child_value)
    
    def get_film_seq_shot_dept(self):
        # used by Blast
        shot = self.shot
        seq = shot.sequence
        film = seq.film
        dept = 'CFX'
        return film.name(), seq.name(), shot.name(), dept
    
    def _summary(self, no_cfx_txt=None):
        ret = HtmlInfoLine()

        if not self.active.get():
            ret.add("Not activated")
            return ret

        asset = self._casting_item.asset.get()
        has_cfx = asset.asset_config.has_cfx.get()

        if not has_cfx:
            ret.add(no_cfx_txt or 'No Cfx requested for this asset.')
            if os.path.exists(self.cfx_export.path()):
                ret.add('[FORCED]').red().bold()
                
        else:
            b = [True, True]
            if not os.path.exists(self.for_cfx.path()):
                ret.add('For CFX scene missing').red().bold()
                b[0] = False
            if not os.path.exists(self.cfx.path()):
                ret.add('CFX scene missing').red().bold()
                b[1] = False
            if False not in b:
                ret.add('Ready to edit').italic()
        
            if self.cfx_export.path_is_older_than_path(self.shot.bake.archive):
                ret.add('CFX Export is older than anim cache !').orange().bold()
                
        return ret

    def text_summary(self):
        return self._summary(no_cfx_txt='X').to_string()
    
    def summary(self):
        return self._summary().to_html()

    def get_context_node(self):
        return self.maya_tools

    def on_validate(self, rvs_file):
        if rvs_file == self.cfx:
            if self.on_validate_cfx_options.export_cfx.get():
                self.log.add_entry('Validate Cfx Scene', 'Submitting CFX Export')
            else:
                self.log.add_entry('Validate Cfx Scene', 'CFX Export not requested in on_validate_cfx_options, nothing to do...')
                return
            self.export_cfx.submit.submit_from_cfx_scene_validation()
        if rvs_file == self.cfx_export:
            if self.on_validate_cfx_options.update_shot_cook.get():
                self.log.add_entry('Validate Cfx Archive', 'Update cook')
