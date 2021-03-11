
import bpy
import json

from smks_studio.flow.common.dcc_scripts.blender.shading import get_nodes, find_material_output_node


def create_aov(aov_name, view_layer=None):
    if bpy.context.scene.render.engine != 'CYCLES':
        print("Render engine must be Cycles")
        bpy.context.scene.render.engine = "CYCLES"

    if not view_layer:
        view_layer = bpy.context.scene.view_layers[0]

    aov = view_layer.cycles.aovs.add()
    aov.name = aov_name

    return aov


def assign_aov(aov_name, objects=None, aov_library_file=None):
    """
    assign a custom aov on objects materials

    Args:
        aov_name (string): the name of the custom AOV to create and get from a library file
        objects (list): list of blender objects that need the AOV shader
        aov_library_file (string): the .blend where the AOV shader's node_tree is stocked
    """

    if bpy.context.scene.render.engine != 'CYCLES':
        print("Render engine must be Cycles")
        bpy.context.scene.render.engine = "CYCLES"

    for view_layer in bpy.context.scene.view_layers:
        if view_layer.cycles.aovs.get(aov_name):
            continue
        create_aov(aov_name, view_layer=view_layer)

    if aov_name not in [nd_grp.name for nd_grp in bpy.data.node_groups]:
        with bpy.data.libraries.load(filepath=aov_library_file, link=False) as (data_src, data_dst):
            data_dst.node_groups = [nd_grp for nd_grp in data_src.node_groups if aov_name in nd_grp]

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

        # create the output aov node
        aov_output = node_tree.nodes.new("ShaderNodeOutputAOV")
        aov_output.name = aov_name
        aov_output.location = (posx, posy + 200)

        node_tree.links.new(aov_node_group.outputs[0], aov_output.inputs[0])


def apply_render_settings(json_path, create_comp_tree=True):
    """
   use a json file to set render setting, aov, etc.

   Args:
       json_path (string): filepath of the json containing all attributes to set
   """

    with open(json_path) as settings_file:
        data = json.load(settings_file)

    for attr in data["settings"].keys():
        root_attr = getattr(bpy.context.scene, attr)

        if attr in ("view_layers"):
            for view_layer in root_attr.values():
                set_attr(view_layer, data["settings"][attr])
        else:
            set_attr(root_attr, data["settings"][attr])

    # create the passes
    if data.get("passes"):

        for passe, settings in data["passes"].items():

            for view_layer in bpy.context.scene.view_layers.values():
                if passe == "aov":
                    for aov_name in settings:
                        create_aov(aov_name, view_layer=view_layer)

                elif settings.get("attr"):
                    set_attr(view_layer, {settings["attr"]: settings["used"]})

        if create_comp_tree:
            create_output_tree(data["passes"])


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

    for attr, value in data.items():

        if isinstance(value, dict):
            set_attr(attr, value)

        elif "." in attr:
            attr_splitted = attr.split(".")
            for n in range(len(attr_splitted) - 1):
                sub_attr = getattr(root, attr_splitted[n])

            attr = attr_splitted[-1]
            setattr(sub_attr, attr, value)

        else:
            setattr(root, attr, value)


def switch_material_slot(obj, target="OBJECT", make_local=False):
    """
    link materials object on DATA or OBJECT slot

    Args:
        obj (blender obj): blender object
        target (str): "OBJECT" or "DATA"
        make_local (bool): if the material must be make local
    """

    for slot in obj.material_slots:
        mat = slot.material
        slot.link = target
        slot.material = mat

        if make_local:
            mat.make_local()
