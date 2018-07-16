# lib imports
import os

import kabaret.flow as flow
import smks_studio.flow.organ.organ_procs.assets as assets_module
from .asset_task import AssetTask
from ...event_log import EventLog
from ...file.browsing.browser import Browser
from ...file.vrak import VrakStage, VSLFile
from ...objectslib import cases


class GotoWorkCaseAction(cases.GotoWorkCaseAction):

    CASE_CATEGORY = 'SHD'

    _shading = flow.Parent()
    
    def _get_asset(self):
        return self._shading.asset

    def _get_log(self):
        return self._shading.log

class GotoUseCaseAction(cases.GotoUseCaseAction):
    
    CASE_CATEGORY = 'SHD'
    
    _shading = flow.Parent()
    
    def _get_asset(self):
        return self._shading.asset

    def _get_log(self):
        return self._shading.log

class InitializeShadRenderAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False

    _shad_render = flow.Parent()

    INIT_EMTPY_TXT = 'Initialize empty Stage'
    RESET_EMPTY_TXT = 'Reset to empty Stage'

    def get_buttons(self):
        self.message.set('')
        stage = self._shad_render.stage
        if stage.exists.get():
            self.message.set('Vrak Stage exists.\nConfirm re-initialization?')
            return [self.RESET_EMPTY_TXT]
        else:
            self.message.set('Vrak Stage does not exists.')
            return [self.INIT_EMTPY_TXT]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.RESET_EMPTY_TXT:
            try:
                self.init_stage(force=True)
            except Exception as err:
                self.message.set('Error: %s' % (err,))
                return self.get_result(close=False)
            else:
                return self.get_result(close=True)
        elif button == self.INIT_EMTPY_TXT:
            try:
                self.init_stage(force=False)
            except Exception as err:
                self.message.set('Error: %s' % (err,))
                return self.get_result(close=False)
            else:
                return self.get_result(close=True)
        else:
            self.message.set('Unknown button')
            return self.get_result(close=False)
    
    def get_default_vrak_content(self):
        asset = self._shad_render.asset
        oid = asset.oid()

        asset_type = asset.asset_type_name() 
        asset_name = asset.name()
        eid = 'ASSETS/%s/%s/SHADING' % (asset_type, asset_name)
        
        content = []
        content += ['#']
        content += ['# Default Vrak From Shad Render']
        content += ['#']
        content += ['set(%r, kabaret_oid=%r)' % (eid, oid)]
        content += ['']
        
        return '\n'.join(content)
    
    def init_stage(self, force):
        from smks_studio.flow.organ.organ_procs import utils as utils
        self.init_vsl(force)
        if not force:
            if self._shad_render.stage.exists.get():
                self._shad_render.log.add_entry('Initialize', 'Stage Init Aborted: vrak stage exists!')
                return
        
        publish_message = 'Shad Render Init to default Vrak Stage.'
        filename = self._shad_render.stage.filename.get()
        content = self.get_default_vrak_content()
        messager = lambda t: self.message.set(t)
        assets_module.init_file(filename, publish_message, file_content=content, messager=messager)
        utils.ensure_reversionned(filename, messager)
        self._shad_render.log.add_entry('Initialize', 'Initialized with empty vrak stage.')

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._shad_render.stage.trigger_on_validate()

    def init_vsl(self, force):
        from smks_studio.flow.organ.organ_procs import utils as utils
        if not force:
            if self._shad_render.vsl.exists.get():
                self._shad_render.log.add_entry('Initialize', 'VSL Init Aborted: vsl exists!')
                return
        
        publish_message = 'Shad Render Init to default VSL.'
        filename = self._shad_render.vsl.filename.get()
        content = '# empty VLS file...'
        messager = lambda t: self.message.set(t)
        assets_module.init_file(filename, publish_message, file_content=content, messager=messager)
        utils.ensure_reversionned(filename, messager)
        self._shad_render.log.add_entry('Initialize', 'Initialized with empty VSL.')

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._shad_render.vsl.trigger_on_validate()

    def do_init_from_setup(self):
        self.run(self.INIT_EMTPY_TXT)
        
class ShadMapsFolder(Browser):
    
    _task = flow.Parent()
    
    def get_root_path(self):
        return self._task.path()+'/'+self.name() 
 
    def exists(self):
        return os.path.exists(self.get_root_path())
    
    def ensure_folder_exists(self):
        if not self.exists():
            os.makedirs(self.get_root_path())


class VrakTaskStage(VrakStage):
    
    _asset_task = flow.Parent()
    
    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        task_name = self._asset_task.name()
        asset_name = self._asset_task.asset.name()
        return asset_name+'_'+task_name+ext 
    
#    def init_default_content(self):
#        self.do_add_to_reversion()
#        filename = self.filename.get()
#        
#        asset = self._asset_task.asset
#        oid = asset.oid()
#
#        asset_type = asset.asset_type_name() 
#        asset_name = asset.name()
#        eid = 'ASSETS/%s/SHADING/%s' % (asset_type, asset_name)
#        
#        content = []
#        content += ['#']
#        content += ['# Default Vrak From Shad Render']
#        content += ['#']
#        content += ['set(%r, kabaret_oid=%r)' % (eid, oid)]
#        content += ['']
#        
#        with open(filename, 'w') as fh:
#            fh.write('\n'.join(content))
#        
#        self.do_publish('Initialized to default', also_validate=True)
#        self.history.touch()
#        self.trigger_on_validate()

class ShadRender(AssetTask):

    stage = flow.Child(VrakTaskStage)
    vsl = flow.Child(VSLFile)
    
    maps = flow.Child(ShadMapsFolder)
    initialize = flow.Child(InitializeShadRenderAction)
    #on_validate_options = flow.Child(OnValidateParams)

    goto_work_case = flow.Child(GotoWorkCaseAction)
    goto_use_case = flow.Child(GotoUseCaseAction)
    
    log = flow.Child(EventLog).ui(hidden=True)
    
    def on_validate(self, rvs_file):
        if rvs_file not in (self.stage, self.vsl):
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())

        msg = []
        if not self.maps.exists():
            self.maps.ensure_folder_exists()
            msg += ['Created Maps folder']
        
        self.log.add_entry('Validate', ', '.join(msg))
