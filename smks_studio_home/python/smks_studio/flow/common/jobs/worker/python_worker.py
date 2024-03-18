from __future__ import print_function


if __name__ == '__main__':
    import sys
    import logging

    from smks_studio.utils.python.install_env import install_standalone_python_environment

    logging.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_standalone_python_environment(gui=False)

    from worker import execute_job

    args = sys.argv[1:]
    client_action_oid = args[0]
    return_code = execute_job(client_action_oid)
    exit(return_code)
