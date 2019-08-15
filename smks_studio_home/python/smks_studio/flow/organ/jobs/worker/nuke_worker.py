from __future__ import print_function


if __name__ == '__main__':
    import sys

    from smks_studio.flow.organ.utils.python.install_env import install_maya_python_environment

    print("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_maya_python_environment()

    from worker import execute_job

    args = sys.argv[1:]
    client_action_oid = args[0]
    return_code = execute_job(client_action_oid, "NukeWorker")

    exit(return_code)
