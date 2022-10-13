import logging

import bpy
import json

from smks_studio.flow.common.dcc_scripts.blender.shading import get_nodes, find_material_output_node
from smks_studio.flow.common.dcc_scripts.blender import utils


def create_aov(aov_name, view_layer=None):
    if bpy.context.scene.render.engine != 'CYCLES':
        print("Render engine must be Cycles")
        bpy.context.scene.render.engine = "CYCLES"

    if not view_layer:
        view_layer = bpy.context.scene.view_layers[0]

    aov = view_layer.aovs.add()
    aov.name = aov_name
    print("Create AOV {}".format(aov.name))

    return aov


def assign_aov(aov_name, objects=None, aov_library_file=None):
    """
    assign a custom aov on objects materials

    Args:
        aov_name (string): the name of the custom AOV to create and get from a library file
        objects (list): list of blender objects that need the AOV shader
        aov_library_file (string): the .blend where the AOV shader's node_tree is stocked
    """
    from . import shading

    if bpy.context.scene.render.engine != 'CYCLES':
        print("Render engine must be Cycles")
        bpy.context.scene.render.engine = "CYCLES"

    for view_layer in bpy.context.scene.view_layers:
        if view_layer.aovs.get(aov_name):
            continue
        create_aov(aov_name, view_layer=view_layer)

    aov_exists = False

    if aov_name in bpy.data.node_groups:
        if not len(bpy.data.node_groups[aov_name].nodes):
            bpy.data.node_groups.remove(bpy.data.node_groups[aov_name])
        else:
            aov_exists = True

    if not aov_exists:
        with bpy.data.libraries.load(filepath=aov_library_file, link=False) as (data_src, data_dst):
            data_dst.node_groups = [aov_name]

    if not bpy.data.node_groups.get(aov_name):
        raise ValueError("the custom aov %s does not exists in %s" % (aov_name, aov_library_file))

    if objects:
        materials_to_aov = [slot.material for obj in objects for slot in obj.material_slots]
    else:
        materials_to_aov = bpy.data.materials

    for mat in materials_to_aov:
        node_tree = mat.node_tree

        if not node_tree:
            continue

        posx = 0
        posy = 0
        output_node, links = find_material_output_node(mat)
        if output_node:
            posx = output_node.location[0]
            posy = output_node.location[1]

        # create the node group
        aov_node_group = node_tree.nodes.new("ShaderNodeGroup")
        aov_node_group.node_tree = bpy.data.node_groups.get(aov_name)
        aov_node_group.location = (posx - 200, posy + 200)

        aov_output = shading.get_nodes(node_tree, node_type=bpy.types.ShaderNodeOutputAOV,
                                       attr='name', value=aov_name)
        if not aov_output:
            aov_output = node_tree.nodes.new("ShaderNodeOutputAOV")
        elif isinstance(aov_node_group, list):
            aov_output = aov_node_group[0]
        # create the output aov node
        aov_output.name = aov_name
        aov_output.location = (posx, posy + 200)

        if aov_node_group.outputs and aov_output.inputs:
            node_tree.links.new(aov_node_group.outputs[0], aov_output.inputs[0])


def apply_render_settings_from_json_file(json_path, create_comp_tree=True):
    """
    use a json file to set render setting, aov, etc.

    Args:
       json_path (string): filepath of the json containing all attributes to set
    """
    with open(json_path) as settings_file:
        data = json.load(settings_file)

        passes_settings = data["passes"]
        render_settings = data["settings"]

    for attr in render_settings.keys():
        root_attr = getattr(bpy.context.scene, attr)

        if attr == "view_layers":
            for view_layer_name, param in render_settings[attr].items():
                view_layer = create_view_layer(view_layer_name)

                for sub_attr, value in param.items():
                    if sub_attr == "passes":
                        for passe_name, is_used in value.items():
                            if passe_name == "aov":
                                for aov_name in is_used:
                                    create_aov(aov_name, view_layer=view_layer)
                            else:
                                set_attr(view_layer, {passes_settings[passe_name]["attr"]: is_used})
                    else:
                        set_attr(view_layer, {sub_attr: value})
        else:
            set_attr(root_attr, data["settings"][attr])


def create_output_tree(data_passes):

    scene = bpy.context.scene
    scene.use_nodes = True

    node_tree = scene.node_tree

    node_layers = get_nodes(node_tree, attr="type", value="R_LAYERS")
    if not node_layers:
        node_layers = node_tree.nodes.new("CompositorNodeRLayers")

    node_outputs = get_nodes(node_tree, attr="type", value="OUTPUT_FILE")
    if not node_outputs:
        node_outputs = node_tree.nodes.new("CompositorNodeOutputFile")

    for passe, settings in data_passes.items():

        if "Crypto" in passe:
            continue

        input = node_outputs.file_slots.get(settings["output_name"])
        if not input:
            input = node_outputs.file_slots.new(settings["output_name"])

        node_tree.links.new(node_layers.outputs[passe], input)


def set_attr(root, data):
    """
    set an attribute from a dict with recursivity

    Args:
        root (object instance): the blender instance to start
        data (dict): a dict as {'attr': 'value'}
    """
    logger = logging.getLogger("kabaret.smks_studio.blender")

    for attr, value in data.items():

        if isinstance(value, dict):
            set_attr(attr, value)

        elif "." in attr:
            attr_splitted = attr.split(".")
            sub_attr = None

            for n in range(len(attr_splitted) - 1):
                sub_attr = getattr(root, attr_splitted[n])

            attr = attr_splitted[-1]
            try:
                setattr(sub_attr, attr, value)
            except TypeError as e:
                logger.warning("Cannot set attribute {}.{}={}: {}".format(sub_attr, attr, value, e))
        else:
            try:
                setattr(root, attr, value)
            except TypeError as e:
                logger.warning("Cannot set attribute {}.{}={}:\n{}".format(
                    root.name, attr, value, str(e).rsplit(':', 1)[-1]
                ))


def make_driven_textures_nodes_local(material):
    if not material.node_tree.animation_data:
        return
    for driver in material.node_tree.animation_data.drivers:
        driver_source = driver.data_path.split(']', 1)[0]
        try:
            node = eval('material.node_tree.' + driver_source + ']')
        except AttributeError as e:
            print(e)
        else:
            if isinstance(node, bpy.types.ShaderNodeTexImage):
                node.image.user_remap(node.image.copy())


def switch_material_slot(obj, materials, target="OBJECT", make_local=False):
    """
    link materials object on DATA or OBJECT slot

    Args:
        obj (blender obj): blender object
        materials (list) : materials list to switch
        target (str): "OBJECT" or "DATA"
        make_local (bool): if the material must be make local
    """

    if not isinstance(materials, list):
        materials = [materials]

    new_materials = []

    for slot in obj.material_slots:
        mat = slot.material

        if mat not in materials:
            continue

        slot.link = target
        slot.material = mat

        if make_local:
            mat.make_local()
            mat = obj.active_material
            make_driven_textures_nodes_local(mat)
        new_materials.append(mat)
    return new_materials


def create_view_layer(name, copy=True):
    view_layers = bpy.context.scene.view_layers

    if view_layers.get(name):
        return view_layers.get(name)
    else:
        return view_layers.new(name)


def set_layer_collection_visibility(layer_collection, type, view_layer=None):
    if isinstance(layer_collection, str):
        layer_collection = utils.find_layer_collection(layer_collection, view_layer=view_layer)

    setattr(layer_collection, type, True)
    for child in layer_collection.children:
        set_layer_collection_visibility(child, type, view_layer=view_layer)