'''

    Batch configuration tools.
    
    This can be used in you init.py

'''
import os

import nuke #@UnresolvedImport


def saveScriptWithTruncate(filename=None):
    print("############# SAVE:", filename)
    path = filename or nuke.root()['name'].value()
    print("          truncating", path)
    with open(path, 'wb'):
        pass
    return nuke._original_scriptSave(filename)


def generic_init():
    from smks_studio.flow.organ.utils.python.install_env import install_maya_python_environment

    print "-" * 6 + " SMKS INITIALISATION " + "-" * 6

    install_maya_python_environment()

    
    print('Adding gizmos path')
    nuke.pluginAddPath(os.path.normpath(__file__+'/../../../gizmos'))

    # import smks_studio.flow.organ.organ_procs.nuke.settings
    # smks_studio.flow.organ.organ_procs.nuke.settings.install()
    print('!!!! SETTINGS DISABLED FOR NOW !!!')
        
    print('Hooking script save for ReVersion')
    nuke._original_scriptSave = nuke.scriptSave
    nuke.scriptSave = saveScriptWithTruncate
    print('Ok.')
    
    from .. import smks_nodes
    smks_nodes.install()
