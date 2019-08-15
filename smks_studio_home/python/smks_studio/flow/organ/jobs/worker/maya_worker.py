from __future__ import print_function


if __name__ == '__main__':
    import sys
    try:
        import maya.standalone; maya.standalone.initialize()  # NB: this must be done before anything else:
    except:
        print('--------- ERROR Initializing MAYA ---------')
        import traceback
        traceback.print_exc()
        print('-------------------------------------------')
        raise Exception('Error Initializing Maya. Did you use mayapy.exe?!?')

    from smks_studio.flow.organ.utils.python.install_env import install_maya_python_environment
    from organ_worker import execute_job

    print("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_maya_python_environment()

    args = sys.argv[1:]
    client_action_oid = args[0]
    return_code = execute_job(client_action_oid, "MayaWorker")

    try:
        maya.standalone.uninitialize()  # Does not exit in Maya2015
    except AttributeError:
        pass
    exit(return_code)

