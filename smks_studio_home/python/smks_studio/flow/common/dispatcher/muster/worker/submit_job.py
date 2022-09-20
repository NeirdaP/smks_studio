def main(session, MClientAPI, MTemplateAPI, template_id, project_name, env, jobs, **global_parameters):
    import sys
    import json

    import utils

    jobs_id = []
    for job in jobs:
        parent_id = utils.ensure_folder_exists(session, job.get('job_folder_path', global_parameters.get('job_folder_path', [])))
        specific_params = global_parameters.get("specific_params", dict())
        specific_params.update(job.get("specific_params", dict()))
        jobs_id.append(utils.submit_job(
            session, template_id, project_name, job.get("env", global_parameters.get("env", env)), parent_id,
            job["job_name"], job["job_file"], job["job_output_folder"],
            job.get("project_path", global_parameters.get("project_path")),
            job.get("frames", global_parameters.get("frames")),
            job.get("priority", global_parameters.get("priority", 1)),
            job.get("packet_size", global_parameters.get("packet_size", 1)),
            job.get("pools", global_parameters.get("pools", "")),
            job.get("dept", global_parameters.get("dept", "")),
            job.get("paused", global_parameters.get("paused", True)),
            specific_params,
            job.get("extra", global_parameters.get("extra", "")),
            job.get("notes", global_parameters.get("notes", ""))
        ))
    sys.stdout.write(json.dumps(jobs_id))
