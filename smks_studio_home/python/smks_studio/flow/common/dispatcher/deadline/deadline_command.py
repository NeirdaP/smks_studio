import logging
import os.path
import re
import subprocess
import sys

JOB_ID_REGEX = r'JobID=(\w+)'
JOB_ID_MATCHER = None

JOB_NAME_REGEX = r"JobName=([\w\ /\(\)\-\.]+)"
JOB_NAME_MATCHER = None

LOGGER = logging.getLogger("kabaret.smks_studio.deadline")


def submit_job(deadline_client_path, job_file, plugin_file):
    out = subprocess.check_output([
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        job_file, plugin_file
    ], stderr=subprocess.STDOUT)
    return out


def default_subprocess_options():
    popen_kwargs = dict()
    if sys.platform == "win32":
        # This hides the console window if pythonw.exe is used
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        popen_kwargs["startupinfo"] = startupinfo
    return popen_kwargs


def fetch_pools(deadline_client_path):
    out = subprocess.check_output([
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        "-GetPoolNames"
    ], stderr=subprocess.STDOUT, **default_subprocess_options())
    return [pool.replace('\r', '').strip() for pool in out.decode().split('\n')]


def submit_jobs(deadline_client_path, job_files):
    """
    :param deadline_client_path:
    :param list[tuple[str, str]] job_files:
    :return: list[str] list of jobs ids
    """
    global JOB_ID_MATCHER

    if not JOB_ID_MATCHER:
        JOB_ID_MATCHER = re.compile(JOB_ID_REGEX)

    arguments = [
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        "-SubmitMultipleJobs"
    ]
    for job_file, plugin_file in job_files:
        arguments += ["-job", job_file, plugin_file]

    try:
        out = subprocess.check_output(
            arguments, stderr=subprocess.STDOUT, **default_subprocess_options()
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError("Error when submitting job: \n{}".format(e.output))
    out = out.decode()
    LOGGER.debug(out)
    return JOB_ID_MATCHER.findall(out)


def get_jobs_names(deadline_client_path, jobs_ids):
    global JOB_NAME_MATCHER

    if not JOB_NAME_MATCHER:
        JOB_NAME_MATCHER = re.compile(JOB_NAME_REGEX)

    arguments = [
        os.path.join(deadline_client_path, "bin", "deadlinecommand"), "--GetJob",
        ','.join(jobs_ids), "True"
    ]

    # for job_file, plugin_file in job_files:
    #     arguments += ["-job", job_file, plugin_file]
    out = subprocess.check_output(
        arguments, stderr=subprocess.STDOUT, **default_subprocess_options()
    )
    out = out.decode()
    LOGGER.debug(out)
    return JOB_NAME_MATCHER.findall(out)


def execute_script(deadline_client_path, script, args):
    global JOB_NAME_MATCHER

    if not JOB_NAME_MATCHER:
        JOB_NAME_MATCHER = re.compile(JOB_NAME_REGEX)

    arguments = [
                    os.path.join(deadline_client_path, "bin", "deadlinecommand"), "-ExecuteScriptNoGui",
                    script
                ] + args

    # for job_file, plugin_file in job_files:
    #     arguments += ["-job", job_file, plugin_file]
    env = os.environ.copy()
    env["PYTHONPATH"] = ""
    process = subprocess.Popen(
        arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        env=env, **default_subprocess_options()
    )
    return_code = process.returncode
    out = process.stdout.read().decode().strip()
    return return_code, out


def fetch_groups(deadline_client_path):
    out = subprocess.check_output(
        [
            os.path.join(deadline_client_path, "bin", "deadlinecommand"),
            "-GetGroupNames"
        ], stderr=subprocess.STDOUT, **default_subprocess_options()
    )
    return [group.replace('\r', '').strip() for group in out.decode().split('\n') if group]


def ensure_pool_exists(deadline_client_path, pool_name):
    result = subprocess.run(
        [
            os.path.join(deadline_client_path, "bin", "deadlinecommand"),
            "-AddPool", pool_name
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        **default_subprocess_options()
    )
    LOGGER.debug(result.stdout.decode())
    LOGGER.debug(result.stderr.decode())


def ensure_group_exists(deadline_client_path, group_name):
    result = subprocess.run(
        [
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        "-AddGroup", group_name
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, **default_subprocess_options()
    )
    LOGGER.debug(result.stdout.decode())
    LOGGER.debug(result.stderr.decode())


def get_machines_in_group_and_pool(deadline_client_path, group, pool):
    groups = subprocess.check_output([
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        "-GetSlaveNamesInGroup", group
    ], stderr=subprocess.STDOUT, **default_subprocess_options())
    pools = subprocess.check_output([
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        "-GetSlaveNamesInPool", pool
    ], stderr=subprocess.STDOUT, **default_subprocess_options())

    g = set(groups.decode().replace('\r', '').split('\n'))
    p = set(pools.decode().replace('\r', '').split('\n'))

    LOGGER.debug(str(g))
    LOGGER.debug(str(p))
    machines = p.intersection(g)
    return machines


def get_job_output_folder(deadline_client_path, jobs_id):
    raise NotImplementedError()


def get_job_attribute(deadline_client_path, jobs_id, attribute):
    arguments = [
        os.path.join(deadline_client_path, "bin", "deadlinecommand"), "-GetJobPluginInfoKeyValue",
        jobs_id, attribute
    ]

    out = subprocess.check_output(
        arguments, stderr=subprocess.STDOUT, **default_subprocess_options()
    )
    out = out.decode().strip()
    logging.getLogger("kabaret.smks_studio.deadline").debug(out)
    return out


def get_job_key_value(deadline_client_path, jobs_id, key):
    arguments = [
        os.path.join(deadline_client_path, "bin", "deadlinecommand"), "-GetJobExtraInfoKeyValue",
        jobs_id, key
    ]

    out = subprocess.check_output(
        arguments, stderr=subprocess.STDOUT, **default_subprocess_options()
    )
    out = out.decode().strip()
    logging.getLogger("kabaret.smks_studio.deadline").debug(out)
    return out
