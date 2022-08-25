import logging
import os.path
import re
import subprocess

JOB_ID_REGEX = r'JobID=(\w+)'
JOB_ID_MATCHER = None

JOB_NAME_REGEX = r'JobName=(\w+)'
JOB_NAME_MATCHER = None


def submit_job(deadline_client_path, job_file, plugin_file):
    out = subprocess.check_output([
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        job_file, plugin_file
    ], stderr=subprocess.STDOUT)
    return out


def fetch_pools(deadline_client_path):
    out = subprocess.check_output([
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        "-GetPoolNames"
    ], stderr=subprocess.STDOUT)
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
    out = subprocess.check_output(arguments, stderr=subprocess.STDOUT)
    out = out.decode()
    logging.getLogger("kabaret.smks_studio.deadline").debug(out)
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
    out = subprocess.check_output(arguments, stderr=subprocess.STDOUT)
    out = out.decode()
    logging.getLogger("kabaret.smks_studio.deadline").debug(out)
    return JOB_NAME_MATCHER.findall(out)


def fetch_groups(deadline_client_path):
    out = subprocess.check_output([
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        "-GetGroupNames"
    ], stderr=subprocess.STDOUT)
    return [group.replace('\r', '').strip() for group in out.decode().split('\n') if group]


def ensure_pool_exists(deadline_client_path, pool_name):
    out = subprocess.check_output([
        os.path.join(deadline_client_path, "bin", "deadlinecommand"),
        "-AddPool", pool_name
    ], stderr=subprocess.STDOUT)
    logging.getLogger("kabaret.smks_studio.deadline").debug(out.decode())
