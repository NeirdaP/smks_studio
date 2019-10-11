# lib imports

import os

import kabaret.flow as flow

# smks_studio.flow.organ imports

from ...utils.python import get_call_script
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction

def split_layout(worker, log_filename, layout_scene, layout_casting, shot_infos):
    import smks_studio.flow.organ.organ_procs.assets as assets_module
    
    nb_steps = len(shot_infos)+1
    
    worker.set_log_filename(log_filename)
    worker.set_progress(1, nb_steps, 'Split Layout.')
    
    for i, shot_info in enumerate(shot_infos):
        shot_name = shot_info['name']
        first = shot_info.get('first', 1)
        last = shot_info.get('last', 69)
        anim_casting = shot_info['casting']
        anim_scene = shot_info['anim_scene']
        
        worker.set_progress(i+1, nb_steps, 'Split to %s' % (shot_name,))
        assets_module.split_layout(
            layout_scene, anim_scene, first, last, layout_casting, anim_casting, worker.message
        )
    
class SplitJob(MayaLocalJob): #TODO: this job does not need maya, but I dont have a python worker yet so.... :p
    
    _split_group = flow.Parent(2)
    split_only_shots = flow.Param(None).ui(editable=False)
    
    def get_log_filename(self):
        layout_scene_path = self.get_layout_scene()
        log_path = os.path.normpath(layout_scene_path+'/../.log_files/.'+self.name()+'.log') # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        layout_scene = self.get_layout_scene()
        layout_casting = self.get_layout_casting()
        shot_infos = self.get_shot_infos()
        
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            split_layout, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            layout_scene=layout_scene,
            layout_casting=layout_casting,
            shot_infos=shot_infos,
        )
        return def_script+'\n'+call_script
    
    def get_layout_scene(self):
        return self._split_group.layout.scene.get_valid_filename()
    
    def get_layout_casting(self):
        return self._split_group.layout.get_casting_infos()
    
    def get_shot_infos(self):
        shot_infos = self._split_group.layout.get_shot_infos()
        filter_shots = self.split_only_shots.get()
        if filter_shots:
            shot_infos = [ i for i in shot_infos if i['name'] in filter_shots ]
        return shot_infos


class SelectAllShot(flow.Action):

    SHOW_IN_PARENT_DETAILS = False

    _shots_choice = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._shots_choice.set(self._shots_choice.choices())


class SelectNoShot(flow.Action):

    SHOW_IN_PARENT_DETAILS = False

    _shots_choice = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._shots_choice.set([])


class ShotsChoiceValue(flow.values.MultiChoiceValue):

    _split_action = flow.Parent()

    select_all = flow.Child(SelectAllShot)
    select_none = flow.Child(SelectNoShot)

    def choices(self):
        return self._split_action._sequence.shots.mapped_names()
        
        
class SubmitSplitAction(RunJobAction):

    _sequence = flow.Parent(3)

    shots = flow.Param(None, ShotsChoiceValue).ui(default_height=200)

    CANCEL, OK, SPLIT_ALL = 'Cancel', 'Split Magueule', 'SPLIT_ALL'
    
    def __init__(self, parent, name):
        super(SubmitSplitAction, self).__init__(parent, name)
        if self.shots.get() is None:
            self.shots.set(self.shots.choices())

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            super(SubmitSplitAction, self).run(self.shots.get())
        elif button == self.SPLIT_ALL:
            super(SubmitSplitAction, self).run(self.shots.choices())
        elif button != self.CANCEL:
            super(SubmitSplitAction, self).run([button])

    def _configure_job(self, job, button):
        job.split_only_shots.set(button)


class SplitJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return SplitJob
    
    def _update_stats(self, message):
        message.set('No Statistics for SplitJobs :/')


class SplitGroup(flow.Object):

    layout = flow.Parent()
    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitSplitAction)
    jobs = flow.Child(SplitJobs).ui(sort_by="Date", sort_order="desc")
