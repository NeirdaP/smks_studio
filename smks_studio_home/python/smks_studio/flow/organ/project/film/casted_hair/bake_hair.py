
# lib imports

import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject
from smks_studio.flow.common.file.versioning import VersionChoice

from ..casted_task import CastedTaskFolder
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from smks_studio.utils.python import get_call_script


# smks_studio.flow.organ imports


def bake_hair(worker, log_filename, asset_type, asset_name, asset_namespace, maya_settings,
              hair_scene, export_path, vrak_basename, also_validate):
    worker.message("Obsolete Functions")


class BakeHairJob(MayaLocalJob):
    
    _jobs = flow.Parent()
    
    version = flow.Param().ui(editable=False)
    validate_after_bake = flow.Param().ui(editor='bool', editable=False)

    def get_scene_filename(self, assert_exists=False):
        scene = self._jobs.hair_task.scene
        filename = scene.get_valid_filename().replace('\\', '/')
        if assert_exists:
            if not os.path.exists(filename):
                raise Exception('The VALID for Hair Scene does not exists! (%s)' % (filename,))
        return filename
    
    def get_export_path(self, ):
        hair_cache = self._jobs.hair_task.hair_cache
        version = self.version.get()
        return hair_cache.get_version_path(version=version, in_repo=True)
    
    def get_vrak_basename(self):
        return self._jobs.hair_task.hair_cache.get_vrak_basename()

    def _prepare_versions_stuff(self):
        raise DeprecationWarning("Should not be used anymore")

    def _build_script(self):
        casting_item = self._jobs.hair_task._casting_item
        asset_namespace = casting_item.namespace.get()
        asset = casting_item.asset.get()
        asset_type = asset.asset_type_name()
        asset_name = asset.name()
        hair_scene = self.get_scene_filename(assert_exists=True)
        vrak_basename = self.get_vrak_basename()
        
        export_path = self.get_export_path()
        also_validate = self.validate_after_bake.get()
        
        maya_settings = self.get_maya_settings()
        
        self._prepare_versions_stuff()
 
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            bake_hair, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            asset_type=asset_type,
            asset_name=asset_name,
            asset_namespace=asset_namespace,
            maya_settings=maya_settings,
            hair_scene=hair_scene,
            export_path=export_path,
            also_validate=also_validate,
            vrak_basename=vrak_basename,
        )
        return def_script+'\n'+call_script

    def get_maya_settings(self):
        return self._jobs.hair_task.get_settings().get_maya_settings_dict()
        
    def do_validated_hair_cache(self):
        # if everything when Ok, we validate the exported version.
        hair_cache = self._jobs.hair_task.hair_cache
        hair_cache.do_validate_version(self.version.get())

class BakeHairJobs(Jobs):

    hair_task = flow.Parent(2)
    
    @classmethod
    def mapped_type(cls):
        return BakeHairJob

    def columns(self):
        return ['Date', 'User', 'Status', 'Progress', 'Version', 'Message']

    def rows(self):
        rows = super(BakeHairJobs, self).rows() # use super to have correct ordering
        ret = []
        for oid, infos in rows:
            ret.append((oid, infos))
            name = oid.rsplit('/',1)[-1] # UGGLY!!!! we should not assume that!
            job = self.get_mapped(name)
            infos['Version'] = job.version.get()
        return ret


class SubmitVersion(VersionChoice):
    _owner = flow.Parent()

    def get_versionable(self):
        return self._owner.get_scene()

    def set_new_version(self):
        self.reset()

    def resolved(self):
        return self.get_version()


class SubmitBakeHairAction(RunJobAction):
    
    version = flow.Param(SubmitVersion.get_default_value(), SubmitVersion)
    validate_after_bake = flow.Param(True).ui(editor='bool')

    def get_scene(self):
        return self._parent.hair_task.scene
    
    def _configure_job(self, job, button):
        job.version.set(self.version.resolve_version())
        job.validate_after_bake.set(self.validate_after_bake.get())

    def _get_jobs(self, button):
        return self._parent.jobs

    def run_after_hair_scene_validation(self):
        self.version.set_new_version()
        self.run('Script Validated')

class BakeHairGroup(SmksObject):

    ICON = 'job'
    
    hair_task = flow.Parent()

    submit = flow.Child(SubmitBakeHairAction)
    jobs = flow.Child(BakeHairJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class HairCacheFolder(CastedTaskFolder):
    
    hair_task = flow.Parent()

    def _get_path_folder_object(self):
        return self.hair_task

    def get_vrak_basename(self):
        return self.path_basename().rsplit('.', 1)[0]+'.vrak'
    
    def get_VALID_vrak_filename(self):
        return self.get_version_path(version='VALID', in_repo=False)+'/'+self.get_vrak_basename()
