# lib imports

# kabaret.flow imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

from .cfx_export import ExportCFXGroup, CFXExportCache
from .cfx_scene import InitCFXSCeneGroup, CFXScene, CFXPlayBlastGroup, CFXSceneTools
from .doc import CFXDoc
from .for_cfx import InitForCFXSceneGroup, ForCFXScene
from ..casted_task import CastedTask
# smks_studio.flow.organ imports
from ....event_log import EventLog
from ....utils.html import HtmlInfoLine


class OnValidateCfxSceneParams(SmksObject):

    ICON = 'rvs_valid'

    export_cfx = flow.Param(True).ui(editor='bool')


class CastedAssetCFXTask(CastedTask):

    doc = flow.Child(CFXDoc).ui(label='Need Help? click here...')
    
    preroll = flow.Param(50)
    
    for_cfx_label = flow.Param(None).ui(label='').ui(editor='label',
        text='<hr><h3>For CFX (filtering Anim Bake)</h3>'
    )
    init_for_cfx = flow.Child(InitForCFXSceneGroup)
    for_cfx = flow.Child(ForCFXScene)
    
    cfx_label = flow.Param(None).ui(label='').ui(editor='label',
        text='<hr><h3>CFX Scene (Where you work)</h3>'
    )
    init_cfx = flow.Child(InitCFXSCeneGroup)
    cfx = flow.Child(CFXScene)
    blast = flow.Child(CFXPlayBlastGroup)
    maya_tools = flow.Child(CFXSceneTools).ui(hidden=True)
    on_validate_cfx_options = flow.Child(OnValidateCfxSceneParams)

    export_label = flow.Param(None).ui(label='').ui(editor='label',
        text='<hr><h3>Export (Will be used in anim cook)</h3>'
    )
    export_cfx = flow.Child(ExportCFXGroup)
    cfx_export = flow.Child(CFXExportCache)
    
    log = flow.Child(EventLog).ui(hidden=True)
    
    def get_film_seq_shot_dept(self):
        # used by Blast
        shot = self.shot
        seq = shot.sequence
        film = seq.film
        dept = 'CFX'
        return film.name(), seq.name(), shot.name(), dept
    
    def _summary(self, no_cfx_txt=None):
        ret = HtmlInfoLine()
        
        asset = self._casting_item.asset.get()
        has_cfx = asset.asset_config.has_cfx.get()

        if not has_cfx:
            ret.add(no_cfx_txt or 'No Cfx requested for this asset.')
            if self.cfx_export.exists.get():
                ret.add('[FORCED]').red().bold()
                
        else:
            b = [True, True]
            if not self.for_cfx.exists.get():
                ret.add('For CFX scene missing').red().bold()
                b[0] = False
            if not self.cfx.exists.get():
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

    def get_maya_context(self):
        return self.maya_tools
#
    def on_validate(self, rvs_file):
        if rvs_file == self.for_cfx:
            if not self.cfx.exists.get():
                self.log.add_entry('Validate For CFX Scene', 'CFX Scene does not exists, submitting initialization...')
                self.init_cfx.submit.run_after_for_cfx_validation()
            else:
                self.log.add_entry('Validate For CFX Scene', 'CFX Scene already exists, nothing to do...')
        
        elif rvs_file == self.cfx:
            if self.on_validate_cfx_options.export_cfx.get():
                self.log.add_entry('Validate Cfx Scene', 'Submitting CFX Export')
            else:
                self.log.add_entry('Validate Cfx Scene', 'CFX Export not requested in on_validate_cfx_options, nothing to do...')
                return
            self.export_cfx.submit.submit_from_cfx_scene_validation()
