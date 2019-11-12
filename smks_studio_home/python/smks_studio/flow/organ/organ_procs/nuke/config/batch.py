'''

    Batch configuration tools.
    
    This can be used in you init.py

'''
import os

import nuke  #@UnresolvedImport


def saveScriptWithTruncate(filename=None):
    path = filename or nuke.root()['name'].value()
    with open(path, 'wb'):
        pass
    return nuke._original_scriptSave(filename)


def generic_init():
    from smks_studio.flow.organ.utils.python.install_env import install_maya_python_environment

    install_maya_python_environment()

    nuke.pluginAddPath(os.path.normpath(__file__+'/../../../gizmos'))

    # import smks_studio.flow.organ.organ_procs.nuke.settings
    # smks_studio.flow.organ.organ_procs.nuke.settings.install()

    nuke._original_scriptSave = nuke.scriptSave
    nuke.scriptSave = saveScriptWithTruncate

    from .. import smks_nodes
    smks_nodes.install()
