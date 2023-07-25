
import os
import sys

from smks_kabaret.utils import get_current_kabaret_environment
from smks_studio.flow.common.dispatcher import Dispatcher


class DispatcherTaskMixin(object):
    """
    Subclass this for tasks that will be rendered on dispatcher
    Provides methods that will be triggered by dispatcher.
    Default behavior:
    - Change prod tracker status to RND when job starts
    - Send info of rendered frames when job ends to prod tracker
    - Create a job to convert rendered images to a video format, and then send it to prod tracker
    Designed to be mixed with a ProductTask (burrow task) or one of it's inheritance
    """

    def on_render_start(self, job_id):
        """
        Function called when render starts on dispatcher
        You can override this to have a different behavior when job starts
        By default, publish a message to the production tracker using the render task id
        :param int job_id: dispatcher's job id
        """

        prod_tracker = self.root().project().production_tracker_client()

        render_task_id = self.get_prod_tracker_render_id()

        print(render_task_id)
        try:
            prod_tracker.post_task_comment(
                render_task_id, "",
                status=self.root().project().admin.task_statuses.rendering.get().upper()
            )
        except Exception as e:
            print(e)

    def on_render_end(self, job_id):

        """
        Function called when render ends on dispatcher
        You can override this to have a different behavior when job ends
        :param int job_id: dispatcher's job id
        """
        project = self.root().project()  # type: BurrowProject
        dispatcher = project.dispatcher()  # type: Dispatcher
        prod_tracker = project.production_tracker_client()
        vs_system = project.versioning_system()
        task_statuses = project.admin.task_statuses

        ended_job = dispatcher.get_job_info(job_id)
        status, message = dispatcher.get_job_status(job_id)

        # Adapt production tracker task status
        if status == Dispatcher.RENDER_STATUS.ERROR:
            status = task_statuses.error.get()
        else:
            status = task_statuses.to_check.get()

        # Make a job to convert video on muster
        job_name = "Conversion of {}".format(ended_job["name"])
        job_env = get_current_kabaret_environment()
        smks_folder = self.root().session().get_actor("Flow").get_object(
            ended_job["output_folder_oid"].rsplit("/", 1)[0]
        )
        function_oid = "{}/{}".format(
            smks_folder.send_to_prod_tracker.oid(), "send_to_prod_tracker"
        )

        version = vs_system.get_version_from_path(ended_job["output_folder"])
        base_comment = "**{}**:\n{}\n\n".format(
            version, ended_job["output_folder"].replace('\\', '/')
        )

        render_task_id = self.get_prod_tracker_render_id()
        prod_tracker.post_task_comment(
            render_task_id, base_comment+message, status=status
        )

        task_id = self.get_prod_tracker_id()

        comment = base_comment
        if 'error' in status:
            comment += "\n\n**ERROR**"

        parameters = {
            "prod_tracker_task_id": task_id,
            "status": task_statuses.work_in_progress.get(),
            "comment": comment,
            "render_version": version
        }

        try:
            dept = self.TYPENAME
        except AttributeError:
            try:
                dept = self.type_name()
            except AttributeError:
                dept = ""

        dispatcher = project.dispatcher()   # type: Dispatcher
        dispatcher.submit_kabaret_process(
            job_name,
            dept=dept,
            function_oid=function_oid,
            parameters_dict=parameters,
            environment=job_env,
            job_folder_path=["VideoConversion"],
            pools="conversions",
            paused=False
        )

    def get_output_basename(self, job):
        """
        Implement this by returning the rendered frames base name as a string
        You can retrieve the output file name from the job's parameters by getting the attribute you want:
        e.g for muster:
        >>> output_file = job.attributeGetString("BLENDEROUTPUTFILE")
        :param job: dispatcher's job
        """
        raise NotImplementedError()

    def get_prod_tracker_render_id(self):
        """
        You can override this by returning the prod tracker task id you want to send the render to when job ends
        :return: prod tracker render id
        :rtype: str
        """
        render_task_name = self.task_tracker.tracked_task_names()[-1]
        task_status = self.task_tracker.get_tracked_task(render_task_name)
        task_status.connect_to_prod_tracker()

        return task_status.get_prod_tracker_id()

