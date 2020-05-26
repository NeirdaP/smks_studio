
# lib imports

import os

# kabaret.flow imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports
from ....utils.python import get_call_script
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from ....action.maya_client_actions import SupaSaveClientAction

from ..casted_task import CastedTaskMayaScene


def init_hair_scene(worker, log_filename, maya_settings, hair_scene, anim_scene, asset_hair_scene, scalp_set_name, asset_name, asset_id, playback_range):
    import smks_studio.flow.organ.organ_procs.assets as assets_module
    
    NB_STEPS = 3
    
    worker.set_log_filename(log_filename)
    worker.set_progress(1, NB_STEPS, 'Initializing Hair Scene.')
    assets_module.cook_hair_scene(
        maya_settings, hair_scene, anim_scene, asset_hair_scene, scalp_set_name, asset_name, asset_id, playback_range, worker.message
    )
    
    # This must be called to trigger next jobs in the pipeline:
    worker.set_progress(2, NB_STEPS, 'Triggering Validation Pipeline.')
    worker.action.on_validated_hair_scene()


class InitHairSceneJob(MayaLocalJob):

    _hair = flow.Parent(3)
    _jobs = flow.Parent()
    
    version = flow.Param().ui(editable=False)

    def get_environment_namespace(self):
        return "Maya", self._hair.scene.get_environment_namespace()

    def get_hair_scene_filename(self):
        scene = self._jobs.hair_task.scene
        filename = scene.filename.get()
        return filename
    
    def get_anim_scene_filename(self, assert_exists=False):
        scene = self._jobs.hair_task.shot.bake.scene
        filename = scene.get_valid_filename().replace('\\', '/')
        if assert_exists:
            if not os.path.exists(filename):
                raise Exception('The VALID for Anim Scene does not exists! (%s)' % (filename,))
        return filename
    
    def get_asset_hair_scene(self, assert_exists=False):
        asset = self._jobs.hair_task._casting_item.asset.get()
        #TODO: check asset ?
        scene = asset.fx_setup.hair.scene
        filename = scene.get_valid_filename().replace('\\', '/')
        if assert_exists:
            if not os.path.exists(filename):
                raise Exception('The VALID for Asset Hair Scene does not exists! (%s)' % (filename,))
        return filename
    
    def get_scalp_set_name(self):
        asset = self._jobs.hair_task._casting_item.asset.get()
        return asset.asset_config.scalp_set_name.get()
    
    def get_asset_name_and_id(self):
        ci = self._jobs.hair_task._casting_item
        return ci.asset.get().name(), ci.cast_id.get()
    
    def get_playback_range(self):
        montage = self._jobs.hair_task.shot.montage
        return montage.first.get(), montage.last.get()
     
    def get_log_filename(self):
        scene_filename = self.get_hair_scene_filename()
        log_path = os.path.normpath(scene_filename+'/../.log_files/.'+self.name()+'.log') # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        asset_name, asset_id = self.get_asset_name_and_id()
        hair_scene = self.get_hair_scene_filename()
        anim_scene = self.get_anim_scene_filename(assert_exists=True)
        asset_hair_scene = self.get_asset_hair_scene(assert_exists=True)
        scalp_set_name = self.get_scalp_set_name()
        
        maya_settings = self.get_maya_settings()
        playback_range = self.get_playback_range()
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            init_hair_scene, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            hair_scene=hair_scene,
            anim_scene=anim_scene, 
            asset_hair_scene=asset_hair_scene,
            scalp_set_name=scalp_set_name,
            asset_name=asset_name, 
            asset_id=asset_id, 
            playback_range=playback_range,
        )
        return def_script+'\n'+call_script

    def get_maya_settings(self):
        return self._jobs.hair_task.get_settings().get_maya_settings_dict()

    def on_validated_hair_scene(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._jobs.hair_task.scene.trigger_on_validate()

class InitHairSceneJobs(Jobs):

    hair_task = flow.Parent(2)
    
    @classmethod
    def mapped_type(cls):
        return InitHairSceneJob

    def columns(self):
        return ['Date', 'User', 'Status', 'Progress', 'Version', 'Message']

    def rows(self):
        rows = super(InitHairSceneJobs, self).rows() # use super to have correct ordering
        ret = []
        for oid, infos in rows:
            ret.append((oid, infos))
            name = oid.rsplit('/',1)[-1] # UGGLY!!!! we should not assume that!
            job = self.get_mapped(name)
            infos['Version'] = job.version.get()
        return ret

class SubmitInitHairSceneAction(RunJobAction):
    
    def get_scene(self):
        return self._parent.hair_task.scene
    
    def _configure_job(self, job, button):
        pass

    def _get_jobs(self, button):
        return self._parent.jobs

    def get_buttons(self):
        if self.get_scene().exists.get():
            self.message.set('The Scene already exist !!!')
            return ['Overwrite and throw that work away.']
        else:
            self.message.set('This will initialize the hair scene.')
            return ['Let\'s do it !']
            
class InitHairSceneGroup(SmksObject):

    ICON = 'job'
    
    hair_task = flow.Parent()

    submit = flow.Child(SubmitInitHairSceneAction)
    jobs = flow.Child(InitHairSceneJobs).ui(sort_by="Date", sort_order="desc")


class HairScene(CastedTaskMayaScene):
    pass


class HairSceneTools(SmksObject):
    
    supa_save = flow.Child(SupaSaveClientAction)
