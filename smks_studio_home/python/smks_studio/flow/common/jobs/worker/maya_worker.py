from __future__ import print_function


def patch_user_setup_exec():
    """
    userSetup.py is not executed in Maya2022 due to safe parameter
    See: https://forums.autodesk.com/t5/maya-programming/mayapy2-not-running-usersetup-py-files-from-pythonpath/td-p/10282099
    """
    import maya.app.commands

    orig_process_command_list = maya.app.commands.processCommandList

    def new_process_command_list():
        orig_process_command_list()
        import maya.cmds as cmds2
        cmds2.optionVar(iv=('SafeModeExecUserSetupScript', 1))

    # Patch the method
    maya.app.commands.processCommandList = new_process_command_list


if __name__ == '__main__':
    import sys
    import os
    import logging
    import traceback

    logger = logging.getLogger('kabaret.smks_studio.maya')

    try:
        patch_user_setup_exec()

        import maya.standalone

        logger.info("Initializing Maya Standalone...")
        maya.standalone.initialize()  # NB: this must be done before anything else:
    except:
        error_msg = ['--------- ERROR Initializing MAYA ---------',
                     traceback.format_exc(),
                     '-------------------------------------------']
        logger.error('\n'.join(error_msg))
        print('\n'.join(error_msg))
        print(sys.executable, "\n".join("%s=%s" % (key, value) for key, value in os.environ.items()))
        raise Exception('Error Initializing Maya. Did you use mayapy.exe?!?')

    # init pymel, DO NOT REMOVE THIS SHIT because it reset the scene if you import during the process
    # noinspection PyUnresolvedReferences
    import pymel.core

    logger.info("Maya Standalone initialized successfully!")

    from smks_studio.utils.python.install_env import install_maya_python_environment

    logger.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_maya_python_environment()

    from smks_studio.flow.common.dcc_scripts.maya.process.startup import unload_useless_plugins
    from worker import execute_job

    unload_useless_plugins()

    args = sys.argv[1:]
    client_action_oid = args[0]

    logger.info("Executing action OID: {}...".format(client_action_oid))
    return_code = execute_job(client_action_oid, "MayaWorker")

    try:
        maya.standalone.uninitialize()  # Does not exit in Maya2015
    except AttributeError:
        pass

    exit(return_code)
