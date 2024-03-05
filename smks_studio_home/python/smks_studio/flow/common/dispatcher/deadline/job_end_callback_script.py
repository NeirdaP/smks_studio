import os

from Deadline.Scripting import *
from Deadline.Plugins import DeadlinePlugin


def __main__(job_plugin, *args):
    """
    :param DeadlinePlugin job_plugin:
    :param args:
    :return:
    """
    import subprocess
    import json

    print("END", job_plugin, *args)
    job = job_plugin.GetJob()
    end_callback = job.GetJobExtraInfoKeyValue("job_end_callback_oid")

    if not end_callback:
        return

    smks_path = __file__.rsplit("smks_studio", 1)[0]
    try:
        smks_path = job.GetJobPluginInfoKeyValue("SmksPythonPath")
    except Exception as e:
        print(e)

    python_env = os.environ.copy()
    python_env["PYTHONPATH"] = smks_path
    cluster_args = job_plugin.GetPluginInfoEntryWithDefault(
        "KabaretClusterArgs", '["", "", "", "", "", ""]'
    )
    cluster_args = json.loads(cluster_args)
    print("AAAAAAAAAAAAAAA")
    print(cluster_args)
    python_env.update(dict(
        KABARET_HOST=cluster_args[0],
        KABARET_PORT=cluster_args[1],
        KABARET_CLUSTER_NAME=cluster_args[2],
        KABARET_DB=cluster_args[3],
        KABARET_USERNAME=args[4] if len(cluster_args) > 4 else "",
        KABARET_PASS=cluster_args[5] if len(cluster_args) > 5 else "",
    ))

    python_dir = os.getenv("PYTHON3DIR", "C:/software/Python3KBR")
    if not os.path.isdir(python_dir):
        python_dir = r"R:\third_party\Python3KBR"

    args = [
        "{}/{}".format(python_dir, "python"), "-m",
        "smks_studio.bash.execute_flow_method",
        end_callback, json.dumps([job.JobId])
    ]

    try:
        subprocess.check_call(args, env=python_env, cwd=os.path.expanduser("~"))
    except Exception as e:
        print(e)
        job_plugin.LogWarning(str(e))
