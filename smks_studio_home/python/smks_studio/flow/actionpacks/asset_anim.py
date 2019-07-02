
import os

from kabaret import flow

from smks_studio.flow.organ.project.film.anim import (
    Anim, RunJobAction, Jobs, InitAnimJob, MayaContextTools
)
from smks_studio.flow.organ.project.film.anim import MayaShotTaskScene

from .anim_actions import MayaContextActions
from .lookdev_maya_context import LookDevTools

class AssetAnimScene(MayaShotTaskScene):

    asset = flow.Parent(2)

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        task_name = 'Anim' #self._shot_task.name()

        # shot = self._shot_task.shot
        # seq = shot.sequence
        # film = seq.film

        # shot_name = shot.name()
        # seq_name = seq.name()
        # film_name = film.name()

        shot_name = self.asset.name()
        seq_name = self.asset.pack.name()
        film_name = self.root().project().name()

        return film_name + '_' + seq_name + '_' + shot_name + '-' + task_name + ext

    # def path_dirname(self):
    #     return self.asset.get_path()+'/Anim'


class AssetInitAnimJob(InitAnimJob):

    _anim = flow.Parent(3)

    def get_environment_namespace(self):
        return "Maya", self._anim_bake.scene.get_environment_namespace()

    def get_log_filename(self):
        anim_path = self.get_anim_scene()
        log_path = os.path.normpath(
            anim_path + '/../.log_files/.' + self.name() + '.log')  # leading '.' avoid versioning
        return log_path

    def get_anim_first_last(self):
        return 1, 100

    def get_casting_asset_infos(self):
        return self._anim.get_casting_asset_infos(with_lightset=False)

    def get_maya_settings(self):
        exemple = '''
        {
            'width': 1920, 
            'height': 1080
            'padding': 4, 
            'pixel_aspect_ratio': 1.0, 
            'maya_project_path': u'P:/KABARET_PROJECTS/OrganProj/AWAY/MayaProjects', 
            'frame_rate': 25, 
            'user_away_path': u'P:/KABARET_PROJECTS/OrganProj/AWAY/Users/dee', 
        }

        '''
        # return self._anim.get_settings().get_maya_settings_dict()
        asset = self._anim.asset
        source = asset.get_source()
        if source is None:
            return {}
        return source.shad_anim.get_settings().get_maya_settings_dict()

    def on_validated_anim(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._anim.scene.trigger_on_validate()


class SubmitInitializeAction(RunJobAction):

    _group = flow.Parent()

    def get_buttons(self):
        return ['Initialize Scene']

    def _configure_job(self, job, button):
        pass

class InitializeJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return AssetInitAnimJob

    def _update_stats(self, message):
        message.set('No Statistic for Anim init :/')

class InitializeGroup(flow.Object):
    '''
    Override Organ anim init to use the asset directly
    '''

    ICON = 'job'

    anim = flow.Parent()
    submit = flow.Child(SubmitInitializeAction)
    jobs = flow.Child(InitializeJobs).ui(sort_by="Date", sort_order="desc")


class AssetAnimMayaContextTools(flow.Object):

    _anim = flow.Parent()

    supa_save = MayaContextTools.supa_save
    playblast_manager = MayaContextTools.playblast_manager

    actions = flow.Child(MayaContextActions).ui(show_filter=True)
    lookdev = flow.Child(LookDevTools)

class Casting(flow.Object):

    lb = flow.Label('<H1>THIS IS TO FAKE THE API OF ORGAN ANIMATION TASK</H1>')
    anim = flow.Parent()

    def get_blast_camera_names(self):
        return self.anim.asset.pack.cam.asset_config.render_cam_name.get()

class Montage(flow.Object):

    lb = flow.Label('<H1>THIS IS TO FAKE THE API OF ORGAN ANIMATION TASK</H1>')
    anim = flow.Parent()

    first = flow.Param(1)
    last = flow.Param(10)

    def get_blast_camera_names(self):
        return self.anim.asset.pack.cam.asset_config.render_cam_name.get()

class AssetAnim(Anim):

    shot = flow.Parent().ui(hidden=True)
    asset = flow.Parent()

    montage = flow.Child(Montage).ui(hidden=True)
    casting = flow.Child(Casting).ui(hidden=True)

    initialize = flow.Child(InitializeGroup)
    scene = flow.Child(AssetAnimScene)
    tools = flow.Child(AssetAnimMayaContextTools).ui(hidden=True)

    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            self.log.add_entry('Validate Scene', 'Nothing to trigger...')

    def get_film_seq_shot_dept(self):
        # shot = self.shot
        # seq = shot.sequence
        # film = seq.film
        #
        # shot_name = shot.name()
        # seq_name = seq.name()
        # film_name = film.name()

        shot_name = self.asset.name()
        seq_name = self.asset.pack.name()
        film_name = self.root().project().name()

        return film_name, seq_name, shot_name, 'Anim'

    def get_casting(self):
        return self.casting

    def get_montage(self):
        return self.montage

    def get_casting_asset_infos(self, with_lightset=False):
        exemple = '''
        [
            (
                u'Bank', 'Set', u'Kitchen', 0, u'Kitchen_id0',
                u'P:\\KABARET_PROJECTS\\OrganProj\\WORK\\banks\\Bank\\SETS\\Kitchen\\shad_anim\\VALID=Kitchen_for_anim.ma'
            ),
            (
                u'Bank', 'Prop', u'Table', 0, u'Table_id0',
                u'P:\\KABARET_PROJECTS\\OrganProj\\WORK\\banks\\Bank\\PROPS\\Table\\shad_anim\\VALID=Table_for_anim.ma'
            )
        ]
        '''
        asset = self.asset
        source = asset.get_source()
        if source is None:
            path = 'COULD_NOT_FIND_SHAD_ANIM_FOR_THIS_ASSET__'+asset.name()
        else:
            path = source.shad_anim.for_anim_scene.get_valid_filename()

        cam = asset.pack.cam
        casting = [
            (
                'Bank', 'Cam', cam.name(), 0, cam.name()+'_id0',
                cam.scene.get_valid_filename()
            ),
            (
                'Bank', 'Char', asset.name(), 0, asset.name()+'_id0',
                path
            ),
        ]

        if with_lightset:
            lightset = asset.pack.lightset
            lightset_scene_path = lightset.scene.get_valid_filename()
            casting += [
                (
                    'Bank', 'LightSet', lightset.name(), 0, lightset.name()+'_id0',
                    lightset_scene_path
                )
            ]

        return casting