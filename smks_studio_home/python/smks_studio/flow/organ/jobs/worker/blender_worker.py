if __name__ == '__main__':
    import sys
    import os
    import logging

    logger = logging.getLogger('kabaret.worker.blender')

    for path in os.getenv("PYTHONPATH", "").split(";"):
        sys.path.append(path)
    from smks_studio.flow.organ.utils.python.install_env import install_blender_environment

    logger.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_blender_environment()

    from worker import execute_job

    import sys

    argv = sys.argv
    argv = argv[argv.index("--") + 1:]
    client_action_oid = argv[0]
    return_code = execute_job(client_action_oid, "BlenderWorker")


