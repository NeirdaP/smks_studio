# lib imports

import os
import tempfile
import time

import kabaret.flow as flow

from sfr.descriptor import Descriptor

# smks_studio.flow.organ imports
from ...file.path import FolderMixin
from ...file.browsing.browser import Browser
from ...organ_procs import utils as reversion_utils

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

class GrapAction(flow.Action):

    _asset = flow.Parent()
    from_asset = flow.Connection()
    with_cases = flow.Param(False).ui(editor='bool')

    status = flow.SessionParam('Status...').ui(label='', editor='textarea', editable=False, html=True)
    CANCEL, OK = "Cancel", "Grap"

    def __init__(self, parent, name):
        super(GrapAction, self).__init__(parent, name)
        self.warned = ''
        self.current_process = None

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.warned = ''
        self.status.set('Status:')
        if self.current_process:
            self.message.set("<!> SFR is already opened <!>")
        else:
            self.message.set("Grap:")
        return [self.CANCEL, self.OK]

    def check_unvalidated(self, from_asset, with_cases):
        files = [
            from_asset.mod.scene,
            from_asset.facial.scene,
            from_asset.setup.scene,
            from_asset.hair.scene,
            from_asset.shad_render.stage,
            from_asset.shad_render.vsl,
            from_asset.shad_anim.scene,
        ]
        if with_cases:
            case = from_asset.shad_render.goto_work_case.get_existing_case()
            if case:
                files.append(case.lighting.scene)
                files.append(case.lighting.stage)
            case = from_asset.shad_render.goto_use_case.get_existing_case()
            if case:
                files.append(case.lighting.scene)
                files.append(case.lighting.stage)

        return [work for work in files if work.exists.get() and (not work.is_validated() or work.locked_by.get())]

    def make_sync_descriptor(self, from_asset, to_asset, with_cases):
        descriptor = Descriptor()
        descriptor.add_replacement("(?<![a-zA-Z])"+from_asset.name()+"(?![a-zA-Z])", to_asset.name())
        entries = [
            (from_asset.mod.scene.get_valid_filename(), to_asset.mod.scene.path()),
            (from_asset.facial.scene.get_valid_filename(), to_asset.facial.scene.path()),
            (from_asset.setup.scene.get_valid_filename(), to_asset.setup.scene.path()),
            (from_asset.hair.scene.get_valid_filename(), to_asset.hair.scene.path()),
            (from_asset.shad_render.stage.get_valid_filename(), to_asset.shad_render.stage.path()),
            (from_asset.shad_render.vsl.get_valid_filename(), to_asset.shad_render.vsl.path()),
            (from_asset.shad_anim.for_anim_scene.get_valid_filename(), to_asset.shad_anim.for_anim_scene.path()),
        ]

        if with_cases:
            from_case = from_asset.shad_render.goto_work_case.get_existing_case()
            to_case = to_asset.shad_render.goto_work_case.get_existing_case()
            if from_case and to_case:
                entries.append((from_case.lighting.stage.get_valid_filename(), to_case.lighting.stage.path(),))
                entries.append((from_case.lighting.scene.get_valid_filename(), to_case.lighting.scene.path(),))
            from_case = from_asset.shad_render.goto_use_case.get_existing_case()
            to_case = to_asset.shad_render.goto_use_case.get_existing_case()
            if from_case and to_case:
                entries.append((from_case.lighting.stage.get_valid_filename(), to_case.lighting.stage.path(),))
                entries.append((from_case.lighting.scene.get_valid_filename(), to_case.lighting.scene.path(),))

        descriptor.add_entries(entries)
        tmp_file = tempfile.NamedTemporaryFile('w', delete=False)
        tmp_file.close()
        descriptor.save(tmp_file.name)
        return tmp_file.name

    def launch_sfr(self, descriptor_file):
        import subprocess
        import sys

        self.current_process = subprocess.Popen([sys.executable, '-m', 'sfr.gui', descriptor_file, '-s', 'kabaret.app.ui.gui.styles.dark.DarkStyle'])

    def ensure_cases_exists(self, asset):
        cases = [asset.shad_render.goto_work_case, asset.shad_render.goto_use_case]
        for case in cases:
            case.create_case()
            casting_stage = case.get_existing_case().lighting.casting_stage
            if not casting_stage.exists.get():
                case.get_existing_case().lighting.scene.do_add_to_reversion()
                casting_stage.initialize.run('')
                time.sleep(2) # wait for creation

    def run(self, button):
        if button == self.OK:
            if not self.from_asset.get():
                self.message.set("Status:\n"+"<font color='orange'>Please set a asset from which we should grap</font>")
                return self.get_result(close=False)
            from_asset = self.from_asset.get()
            to_asset = self._asset

            if self.with_cases.get():
                self.ensure_cases_exists(to_asset)


            if self.warned != self.from_asset.name():
                unvalidated = self.check_unvalidated(from_asset, self.with_cases.get())
                if unvalidated:
                    self.status.set(
                        "Status:\n" +
                        "<font color='orange'>WARNING: there are some unvalidated works<br></font color='orange'><br/>"
                        "Please check:<br>\n-%s<br>\nReClick in \"Grap\" to confirm" % '<br>\n-'.join(
                            [os.path.basename(work.filename.get()) for work in unvalidated]
                        )
                    )
                    self.warned = self.from_asset.name()
                    return self.get_result(close=False)

            descriptor_file = self.make_sync_descriptor(from_asset, to_asset, self.with_cases.get())
            self.launch_sfr(descriptor_file)
            self.status.set("Status:\n"+"Launch SFR...")
            time.sleep(2)
            return self.get_result()


