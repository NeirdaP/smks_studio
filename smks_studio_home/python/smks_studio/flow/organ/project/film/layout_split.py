import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction


class SplitJob(MayaLocalJob):

    _split_group = flow.Parent(2)
    _sequence = flow.Parent(3)
    split_only_shots = flow.Param(None).ui(editable=False)

    def run_job(self, worker):
        layout_scene = self._sequence.layout.scene.get_valid_filename()
        layout_casting = self._sequence.get_casting_info()

        from smks_studio.flow.common.dcc_scripts.maya import utils as assets_module
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim

        shots = self._sequence.shots
        shots_names = self.split_only_shots.get()
        if not shots_names:
            shots_names = shots.mapped_names()

        nb_steps = len(shots_names) + 1
        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, nb_steps, 'Split Layout.')
        shots_start_frame = self._sequence.get_settings().global_settings.shots_start_frame.get()

        layout_casting_namespaces = set()
        for namespace in layout_casting:
            layout_casting_namespaces.add(namespace)
        worker.message(' namespaces in layout: %r' % layout_casting_namespaces)
        assets_module.open_scene(layout_scene)

        original_first, original_last = assets_module.get_range()

        for i, shot_name in enumerate(shots_names):
            shot = shots.get_mapped(shot_name)

            first, last = shot.montage.first.get(), shot.montage.last.get()
            first = original_first + first - 1
            last = original_first + last - 1

            anim_casting = shot.casting.get_anim_casting_info(usable_only=False)
            anim_scene = shot.anim.scene

            references = dict()
            for namespace in layout_casting_namespaces:
                references[namespace] = namespace in anim_casting

            worker.set_progress(i + 1, nb_steps, 'Split to %s' % shot_name)
            anim_scene.add_to_versioning()
            rigging_anim.split_layout(
                layout_scene, anim_scene.path(), shots_start_frame, first, last,
                references, original_first, original_last, messager=worker.message
            )
            anim_scene.do_publish('Initialize', False)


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

    _sequence = flow.Parent(2)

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

    _sequence = flow.Parent()
    HELP_LINK = "https://supadocs.supamonks.com/books/burrow/page/edit-shot"
    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitSplitAction)
    jobs = flow.Child(SplitJobs).ui(sort_by="Date", sort_order="desc", expanded=True)

    def get_environment_namespace(self):
        return "Anim"
