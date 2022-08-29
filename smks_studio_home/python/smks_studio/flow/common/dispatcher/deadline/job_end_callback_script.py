from Deadline.Scripting import *
from Deadline.Plugins import DeadlinePlugin


def __main__(job_plugin, *args):
    """
    :param DeadlinePlugin job_plugin:
    :param args:
    :return:
    """
    print("FINISHED", job_plugin, *args)
    job = job_plugin.getJob()
    print(job.GetJobExtraInfoKeyValue("job_end_callback_oid"))
