"""
Script which returns the path of given jobs ids (/BurrowTest/Lighting/P001/loul.blend (V001) FX)
"""


def main(session, MClientAPI, MTemplateAPI, jobs):
    import sys
    import json
    import utils

    paths = []
    for job_id in jobs:
        job = MClientAPI.MJob()
        err = MClientAPI.GetJob(session, job, job_id)
        if err.getErrorCode() != 0:
            MClientAPI.Disconnect(session)
            raise Exception("Cannot find job {}: {}".format(job_id, err.getDescription()))
        paths.append('/'.join(utils.get_job_path(session, job)))
    sys.stdout.write(json.dumps(paths))
