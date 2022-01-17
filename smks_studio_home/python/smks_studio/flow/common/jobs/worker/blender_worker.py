if __name__ == '__main__':
    import sys
    import logging
    import os

    from worker_utils import install_smks_studio
    install_smks_studio()

    logger = logging.getLogger('kabaret.worker.blender')

    for path in os.getenv("PYTHONPATH", "").split(";"):
        if path in sys.path:
            break  # sys.path already contains PYTHONPATH path
        sys.path.append(path)

    from smks_studio.utils.python.install_env import install_blender_environment

    logger.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_blender_environment()

    from worker import execute_job

    import sys

    argv = sys.argv
    argv = argv[argv.index("--") + 1:]
    client_action_oid = argv[0]
    return_code = execute_job(client_action_oid, "BlenderWorker")

    exit(return_code)
