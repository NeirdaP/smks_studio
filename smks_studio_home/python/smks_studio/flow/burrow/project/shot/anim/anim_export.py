# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow

from smks_studio.flow.common.dispatcher import submit as dispatcher_submit


class BakeAssetJobSettingsGroup(dispatcher_submit.JobSettingsGroup):

    ICON = 'deadline'

    pool = flow.Param(["MID"], dispatcher_submit.PoolValue)
    paused = flow.Param(False, dispatcher_submit.PausedValue).ui(editor='bool')


class SubmitBakeAssetToMuster(dispatcher_submit.SubmitAction):

    # anim_actor = flow.Param([], ActorAnimChoices)
    run_blast = flow.BoolParam(True)
    job_settings = flow.Child(BakeAssetJobSettingsGroup)

    OK_ALL = 'Bake All'

    def get_buttons(self):
        # if not self.anim_actor.get():
        #     self.anim_actor.set(self.anim_actor.unfiltered_choices())
        return super(SubmitBakeAssetToMuster, self).get_buttons()

    def get_shot(self):
        return self._dispatcher_group.render.shot

    def get_montage(self):
        return self.get_shot().montage

    def reset(self):
        self.job_settings.reset()

    def as_dict(self):
        settings = self.job_settings.as_dict('job')
        settings['run_blast'] = self.run_blast.get()
        # settings['rescale'] = self.rescale.get()
        return settings


class AnimBakeDispatcherGroup(dispatcher_submit.DispatcherSubmitGroup):

    _shot = flow.Parent(2)
    _task = flow.Parent()
    submit = flow.Child(SubmitBakeAssetToMuster)

    def get_dept(self):
        return 'Anim'

    def get_settings(self):
        return self.submit

    def get_shot(self):
        return self._shot

    def get_render_file_object(self):
        return self._task.actors_to_bake

    def get_render_folders(self):
        return self._task

    def get_environment(self, scene_object):
        return None

    def get_project_path(self):
        return ''

    def _submit_job(self, dispatcher, project_name, project_tools_path, dept, scene_object,
                    render_folders, settings_dict, environment,
                    job_start_callback_oid, job_end_callback_oid, job_folder_path=None):
        job = self._task.export_anim_data_jobs.create_job(force=True)
        job.run_blast.set(settings_dict.get("run_blast", False))

        job_name = "Export of {} Anim Bake".format(self._shot.name())

        job_ids = dispatcher.submit_kabaret_process(
            job_name, dept, job.oid() + "/submit", {}, {},
            job_start_callback_oid=job_start_callback_oid,
            job_end_callback_oid=job_end_callback_oid
        )
        return job_ids

