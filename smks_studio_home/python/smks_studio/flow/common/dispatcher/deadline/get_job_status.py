"""
Script to execute with deadlinecommand.exe and which displays the status of an ended
job. It displays the total process time and the number of succeeded and failed chunks

Output Example:
Process time: 00:48:06.6150000

51 chunks Successful
TO_CHECK
"""

import os

from Deadline.Scripting import RepositoryUtils, JobUtils

VALID_COLOR = "#28a745"
ERROR_COLOR = "#dc3545"
WARNING_COLOR = "#ffc107"
PRIMARY_COLOR = "#007bff"
SECONDARY_COLOR = "#6c757d"
INFO_COLOR = "#17a2b8"
HIGHLIGHT_COLOR = INFO_COLOR


def __main__(*args):

    job_id = args[0]

    # Get the job's dispatcher
    job = RepositoryUtils.GetJob(job_id, True)

    # Get job's tasks, equivalent of chunks
    tasks = RepositoryUtils.GetJobTasks(job, True)

    statuses = []
    message = ""
    render_path = job.GetJobPluginInfoKeyValue("OutputDirectory")
    output_filename = job.GetJobPluginInfoKeyValue("OutputFilename")
    job_name = job.JobName

    if not render_path:
        render_path = os.path.dirname(output_filename)

    if output_filename:
        basename = output_filename.split('.', 1)[0]
    else:
        basename = os.path.basename(render_path).split('.', 1)[0]

    # Get job's process time and add it to message
    job_stats = JobUtils.CalculateJobStatistics(job, tasks)
    process_time = job_stats.TotalTaskRenderTime
    message += "Process time: {}\n".format(process_time)

    # Get the chunks statuses and add them to message
    for task in tasks.TaskCollectionTasks:
        status = task.TaskStatus
        if status == "Completed" and task.TaskErrorCount > 1:
            statuses.append("Warning")
        else:
            statuses.append(status)

    completed_count = statuses.count("Completed")
    warning_count = statuses.count("Warning")
    error_count = statuses.count("Failed")

    message += "<ul>"
    if job.JobFailedTasks:
        message += "<li> {} chunks <font style='color:{}'>" \
                   " <b> Completed with errors </b> <font/> " \
                   "<br/></li>".format(error_count, ERROR_COLOR)

    if completed_count:
        message += "<li> {} chunks <font style='color:{}'> <b> Successful </b> </font> <br/></li>" \
            .format(completed_count, VALID_COLOR)
    if warning_count:
        message += "<li> {} chunks <font style='color:{}'> <b> Completed with warnings </b> <font/> <br/></li>" \
            .format(warning_count, WARNING_COLOR)

    if error_count:
        message += "<li> {} chunks <font style='color:{}'>" \
                   " <b> Completed with errors </b> <font/> " \
                   "<br/></li>".format(error_count, ERROR_COLOR)

    if completed_count or warning_count or error_count:
        message += "</ul>"

    # Check for missing and empty frames
    total_frames = len(job.JobFramesList)

    # We need the base name of rendered frames to check for missing frames
    basename = basename.split(".", 1)[0].lower()
    try:
        rendered_frame_count = len([i for i in os.listdir(render_path) if i.lower().startswith(basename)])
    except OSError:
        rendered_frame_count = 0

    print("OUTPUT:")
    print(message)
    print()

    # Adapt production tracker task status
    if rendered_frame_count == 0:
        print("\nERROR: No frames found !")
    elif "CHECK FRAMES" in job_name:
        print("\nTO_CHECK")
    elif rendered_frame_count % total_frames == 0:  # multi pass = nb_pass x frames
        print("\nTO_CHECK")
    else:
        print("\nERROR: Wrong number of frames found: {}, Expected: x{}"
              .format(rendered_frame_count, total_frames))
