# lib imports

import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ...file.path import FolderMixin
from ...file.browsing.browser import Browser

from .mod import Mod
from .facial import Facial
from .setup import Setup
from .hair import Hair
from .shad_anim import ShadAnim
from .shad_render import ShadRender


class RemoveAssetAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False # to avoid it on the "Go back to Asset" buttons...
    
    _asset = flow.Parent()
    
    password = flow.Param().ui(editor='password')
    
    def get_buttons(self):
        self.message.set('')
        self.password.set('')
        return ['Remove this Asset']

    def needs_dialog(self):
        return True
    
    def run(self, button):
        if button != 'Remove this Asset':
            return
        if self.password.get() != 'FUCKIT':
            self.message.set('Sorry, wrong password.')
            return
        
        self.message.set('Removing Asset.')
        asset_name = self._asset.name()
        bank = self._asset.bank
        bank.assets.remove(asset_name)
        return self.get_result(goto=bank.oid())

class AssetSourcesFolder(Browser):
    
    asset = flow.Parent()
    
    def get_root_path(self):
        return self.asset.path()+'/'+self.name()


class Asset(flow.Object, FolderMixin):
    
    ICON = 'asset'
    
    bank = flow.Parent(2)
    
    thumbnail = flow.Computed().ui(label='').ui(editor='thumbnail', editable=True, height=100)
    usable = flow.Param(False).ui(editor='bool')
    comment = flow.Param('')

    mod = flow.Child(Mod)
    facial = flow.Child(Facial)
    setup = flow.Child(Setup)
    hair = flow.Child(Hair)
    shad_render = flow.Child(ShadRender)
    shad_anim = flow.Child(ShadAnim).ui(label='Actor')

    sources = flow.Child(AssetSourcesFolder)
        
    remove_asset = flow.Child(RemoveAssetAction).ui(hidden=True)

    def compute_child_value(self, child_value):
        if child_value == self.thumbnail:
            self.thumbnail.set(self._get_thumbnail_path())
            return
        
        return super(Asset, self).compute_child_value(child_value)
    
    def _get_thumbnail_path(self):
        return os.path.join(self.path(), 'thumbnails', self.name()+'_thumbnail.png')
     
#    def debug_info(self):
#        try:
#            import reversion
#        except Exception as err:
#            import traceback
#            return traceback.format_exc()
#        return str(reversion)
    
    def asset_type_name(self):
        return self.__class__.__name__.upper()
    
    def path_dirname(self):
        dirname = super(Asset, self).path_dirname()
        return os.path.join(dirname, self.asset_type_name()+'S')

    def get_for_anim_path(self):
        return self.shad_anim.for_anim_scene.get_valid_filename()
    
#    def get_render_camera_name(self):
#        return None


class AssetConfig(flow.Object):

    asset = flow.Parent()
    
    has_hair = flow.Param(False).ui(editor='bool')
    hair_set_name = flow.Computed()
    scalp_set_name = flow.Computed()
    has_cfx = flow.Param(False).ui(editor='bool')
    
    def compute_child_value(self, child_value):
        if child_value == self.hair_set_name:
            self.hair_set_name.set(
                '%s_HAIR' % (self.asset.name(),)
            )
        elif child_value == self.scalp_set_name:
            self.scalp_set_name.set(
                '%s_SCALP' % (self.asset.name(),)
            )
        else:
            return super(AssetConfig, self).compute_child_value(child_value)

    def get_bksn_set_name(self):
        return None

    def get_static_bksn_set_name(self):
        return None
    
    def get_hair_set_name(self):
        return self.hair_set_name.get()
    
    def get_render_camera_name(self):
        return None

class BakableAssetConfig(AssetConfig):

    bksn_set_name = flow.Computed().ui(label='BKSN Set Name')
    bksn_static_set_name = flow.Computed().ui(label='BKSN Static Set Name')

    def compute_child_value(self, child_value):
        if child_value == self.bksn_set_name:
            self._update_bksn_set_name()
        elif child_value == self.bksn_static_set_name:
            self._update_bksn_static_set_name()
        else:
            return super(BakableAssetConfig, self).compute_child_value(child_value)
    
    def _update_bksn_set_name(self):
        self.bksn_set_name.set(
            '%s_BKSN' % (self.asset.name(),)
        )

    def _update_bksn_static_set_name(self):
        self.bksn_static_set_name.set(
            '%s_BKSN_STATIC' % (self.asset.name(),)
        )

    def get_bksn_set_name(self):
        return self.bksn_set_name.get()

    def get_static_bksn_set_name(self):
        return self.bksn_static_set_name.get()

class CharAssetConfig(BakableAssetConfig):

    has_cfx = flow.Param(True).ui(editor='bool').ui(editable=True)

class Char(Asset):
    
    asset_config = flow.Child(CharAssetConfig)

class Prop(Asset):
    
    asset_config = flow.Child(BakableAssetConfig)

class Set(Asset):
    
    asset_config = flow.Child(BakableAssetConfig)

class NoHairAssetConfig(AssetConfig):

    has_hair = flow.Param(False).ui(editor='bool').ui(editable=False)
    has_cfx = flow.Param(False).ui(editor='bool').ui(editable=False)

class LightSet(Asset):
    
    asset_config = flow.Child(NoHairAssetConfig)
        

class ResetRenderCamName(flow.Action):
    
    SHOW_IN_PARENT_INLINE = False
    
    HELP = '''
This will reset the render cam name.
This name must match the name of the camera inside the maya scene (with the namespace!!!).
You can use some special tokens:
    %(AssetName)s -> the asset's name
    %(BankName)s -> the asset's bank's name
    %(AssetType)s -> the asset's type 
    
'''
    _cam = flow.Parent()
    
    def get_buttons(self):
        self.message.set(self.HELP.strip())
        return ['Reset']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != 'Reset':
            return
        self._cam.render_cam_name.set(self._cam.get_default_render_camera_name())

class CamAssetConfig(NoHairAssetConfig):

    render_cam_name = flow.Param('AnimBake:%(AssetName)s')
    reset_render_cam_name = flow.Child(ResetRenderCamName)

    def get_default_render_camera_name(self):
        return 'AnimBake:%(AssetName)s'

    def get_render_camera_name(self):
        tokens = dict(
            AssetName=self.asset.name(),
            AssetType=self.asset.asset_type_name(),
            BankName=self.asset.bank.name()
        )
        return self.render_cam_name.get()%tokens

class Cam(Asset):

    asset_config = flow.Child(CamAssetConfig)
