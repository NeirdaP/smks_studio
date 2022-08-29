# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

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

def get_inputs(node):
    """
    Get all the inputs nodes
    :param node:
    :return: List of inputs node 
    """
    # node_inputs = node.dependencies() This function didn't give the input number
    inputs_number = node.inputs()
    input_list = dict()
    for i in range(inputs_number):
        input_list[i] = node.input(i).name()
    return input_list

def replace_node(old_node, new_node, messager=None):
    """
    This function will replace an existing nuke node by an other given one.
    /!\ The "new_node" will keep his current input so the order of inputs can change compare  to the "old_node" /!\
    :param old_node: Nuke node that will be replaced
    :param new_node: Nuke node that will replace the old one
    :param keep_old_input: If false the new_node will loose all his original input (but
    :return: The new_node object
    """
    # Check if they are in the same class
    if not old_node.Class() == new_node.Class():
        messager("You're trying to replace a node %s by a node %s be carefull" % (old_node.Class(), new_node.Class()))
    else:
        inputs_already_here = get_inputs(new_node)
        if inputs_already_here:
            messager("%s already had inputs, the input of %s will be set in different order" %
                     (new_node.name(), old_node.name())
                     )
        for i in range(old_node.inputs()):
            # This will add the inputs of old_node to the new_node
            new_node.setInput(len(inputs_already_here) + i, old_node.input(i))
        nuke.delete(old_node)
    return new_node


def import_template(template_path, shot=None, sequence=None, film=None, namespace='', messager=None):
    """
    This function will import a Nuke template inside the current scene.	if param shot,sequence and film are given,
    it will try to replace all read node by similar files in the project.
    :param template_path: Path of the Nuke template script scene
	:param shot: current Kabaret shot
	:param sequence: current Kabaret sequence
	:param film: current Kabaret film
	:param namespace:
    :param messager:
    :return: The selected nodes
    """
    messager = messager or print_message

    messager("Import %s" % template_path)
    nuke.nodePaste(template_path)

    # Here if we already have an Out nodes it will create bugs so we replace Out1 imported by the current Out
    if nuke.exists('Out1'):
        imported_out = nuke.toNode('Out1')  # Todo: Make it stronger
        if not nuke.exists('Out'):
            messager("No original Out node was found but Out1 has been created, check your comp")
        else:
            current_out = nuke.toNode('Out')
            replace_node(old_node=imported_out, new_node=current_out, messager=messager)

    if shot and sequence and film:
        # Replace exr in read node by exr of the current shot
        first_frame = shot.montage.first.get()

        all_reads = [x for x in nuke.allNodes() if x.Class() == "Read"]  # Maybe add recurseGroups=True option later
        for read in all_reads:
            old_path = read['file'].value()
            # Warning : this part of the code can be broke if the nomenclature change too much
            splitted_path = old_path.split('/')

            if len(splitted_path) != 12:
                read['disable'].setValue(True)  # Probably a background
            else:
                film_name = film.name()
                sequence_name = sequence.name()
                shot_name = shot.name()
                long_name = "_".join((film_name, sequence_name, shot_name))
                old_long_name = "_".join((splitted_path[5], splitted_path[6], splitted_path[7]))

                splitted_path[2] = film.root().project().name()
                splitted_path[5] = film_name
                splitted_path[6] = sequence_name
                splitted_path[7] = shot_name

                # The folder will have this nomenclature : VALID=FV_401_S003_P130-lighting-Render_GOMBOC_ID
                splitted_path[10] = splitted_path[10].replace(old_long_name, long_name)
                # The file will have this nomenclature : FV_401_S003_P130-lighting-Render_GOMBOC_ID.%04d.exr'
                splitted_path[11] = splitted_path[11].replace(old_long_name, long_name)
                new_path = os.path.join(splitted_path[0] + os.path.sep, *splitted_path[1:])

                # Check if the first frame exist by replacing the string format
                real_path = os.path.realpath(new_path % first_frame)

                if not os.path.isfile(real_path) and new_path:
                    messager("%s is not found, %s node has been disabled" % (new_path, read.name()))
                    read['disable'].setValue(True)
                else:
                    messager("%s has been set to %s node " % (new_path, read.name()))
                    read["file"].setValue(new_path.replace("\\", "/"))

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


def open_scene(scene_path):
    nuke.scriptOpen(scene_path)


def save_scene(scene_path=None):
    nuke.scriptSave(scene_path)


def repath_paths(to_replace_path, replacing_path):
    nodes = nuke.allNodes('Read')
    for node in nodes:
        new_path = os.path.abspath(node['file'].value()).replace(to_replace_path, replacing_path)
        node['file'].setValue(new_path.replace('\\', '/'))


def set_enum_value(nuke_knob, value, case_sensitive=False):
    if not case_sensitive:
        value = value.upper()
    for enum_item in reversed(nuke_knob.values()):
        if (case_sensitive and value in enum_item) \
                or (not case_sensitive and value in enum_item.upper()):
            enum_item = enum_item.split('\t', 1)[0]
            nuke_knob.setValue(enum_item)
            return enum_item
    raise ValueError("Cannot find {} in {}".format(value, nuke_knob))


def set_blender_filmic_colorspace():
    """
    Set colorspace for matching with Blender
    Author: Lam Te Thanh
    """
    nuke.root()["colorManagement"].setValue('OCIO')
    nuke.root()["OCIO_config"].setValue('custom')
    nuke.root()["customOCIOConfigPath"].setValue('L:/OCIO/filmic-blender-dev-extra/config_02.ocio')
    nuke.root()["workingSpaceLUT"].setValue('0.0')  # Linear
    nuke.root()["monitorLut"].setValue('1.0')  # sRGB EOTF
    nuke.root()["int8Lut"].setValue('2.0')  # sRGB EOTF
    nuke.root()["int16Lut"].setValue('2.0')  # sRGB EOTF
    nuke.root()["logLut"].setValue('1.0')  # Filmic Log Encoding
    nuke.root()["floatLut"].setValue('0.0')  # Linear


def add_on_script_load(function):
    """
    Native function addOnScriptLoad of nuke
    """
    nuke.addOnScriptLoad(function)
