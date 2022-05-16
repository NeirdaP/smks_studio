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


def ensure_selected_write_node_enabled():
    """
    Ensure that the selected write nodes in the submit parameters are correctly enable
    """
    for write_node in nuke.allNodes('Write'):
        render_path = os.environ.get("SMKS_RENDER_OUT_PATH_{}".format(write_node.name()))
        if render_path:
            if write_node['disable'].getValue():
                print(write_node.name(), " has been force to be enable because "
                                         "it was selected in the Submit parameters")
                write_node['disable'].setValue(0)


def generic_init():
    from smks_studio.utils.python.install_env import install_maya_python_environment
    from .. import smks_nodes

    install_maya_python_environment()

    nuke.pluginAddPath(os.path.normpath(__file__+'/../../../gizmos'))
    nuke._original_scriptSave = nuke.scriptSave
    nuke.scriptSave = saveScriptWithTruncate

    nuke.addOnScriptLoad(ensure_selected_write_node_enabled)

    smks_nodes.install()


