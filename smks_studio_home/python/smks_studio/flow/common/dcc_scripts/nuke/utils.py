# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import nuke
logger = None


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


def backdrop_children(backdrop, type=None):
    rect = [backdrop["xpos"].getValue(), backdrop["ypos"].getValue(),
            backdrop["bdwidth"].getValue(), backdrop["bdheight"].getValue()]
    rect[2] += rect[0]
    rect[3] += rect[1]

    children = []
    nodes = nuke.allNodes(type) if type else nuke.allNodes()
    for child in nodes:
        point = child["xpos"].getValue(), child["ypos"].getValue()
        if rect[0] < point[0] < rect[2] and rect[1] < point[1] < rect[3]:
            children.append(child)
    return children


def save_file(scene_path):

    nuke.scriptSave(scene_path)
