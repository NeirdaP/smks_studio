"""
Utils to run a script with nuke
"""

import os

SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"


def run_script_with_nuke(nuke, script, script_args):
    """
    Run nuke with a light worker and an environment configuration for the license management
    :param nuke: nuke executable path
    :param script: python script to run
    :param script_args: script arguments
    """
    import subprocess
    nuke_env = os.environ.copy()
    nuke_env["foundry_LICENSE"] = "4101@supafarm01"
    process = subprocess.Popen([nuke, '--safe', '-V', '2', '-t', __file__, script] + script_args,
                               env=nuke_env)
    return process


if __name__ == '__main__':
    import sys
    from smks_studio.utils.python.install_env import install_nuke_python_environment

    # install python env to get packages to have for running smks_studio
    install_nuke_python_environment()
    import six

    script_path = sys.argv[1]

    exception = None
    return_code = 0
    sys.argv = sys.argv[1:]
    with open(script_path) as fp:
        script_code = fp.read()

    try:
        six.exec_(
            script_code,
            dict(  # globals
                __name__="__main__",
                __file__=script_path
            ),
            dict()  # locals
        )
    except SystemExit as e:
        return_code = e.code
    except Exception as e:
        exception = e

    if exception:
        raise exception
    exit(return_code)
