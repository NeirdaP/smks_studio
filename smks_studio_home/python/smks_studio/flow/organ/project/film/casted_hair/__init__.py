import os

from smks_kabaret.flow import SmksObject

import kabaret.flow as flow
from .bake_hair import HairCacheFolder, BakeHairGroup
from .hair_scene import HairScene, InitHairSceneGroup, HairSceneTools
from ..casted_task import CastedTask

from smks_studio.flow.common.event_log import EventLog
from smks_studio.utils.html_parse import HtmlInfoLine


class OnValidateParams(SmksObject):

    ICON = 'rvs_valid'

    bake_hair = flow.Param(False).ui(editor='bool')


class OnValidateCacheParams(SmksObject):

    ICON = 'rvs_valid'

    cook = flow.Param(False).ui(editor='bool')


class CastedAssetHairTask(CastedTask):

    obsolete = flow.Label("<h3><b> Obsolete Task </b></h3>")
    
    initialize_scene = flow.Child(InitHairSceneGroup).ui(hidden=True)
    scene = flow.Child(HairScene)
    maya_tools = flow.Child(HairSceneTools).ui(hidden=True)
    on_validate_options = flow.Child(OnValidateParams).ui(hidden=True)
    
    bake_hair = flow.Child(BakeHairGroup).ui(hidden=True)
    hair_cache = flow.Child(HairCacheFolder).ui(hidden=True)
    on_validate_cache_options = flow.Child(OnValidateCacheParams).ui(hidden=True)
    
    log = flow.Child(EventLog).ui(hidden=True)
    
    def _summary(self, no_hair_txt=None):
        ret = HtmlInfoLine()
        
        asset = self._casting_item.asset.get()

        if not asset:
            ret.add( "<b>INVALID</b>")
            return ret
        has_hair = os.path.exists(asset.fx_setup.hair.scene.path())

        if not has_hair:
            ret.add(no_hair_txt or 'No hair scene exists in this asset.')
            if os.path.exists(self.scene.path()):
                ret.add('[FORCED]').red().bold()
                
        elif not os.path.exists(self.scene.path()):
            ret.add('Hair scene missing').red().bold()

        else:
            
            cache = self.hair_cache
            anim_bake = self.shot.bake.scene
            if cache.path_is_older_than_path(anim_bake):
                ret.add('Hair Cache too old').orange().bold()
            else:
                ret.add('Ready to edit').italic()
        return ret

    def text_summary(self):
        return self._summary(no_hair_txt='X').to_string()
    
    def summary(self):
        return self._summary().to_html()

    def get_context_node(self):
        return self.maya_tools

    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            if self.on_validate_options.bake_hair.get():
                self.log.add_entry('Validate Hair Scene', 'Submitting Hair Bake')
            else:
                self.log.add_entry('Validate Hair Scene', 'Submit Hair Bake not requested in on_validate_options, nothing to do...')
                return
            self.bake_hair.submit.run_after_hair_scene_validation()
        
        elif rvs_file == self.hair_cache:
            if self.on_validate_cache_options.cook.get():
                self.log.add_entry('Validate Hair Cache', 'Submitting Hair Cook')
            else:
                self.log.add_entry('Validate Hair Cache', 'Submit Hair Cook not requested in on_validate_cache_options, nothing to do...')
                return
            self.shot.hair_cache.cook_hair.submit.submit_from_casted_hair_cache_validation()
