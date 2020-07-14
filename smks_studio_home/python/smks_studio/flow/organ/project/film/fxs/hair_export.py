# lib imports

import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from smks_studio.flow.organ.file.alembic import AlembicArchive
from smks_studio.flow.organ.file.reversion_file import ReversionFolder

CFX_EXPORT_SET = "CFX_EXPORT"

# smks_studio.flow.organ imports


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
        try:
            os.makedirs(hair_cache.path())
        except:
            pass
        else:
            hair_cache.do_add_to_reversion()
        version = self.version.get()
        return hair_cache.get_version_path(version=version, in_repo=True)

    def get_vrak_basename(self):
        return self._jobs.hair_task.hair_cache.get_vrak_basename()

    def _prepare_versions_stuff(self):
        from smks_studio.flow.organ.organ_procs import utils
        import sys
        messager = lambda *x: sys.stderr.write('%s\n' % (' '.join([str(i) for i in x]),))

        version = self.version.get()

        # set the requested version on the scene VALID
        scene = self._jobs.hair_task.scene
        scene_path = scene.filename.get()

        utils.set_version_on_version(scene_path, to_set=version, on_version='VALID', messager=messager)

        # create a new empty folder and set the requested version on it:
        hair_cache = self._jobs.hair_task.hair_cache
        utils.ensure_folder_version_exists(hair_cache.dirname.get(), version, messager)

    def run_job(self, worker):
        import smks_studio.flow.organ.organ_procs.assets as assets_module
        import smks_studio.flow.organ.organ_procs.assets.maya as maya_module
        import smks_studio.flow.organ.organ_procs.utils as utils

        from .hair_scene import HAIR_SETUP_PREFIX

        hair_scene = self.get_scene_filename(assert_exists=True)
        vrak_basename = self.get_vrak_basename()

        export_path = self.get_export_path()
        version = self.version.get()
        also_validate = self.validate_after_bake.get()
        first, last = self._jobs.hair_task.get_scene_range()

        maya_settings = self.get_maya_settings()

        self._prepare_versions_stuff()

        NB_STEPS = 3

        messager = worker.message

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Baking Hair.')

        messager('====> bake_hair' + repr((hair_scene, export_path)))
        maya_module.open_scene(hair_scene, maya_settings, messager)
        vrak_path = os.path.join(export_path, vrak_basename)

        vrak_content = ['# Vrak Fur Loading\n\n']
        for casting_item in self._jobs.hair_task.casting.mapped_items():
            if not casting_item.get_usable():
                continue
            asset_namespace = casting_item.namespace.get()
            asset = casting_item.asset.get()
            asset_type = asset.asset_type_name()
            asset_name = asset.name()
            namespace = HAIR_SETUP_PREFIX + asset_namespace

            messager("Checking hairs of %s" % namespace)
            exported = maya_module.bake_hair(namespace, first, last, export_path, asset_namespace, messager)
            messager("\t%d nodes found" % len(exported))
            for cache_path, yeti_node_name in exported:
                epath = 'ASSETS/%s/%s/%s/FUR_CACHE/%s' % (asset_type, asset_name, asset_namespace, yeti_node_name)
                vrak_content.extend([
                    "set_kind(%r, 'YetiFurCache')" % (epath,),
                    "set(%r, cache_path=%r)" % (epath, cache_path),
                    "set(%r, user_attribute=\"%s=sel\")" % (epath, asset_name),
                ])
        with open(vrak_path, 'w') as fh:
            fh.write('\n'.join(vrak_content) + '\n')

        if also_validate:
            hair_cache = self._jobs.hair_task.hair_cache
            utils.set_version_on_version(hair_cache.dirname.get(), to_set='VALID', on_version=version, messager=messager)

        self._jobs.hair_task.hair_cache.touch()
        self._jobs.hair_task.touch()

    def get_maya_settings(self):
        return self._jobs.hair_task.get_settings().get_maya_settings_dict()

    def do_validated_hair_cache(self):
        # if everything when Ok, we validate the exported version.
        hair_cache = self._jobs.hair_task.hair_cache
        hair_cache.touch()
        self._jobs.hair_task.touch()
        hair_cache.do_validate_version(self.version.get())


