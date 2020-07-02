import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from ...utils.python import get_call_script
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction


class SplitJob(MayaLocalJob):
    _split_group = flow.Parent(2)
    _layout = flow.Parent(3)
    split_only_shots = flow.Param(None).ui(editable=False)

    def run_job(self, worker):
        layout_scene = self.get_layout_scene()
        layout_casting = self.get_layout_casting()
        shot_infos = self.get_shot_infos()

        import smks_studio.flow.organ.organ_procs.assets as assets_module

        nb_steps = len(shot_infos) + 1
        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, nb_steps, 'Split Layout.')
        shots_start_frame = self._layout.get_settings().global_settings.shots_start_frame.get()

        layout_casting_namespaces = set()
        for casting_info in layout_casting:
            layout_casting_namespaces.add(casting_info[4])
        worker.message(' namespaces in layout: %r' % layout_casting_namespaces)

        for i, shot_info in enumerate(shot_infos):
            shot_name = shot_info['name']
            first = shot_info.get('first', 1)
            last = shot_info.get('last', 100)
            anim_casting = dict((info[4], info) for info in shot_info['casting'])
            anim_scene = shot_info['anim_scene']

            namespaces_to_unload = set()
            for namespace in layout_casting_namespaces:
                if namespace not in anim_casting:
                    namespaces_to_unload.add(namespace)
                # else:
                #     assets_module.ensure_is_casted(*anim_casting[namespace])

            worker.set_progress(i + 1, nb_steps, 'Split to %s' % (shot_name,))
            assets_module.open_scene(layout_scene)
            assets_module.split_layout(
                layout_scene, anim_scene, shots_start_frame, first, last, namespaces_to_unload, worker.message
            )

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


class SplitJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return SplitJob
    
    def _update_stats(self, message):
        message.set('No Statistics for SplitJobs :/')


class SplitGroup(SmksObject):

    layout = flow.Parent()
    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitSplitAction)
    jobs = flow.Child(SplitJobs).ui(sort_by="Date", sort_order="desc")
