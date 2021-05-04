# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import nuke


def print_message(*args):
    global logger
    if logger is None:
        logger = logging.getLogger('kabaret.smks_studio.nuke')
    logger.debug(' '.join(str(a) for a in args))


def get_leafs(node, leafs, visited=None):
    if visited is None:
        visited = set()
    if node in visited:
        return
    visited.add(node)

    outputs = node.dependent(nuke.INPUTS)
    if not outputs:
        leafs.add(node)
    else:
        for output in outputs:
            get_leafs(output, leafs, visited)


def import_file(scene_path, namespace='', messager=None):
    messager = messager or print_message

    messager("Import %s" % scene_path)
    nuke.nodePaste(scene_path)
    return nuke.selectedNodes()
