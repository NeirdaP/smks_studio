from __future__ import print_function


if __name__ == '__main__':
    import sys
    import os
    import logging
    import nuke

    from smks_studio.utils.python.install_env import install_maya_python_environment

    for nuke_path in os.environ.get("NUKE_PATH", "").split(';'):
        init_file = os.path.join(nuke_path, 'init.py')
        if os.path.isfile(init_file) and 'smks_studio' in init_file:
            print("Exec: %s" % init_file)
            context = locals()
            context['__file__'] = os.path.abspath(init_file)
            try:
                exec(open(os.path.join(nuke_path, 'init.py')).read(), context)
            except:
                import traceback
                traceback.print_exc()

    logger = logging.getLogger('kabaret.worker.maya')
    logger.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_maya_python_environment()

    from worker import execute_job

    args = sys.argv[1:]
    client_action_oid = args[0]
    return_code = execute_job(client_action_oid, "NukeWorker")
    exit(return_code)
