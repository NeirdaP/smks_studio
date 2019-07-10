# lib imports

import os

import kabaret.flow as flow
from ..blast import PlayBlastGroup
from ..casted_task import CastedTaskMayaScene
from ....action.edit_action import ExploreEditAction
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from ....action.maya_client_actions import MayaToolActionScript, SupaSaveClientAction
from ....file.browsing.browser import PDPlayer, VLC, MrViewerBABs
from ....utils.python import get_call_script


# kabaret.flow.objects imports
# smks_studio.flow.organ imports


def init_cfx_scene(worker, log_filename, maya_settings, for_cfx_scene, cfx_scene, first, last):

    from smks_studio.flow.organ.organ_procs import assets as assets_module

    nb_steps = 3
    
    worker.set_log_filename(log_filename)
    worker.set_progress(1, nb_steps, 'Initializing CFX Scene.')
    assets_module.init_cfx_scene(
        maya_settings, for_cfx_scene, cfx_scene, first, last, worker.message
    )

    # This must be called to trigger next jobs in the pipeline:
    worker.set_progress(2, nb_steps, 'Triggering Validation Pipeline.')
    worker.action.on_validated_cfx_scene()


class InitCFXSceneJob(MayaLocalJob):
    
    _group = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._lighting.scene.get_environment_namespace()
    
    def get_log_filename(self):
        cfx_scene_path = self.get_cfx_scene()
        # leading '.' avoid versioning
        log_path = os.path.normpath(cfx_scene_path+'/../.log_files/.'+self.name()+'.log')
        return log_path

    def _build_script(self):
        for_cfx_scene = self.get_for_cfx_scene()
        cfx_scene = self.get_cfx_scene()
        first, last = self.get_montage_range()

        maya_settings = self.get_maya_settings()
        
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            init_cfx_scene, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            for_cfx_scene=for_cfx_scene,
            cfx_scene=cfx_scene,
            first=first,
            last=last,
        )
        return def_script+'\n'+call_script
    
    def get_for_cfx_scene(self):
        return self._group.cfx_task.for_cfx.get_valid_filename()

    def get_cfx_scene(self):
        return self._group.cfx_task.cfx.filename.get()
    
    def get_montage_range(self):
        montage = self._group.cfx_task.shot.montage
        
        first = montage.first.get()
        preroll = self._group.cfx_task.preroll.get()
        try:
            preroll = int(preroll)
        except:
            preroll = 0
        first = first - preroll

        last = montage.last.get()
        
        return first, last

    def get_maya_settings(self):
        return self._group.cfx_task.get_settings().get_maya_settings_dict()

    def on_validated_cfx_scene(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._group.cfx_task.cfx.trigger_on_validate()
        self._group.cfx_task.cfx.touch()
        self._group.cfx_task.touch()


class SubmitInitCFXSceneAction(RunJobAction):
    
    def get_buttons(self):
        if self._parent.cfx_task.cfx.exists.get():
            self.message.set('WARNING: A Cfx Scene exists ! Overwrite ?')
            return ['Yes, Throw my work away...', 'No']
        else:
            self.message.set('Confirm Cfx Scene creation ?')
            return ['Yes', 'No']
    
    def _configure_job(self, job, button):
        pass
    
    def run(self, button):
        if not button.startswith('Yes'):
            return
        super(SubmitInitCFXSceneAction, self).run(button)
            
    def run_after_for_cfx_validation(self):
        self.run('Yes')


class InitCFXSceneJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return InitCFXSceneJob

    def _update_stats(self, message):
        message.set('No Statistic for cfx scene init :/')


class InitCFXSCeneGroup(flow.Object):

    ICON = 'job'

    cfx_task = flow.Parent()
    
    submit = flow.Child(SubmitInitCFXSceneAction)
    jobs = flow.Child(InitCFXSceneJobs).ui(sort_by="Date", sort_order="desc")


class CFXScene(CastedTaskMayaScene):
    pass


def _do_create_cfx_export_set():
    import sys
    from smks_studio.flow.organ.organ_procs.assets.maya import create_cfx_export_set as maya_create_cfx_export_set

    maya_create_cfx_export_set(lambda x: sys.stderr.write('%s\n' % (x,)))

class CreateCFXExportSetAction(MayaToolActionScript):
    
    def get_buttons(self):
        self.message.set('This will create a CFX_EXPORT selection set if needed.')
        return ['Go']
        
    def run(self, button):
        _do_create_cfx_export_set()
        return self.get_result(close=True)

class CFXSceneSupaSaveClientAction(SupaSaveClientAction):

    def _get_publish_action(self,):
        return self._scene_parent.cfx.publish


def show_playblast_manager(montage_range_value, play_seq_action, play_movie_action, play_bab_action,
                           explore_action, publish_blast_action, default_camera, local_path, scene_path):
    from ....organ_procs.maya import playblast_gui as maya_playblast_gui

    maya_playblast_gui.show_panel(montage_range_value, play_seq_action, play_movie_action,
                                  play_bab_action, explore_action, publish_blast_action,
                                  default_camera, local_path, scene_path)

    
class PlayBlastPlaySeqAction(PDPlayer):
    
    def _get_edited_path(self, button):
        path = button.replace('/', '\\')
        print('View sequence path', path)
        return path

class PlayBlastPlayMovAction(VLC):
    
    def _get_edited_path(self, button):
        path = button.replace('/', '\\')
        print('View movie', path)
        return path


# copied from anim.py
class PlayBABAction(MrViewerBABs):

    def _get_bab_center_shot(self):
        return self._item._anim.shot

    def _get_shot_valid_blast_path(self, shot):
        blast_folder = shot.anim.blast.folder.dirname.get()
        d, b = os.path.split(blast_folder)
        return os.path.normpath(
            os.path.join(
                d,
                'VALID=' + b,
                b.split('-', 1)[0] + '-anim_blasts.#.png'
            )
        )

    def _get_shot_sound(self, shot):
        return None

    def _get_blast_seq_path(self, blast_path):
        name = os.path.basename(
            os.path.normpath(
                os.path.join(
                    blast_path, '..', '..'
                )
            )
        )
        return os.path.join(blast_path, name + '.#.png')

    def _get_reel_folder(self, path):
        if not os.path.isdir(path):
            # when it's a movie....
            path = os.path.dirname(path)
        reels = os.path.join(os.path.dirname(path), 'REELS')
        if not os.path.exists(reels):
            os.makedirs(reels)
        return reels

class PlayBlastExploreAction(ExploreEditAction):
    
    def _get_edited_path(self, button):
        path = button.replace('/', '\\')
        print('Exploring path', path)
        return path
        
class ShowPlayBlastManager(MayaToolActionScript):
    
    _cfx_task = flow.Parent(2)
    
    montage_range = flow.Computed([-1, -1])
    camera = flow.Param('')
    
    _play_blast_sequence = flow.Child(PlayBlastPlaySeqAction)
    _play_blast_movie = flow.Child(PlayBlastPlayMovAction)
    _play_bab = flow.Child(PlayBABAction)
    _explore_blast = flow.Child(PlayBlastExploreAction)
    
    def compute_child_value(self, child_value):
        if child_value == self.montage_range:
            montage = self._cfx_task.shot.montage   
            first = montage.first.get()
            last = montage.last.get()
            self.montage_range.set([first, last])
        else:
            super(ShowPlayBlastManager, self).compute_child_value(child_value)
    
    def get_publish_blast_action(self):
        return self._cfx_task.blast._publish_blast
    
    def needs_dialog(self):
        return True
    
    def run(self, button):
        scene_path = self._cfx_task.cfx.filename.get()
        dir, base = os.path.split(scene_path)
        local_path = 'E:\\LOCAL_STORE_P'+os.path.splitdrive(dir)[-1]+'\\'+base.split('.',1)[0]+'_blasts'
        default_camera = self.camera.get()
        
        montage_range_value = self.montage_range
        play_seq_action = self._play_blast_sequence
        play_movie_action = self._play_blast_movie
        play_bab_action = self._play_bab
        explore_action = self._explore_blast
        publish_blast_action = self.get_publish_blast_action
         
        show_playblast_manager(montage_range_value, play_seq_action, play_movie_action,
                               play_bab_action, explore_action, publish_blast_action,
                               default_camera, local_path, scene_path)
        return self.get_result(close=True)

class CFXSceneTools(flow.Object):
    
    supa_save = flow.Child(CFXSceneSupaSaveClientAction)
    playblast_manager = flow.Child(ShowPlayBlastManager).ui(label='PlayBlast Manager')
    create_cfx_export_set = flow.Child(CreateCFXExportSetAction)

class CFXPlayBlastGroup(PlayBlastGroup):
    
    def get_scene(self):
        return self._task.cfx

