# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import nuke
logger = None


def get_nuke():
    return nuke


def get_node(node_name):
    return nuke.toNode(node_name)


def all_nodes(node_type='*'):
    return nuke.allNodes(node_type)


def add_on_create(callback, node_type='*'):
    nuke.addOnCreate(callback, nodeClass=node_type)


def remove_on_create(callback, node_type='*'):
    nuke.removeOnCreate(callback, nodeClass=node_type)


def clear_script():
    nuke.scriptClear()


def set_range(first, last):
    nuke.root()['first_frame'].setValue(first)
    nuke.root()['last_frame'].setValue(last)


def create_read(path, frame_range=(0, 0)):
    read = nuke.nodes.Read()
    read['file'].setValue(path)
    if frame_range[1] > frame_range[0]:
        read['first'].setValue(int(frame_range[0]))
        read['last'].setValue(int(frame_range[1]))
    return read


def create_viewer(name='Viewer', input=None):
    v = nuke.nodes.Viewer(name=name)
    if input:
        v.setInput(0, input)
    v['viewerProcess'].setValue(nuke.root()["monitorLut"].value().split('/', 1)[-1])
    return v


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

def replace_node(old_node, new_node, messager=None):
    """
    This function will replace an existing nuke node by an other given one.
    /!\ The "new_node" will keep his current input so the order of inputs can change compare  to the "old_node" /!\
    :param old_node: Nuke node that will be replace
    :param new_node: Nuke node that will replace the old one
    :param keep_old_input: If false the new_node will loose all his original input (but
    :return: The new_node object
    """
    # Check if they exist
    # Check if they are in the same class

    return new_node


def import_template(scene_path, namespace='', messager=None):
    messager = messager or print_message

    messager("Import %s" % scene_path)
    nuke.nodePaste(scene_path)

    # Here if we already have an Out nodes it will create bugs so we replace Out1 imported by the current Out
    imported_out = nuke.toNode('Out1')  # Todo: Make it stronger
    current_out = nuke.toNode('Out')
    replace_node(old_node=imported_out, new_node=current_out)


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