class BakeHairJobs(SingleRunningJobs):
    hair_task = flow.Parent(2)

    @classmethod
    def mapped_type(cls):
        return BakeHairJob

    def columns(self):
        return ['Date', 'User', 'Status', 'Progress', 'Version', 'Message']

    def rows(self):
        rows = super(BakeHairJobs, self).rows()  # use super to have correct ordering
        ret = []
        for oid, infos in rows:
            ret.append((oid, infos))
            name = oid.rsplit('/', 1)[-1]  # UGGLY!!!! we should not assume that!
            job = self.get_mapped(name)
            infos['Version'] = job.version.get()
        return ret


class SubmitVersion(flow.values.ChoiceValue):
    STRICT_CHOICES = False

    DEFAULT = '<New Version>'

    _owner = flow.Parent()

    def __init__(self, parent, name):
        super(SubmitVersion, self).__init__(parent, name)
        self._versions = []
        self._last_update = 0
        self.reset()
        self._dirty = False

    def reset(self):
        self.set_default_value(self.DEFAULT)
        self.set(self.DEFAULT)

    def choices(self):
        """
        get work file versions and return it with an additional option for sending a new version.
        It store the choices in a cache (because getting versions is slow), but if the work file has changed
        between the last cache and now, it will refresh the choices.
        """
        from smks_studio.flow.organ.file import file_modification_date
        scene = self._owner.get_scene()
        file_date = file_modification_date(scene.path())
        if file_date <= self._last_update:
            return [self.DEFAULT] + self._versions
        if not scene.exists.get():
            return ['V0']
        versions = scene.get_incremental_versions()
        self._dirty = True
        self._versions = versions
        self._last_update = file_date
        return [self.DEFAULT] + self._versions

    def _get_versions(self):
        if not self._versions:
            return self.choices()
        return self._versions

    def set_new_version(self):
        self._dirty = True

    def set(self, value):
        choices = self._versions
        if not choices or value not in choices:
            self._dirty = True
        else:
            self._dirty = False
            super(SubmitVersion, self).set(value)

    def get(self):
        if self._dirty:
            return self.DEFAULT
        return super(SubmitVersion, self).get()

    def resolved(self):
        import re

        if not self._versions:
            self._get_versions()
        value = self.get()

        if value not in self._versions:
            if not self._versions:
                scene = self._owner.get_scene()
                value = scene.get_next_version([])
            else:
                matcher = re.compile(r'(\d+)')
                version_number = int(matcher.findall(self._versions[0])[0])
                value = matcher.sub(str(version_number + 1), self._versions[0])
            self._versions.insert(0, value)
            self.set(value)

        if '(' in value:
            return value.split('(', 1)[0].strip()
        return value


class SubmitBakeHairAction(RunJobAction):
    version = flow.Param(SubmitVersion.DEFAULT, SubmitVersion)
    validate_after_bake = flow.Param(True).ui(editor='bool')

    def get_scene(self):
        return self._parent.hair_task.scene

    def _configure_job(self, job, button):
        job.version.set(self.version.resolved())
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
    jobs = flow.Child(BakeHairJobs).ui(sort_by="Date", sort_order="desc")


class HairCacheFolder(ReversionFolder):
    hair_task = flow.Parent()

    def _get_path_folder_object(self):
        return self.hair_task

    def get_vrak_basename(self):
        return self.path_basename().rsplit('.', 1)[0] + '.vrak'

    def get_VALID_vrak_filename(self):
        return self.get_version_folder(version='VALID', in_repo=False) + '/' + self.get_vrak_basename()