class PublishAllAction(flow.Action):

    _asset = flow.Parent()

    publish_message = flow.Param('__ Publish All __')

    CANCEL, OK = "Cancel", "Publish"

    ICON = "rvs_publish"

    def needs_dialog(self):
        return True

    def scenes_to_validate(self):
        scenes = [
            self._asset.mod.scene,
            self._asset.facial.scene,
            self._asset.setup.scene,
            self._asset.hair.scene,
            self._asset.shad_anim.for_anim_scene,
            self._asset.shad_render.stage,
            self._asset.shad_render.vsl,
        ]

        return [
            scene
            for scene in scenes
            if scene.exists.get() and (not scene.is_reversioned.get() or scene.locked_by.get())
        ]

    def get_buttons(self):
        self.message.set("Publish:" + '\n- '.join( [''] + [
            "%s: %s" % (scene._mng.parent.name(), scene.name())
            for scene in self.scenes_to_validate()
        ]))
        return [self.CANCEL, self.OK]

    def run(self, button):
        error = False
        message = ''
        def print_message(message):
            print message
        for scene in self.scenes_to_validate():
            msg, ok = reversion_utils.publish_file(scene.path(), self.publish_message.get(), True, print_message)
            if error:
                error = True
                message = message + '\n' + msg
            scene.touch()
            scene._mng.parent.touch()
        if error:
            self.message.set("Something went wrong:" + message)
            return self.get_result(close=False)
        return self.get_result()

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

    grap_from_asset = flow.Child(GrapAction).ui(hidden=True)
    publish_all = flow.Child(PublishAllAction).ui(hidden=True)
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

class _CrossProjectAssetRef_(Asset.ref_type()):

    def _assert_source_compatible(self, object):
        pass

    def _validate_source_object(self, source_object):
        import inspect
        if self.SOURCE_TYPE.__name__ in [_class.__name__ for _class in inspect.getmro(source_object.__class__)]:
            return source_object
        raise flow.values.RefSourceTypeError(
            'This is not a %s' % (self.SOURCE_TYPE.__name__,))

GrapAction.from_asset.related_type = _CrossProjectAssetRef_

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
