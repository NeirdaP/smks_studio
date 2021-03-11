import os
import subprocess


def execute_mayapy(mayapy, execution_script, env_dict=None, show_console=False):
    import re
    from smks_studio.flow.common.jobs.worker import worker
    import smks_studio

    command_args = [mayapy, '-c', '''
import maya.standalone
maya.standalone.initialize()
from smks_studio.utils.python.install_env import install_maya_python_environment
install_maya_python_environment()
''' + execution_script]

    shell = False
    if show_console:
        command_args = ['start', '/W', '/min', 'cmd', '/C'] + command_args  # use /K instead of /C to keep shell open ?
        shell = True

    if env_dict is None:
        env_dict = dict()
    env_dict.update(os.environ)

    python_path = []
    python_dir = os.path.dirname(re.__file__)
    for path in env_dict.get("PYTHONPATH", '').split(';'):
        if path not in python_dir and not 'python3' in path.lower():  # sad tweak sorry
            python_path.append(path)

    python_path.append(os.path.dirname(os.path.dirname(smks_studio.__file__)))
    python_path.append(os.path.dirname(worker.__file__))

    env_dict["PYTHONPATH"] = ';'.join(python_path)

    _process = subprocess.Popen(command_args, shell=shell, env=env_dict, cwd=os.path.dirname(mayapy))

    return _process
