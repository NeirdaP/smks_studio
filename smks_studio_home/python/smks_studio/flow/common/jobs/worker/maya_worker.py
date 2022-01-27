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

    import pymel.core  # init pymel
    from smks_studio.utils.python.install_env import install_maya_python_environment

    logger.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_maya_python_environment()

    print("UNLOAD plugins")
    for plugin in maya.cmds.pluginInfo(listPluginsPath=True, q=True):
        if any(name in plugin for name in ('Bifrost', 'hairPhysical', 'MASH', 'game', 'Arnold', 'sceneAssembly')):
            print("UNLOAD {}".format(plugin))
            maya.cmds.pluginInfo(plugin, e=True, autoload=False)
            maya.cmds.unloadPlugin(plugin, force=True)

    from worker import execute_job

    args = sys.argv[1:]
    client_action_oid = args[0]
    return_code = execute_job(client_action_oid, "MayaWorker")

    try:
        maya.standalone.uninitialize()  # Does not exit in Maya2015
    except AttributeError:
        pass
    exit(return_code)

