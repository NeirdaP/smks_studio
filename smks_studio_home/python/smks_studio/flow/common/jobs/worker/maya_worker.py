from __future__ import print_function


def maya_init():
    """
    userSetup.py is not executed in Maya2022 due to safe parameter
    See: https://forums.autodesk.com/t5/maya-programming/mayapy2-not-running-usersetup-py-files-from-pythonpath/td-p/10282099
    """

    try:   # NB: this must be done before anything else:
        import maya.standalone; maya.standalone.initialize()
    except:
        error_msg = ['--------- ERROR Initializing MAYA ---------',
                     traceback.format_exc(),
                     '-------------------------------------------']
        logger.error('\n'.join(error_msg))
        print('\n'.join(error_msg))
        print(sys.executable, "\n".join("%s=%s" % (key, value) for key, value in os.environ.items()))
        raise Exception('Error Initializing Maya. Did you use mayapy.exe?!?')

    import maya.app.startup.basic
    import maya.cmds as cmds
    # init pymel, DO NOT REMOVE THIS SHIT because it reset the scene
    # if you import during the process
    import pymel.core

    if int(cmds.about(version=True)) >= 2022:
        cmds.optionVar(iv=('SafeModeExecUserSetupScript', 1))
        maya.app.startup.basic.executeUserSetup()


if __name__ == '__main__':
    import sys
    import os
    import logging
    import traceback
    import maya.cmds as cmds
    import maya.standalone


    logger = logging.getLogger('kabaret.smks_studio.maya')
    maya_init()

    from smks_studio.utils.python.install_env import install_maya_python_environment

    logger.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_maya_python_environment()

    from smks_studio.flow.common.dcc_scripts.maya.utils import unload_useless_plugins
    from worker import execute_job

    unload_useless_plugins()

    for plugin in ['AbcImport', 'AbcExport', 'cgfxShader']:
        if not maya.cmds.pluginInfo(plugin, loaded=True, q=True):
            maya.cmds.loadPlugin(plugin)

    args = sys.argv[1:]
    client_action_oid = args[0]
    return_code = execute_job(client_action_oid, "MayaWorker")

    try:
        maya.standalone.uninitialize()  # Does not exit in Maya2015
    except AttributeError:
        pass
    exit(return_code)

