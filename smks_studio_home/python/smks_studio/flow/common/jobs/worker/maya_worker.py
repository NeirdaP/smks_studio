from __future__ import print_function


if __name__ == '__main__':
    import sys
    import os
    import logging
    import traceback

    logger = logging.getLogger('kabaret.smks_studio.maya')
    try:
        import maya.standalone; maya.standalone.initialize()  # NB: this must be done before anything else:
    except:
        error_msg = ['--------- ERROR Initializing MAYA ---------',
                     traceback.format_exc(),
                     '-------------------------------------------']
        logger.error('\n'.join(error_msg))
        print('\n'.join(error_msg))
        print(sys.executable, "\n".join("%s=%s" % (key, value) for key, value in os.environ.items()))
        raise Exception('Error Initializing Maya. Did you use mayapy.exe?!?')

    # init pymel, DO NOT REMOVE THIS SHIT because it reset the scene if you import during the process
    import pymel.core

    from smks_studio.utils.python.install_env import install_maya_python_environment

    logger.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_maya_python_environment()

    from smks_studio.flow.common.dcc_scripts.maya.process.startup import unload_useless_plugins
    from worker import execute_job

    unload_useless_plugins()

    args = sys.argv[1:]
    client_action_oid = args[0]
    return_code = execute_job(client_action_oid, "MayaWorker")

    try:
        maya.standalone.uninitialize()  # Does not exit in Maya2015
    except AttributeError:
        pass
    exit(return_code)

