
import os
import sys
from smks_studio.flow.muster.worker import submit_job
from smks_studio.bash import execute_flow_method


class DispatcherTaskMixin(object):
    """
    Subclass this for tasks that will be rendered on dispatcher
    Provides methods that will be triggered by dispatcher.
    Default behavior:
    - Change prod tracker status to RND when job starts
    - Send infos of rendered frames when job ends to prod tracker
    - Create a job to convert rendered images to a video format, and then send it to prod tracker
    Designed to be mixed with a ProductTask (burrow task) or one of it's inheritance
    """

    def on_render_start(self, job_id):
        """
        Function called when render starts on dispatcher
        You can override this to have a different behavior when job starts
        :param int job_id: dispatcher's job id
        """
        return

    def on_render_end(self, job_id):

        """
        Function called when render ends on dispatcher
        You can override this to have a different behavior when job ends
        :param int job_id: dispatcher's job id
        """
        from smks_studio.utils import color
        muster = self.root().project().muster
        MClientAPI, session = muster.install_muster_api()
        import MTemplateAPI
        # Get the job's dispatcher
        job = MClientAPI.MJob()
        # Here the 'job' parameter will be filled by the GetJob function
        # (This is a C++ mentality)
        MClientAPI.GetJob(session, job, job_id)

        task_statuses = self.root().project().admin.task_statuses

        # Get job's chunks
        # Same as the job, we create an empty list of MChunks, that will be filled by the GetChunks function
        chunk_list = MClientAPI.MChunks()
        MClientAPI.GetChunks(session, job_id, 0, chunk_list)
        chunks_statuses = []
        message = ""

        # Get job's process time and add it to message
        process_time = job.getProcessingTime()
        seconds = int(process_time % 60)
        minutes = int(process_time / 60)
        hours = int(minutes / 60)

        message += "Process time: "

        if hours:
            message += "{:02d}h".format(hours)
        if minutes:
            message += "{:02d}m".format(minutes)
        message += "{:02d}s<br/>".format(seconds)

        # Get the chunks statuses and add them to message
        for chunk in chunk_list:
            status = chunk.getStatus()
            chunks_statuses.append(status)

        completed_int = MClientAPI.MChunk.kChunkStatusCompleted
        warning_int = MClientAPI.MChunk.kChunkStatusWarning
        error_int = MClientAPI.MChunk.kChunkStatusError

        completed_count = chunks_statuses.count(completed_int)
        warning_count = chunks_statuses.count(warning_int)
        error_count = chunks_statuses.count(error_int)

        if completed_count or warning_count or error_count:
            message += "<ul>"

        if completed_count:
            message += "<li> {} chunks <font style='color:{}'> <b> Successful </b> </font> <br/></li>".format(completed_count,
                                                                                              color.VALID_COLOR)
        if warning_count:
            message += "<li> {} chunks <font style='color:{}'> <b> Completed with warnings </b> <font/> <br/></li>".format(
                warning_count, color.WARNING_COLOR)

        if error_count:
            message += "<li> {} chunks <font style='color:{}'> <b> Completed with errors </b> <font/> <br/></li>".format(error_count,
                                                                                                                         color.ERROR_COLOR)

        if completed_count or warning_count or error_count:
            message += "</ul>"

        # Check for missing and empty frames
        frame_ranges = job.GetFrameRanges()
        total_frames = 0
        for frame_range in frame_ranges:
            start_frame = int(frame_range.GetStartFrame())
            end_frame = int(frame_range.GetEndFrame())
            total = end_frame - start_frame + 1
            total_frames += total

        # We need the base name of rendered frames to check for missing frames
        basename = self.get_output_basename(job)

        folder_output = job.attributeGetString("output_folder")
        rendered_frame_count = len([i for i in os.listdir(folder_output) if i.startswith(basename)])
        # Adapt production tracker task status
        if rendered_frame_count == 0:
            status = task_statuses.error.get()
        elif rendered_frame_count % total_frames == 0:
            status = task_statuses.to_check.get()
        else:
            status = task_statuses.error.get()

        # Make a job to convert video on muster
        template_id = 73
        project_name = self.root().project().name()
        job_env = self.get_kabaret_environment()
        job = dict()
        # Set job name
        smks_folder = self.get_smks_output_folder(job)
        job["job_name"] = "{}_Video_Convert".format(smks_folder.name())

        # Set file to execute
        job_file = execute_flow_method.__file__.replace(".pyc", ".py").replace("\\", "/")
        job["job_file"] = job_file
        job["job_output_folder"] = ""

        # Set flags attribute
        specific_params = dict()

        send_render_action = smks_folder.send_to_prod_tracker
        prod_tracker_task_id = self.get_prod_tracker_task_id().get("id")
        # Validate rendered images to send it to prod tracker TODO: make it possible to send not validated images
        smks_folder.do_validate_last_version()
        specific_params["SCRIPTFLAGS"] = ("string", "{}/send_to_prod_tracker".format(send_render_action.oid()))
        # as we need the arguments to be decoded with json, we need double quotes everywhere
        # since single quotes are not json compatible (justification of why additional_flags is so messy)
        additional_flags = "\"{{\\\"prod_tracker_task_id\\\": \\\"{}\\\", \\\"status\\\": \\\"{}\\\", \\\"comment\\\": \\\"{}\\\"}}\"".format(prod_tracker_task_id, status, message)
        job["env"] = job_env
        job["specific_params"] = specific_params
        muster = self.root().project().muster
        muster.run_mpython(
                script_path=submit_job.__file__.replace(".pyc", ".py"),
                template_id=template_id, project_name=project_name,
                env=job_env, jobs=[job],
                job_folder_path=["VideoConversion"], project_path="", frames=(0, 0, 0),
                priority=1000, packet_size=1, pools="SUPA_ALL",
                dept="", paused=False, specific_params=specific_params,
                extra=additional_flags,
        )

        """
        # Temporary disabling sending a preview when render ends, until we find a way to not make supa-muster 
        # crash from all the conversions  
        
        # Send to production tracker
        smks_folder = self.get_smks_output_folder(job)
        send_render_action = smks_folder.send_to_prod_tracker
        prod_tracker_task_id = self.get_prod_tracker_task_id()

        smks_folder.do_validate_last_version()
        send_render_action.send_to_prod_tracker(prod_tracker_task_id=prod_tracker_task_id,
                                                status=status,
                                                comment=message)
        """
        prod_tracker = self.root().project().production_tracker_client()
        prod_tracker_task_id = self.get_prod_tracker_task_id()
        prod_tracker.set_task_status(prod_tracker_task_id, status.lower(), message)

    def get_output_basename(self, job):
        """
        Implement this by returning the rendered frames base name as a string
        You can retrieve the output file name from the job's parameters by getting the attribute you want:
        e.g for muster:
        >>> output_file = job.attributeGetString("BLENDEROUTPUTFILE")
        :param job: dispatcher's job
        """
        raise NotImplementedError()

    def get_smks_output_folder(self, job):
        """
        You can override by returning the smks folder you want to send to prod tracker with if you dont want
        the default folder to be sent to prod tracker
        :param job: dispatcher's job
        :return: folder
        :rtype: RenderProduct
        """

        return self.default_images_product()

    def get_prod_tracker_task_id(self):
        """
        Implement this by returning the prod tracker task id you want to send the render to when job ends
        :return: prod tracker task id
        :rtype: str
        """
        raise NotImplementedError()

    def dispatcher_abort(self, session, err):
        """
        Function called when Muster met an error when doing some actions
        :param session: Muster session
        :param err: Muster error
        """
        import MClientAPI
        print("Program aborted:", err.getDescription())
        MClientAPI.Disconnect(session)
        sys.exit()

    def get_kabaret_environment(self):
        env = dict()
        for key, value in os.environ.items():
            if 'kabaret' in key.lower():
                if os.path.exists(value):
                    value = os.path.abspath(value)
                env[key] = value

        return env

