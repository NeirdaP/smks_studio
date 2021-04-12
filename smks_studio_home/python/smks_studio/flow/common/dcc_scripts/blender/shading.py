# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import bpy


def find_material_output_node(material, name=None):
    """
    Find the material Output and shaders connected to its "Surface" input
    """
    material.use_nodes = True
    node_tree = material.node_tree

    if not node_tree:
        return None, []

    if name:
        name = str(name).lower()

    for node in node_tree.nodes:
        if 'OUTPUT' in node.bl_static_type:
            if name:
                if name not in (node.label.lower(), node.name.lower()):
                    continue
            else:
                if not node.is_active_output:
                    continue
            input = node.inputs["Surface"]
            return node, [link.from_node for link in input.links]

    raise RuntimeError("Cannot find material shader node")


def set_active_output_node(material, name):
    """
    Find the material Output and shaders connected to its "Surface" input
    """
    material.use_nodes = True
    node_tree = material.node_tree

    if not node_tree:
        return

    if name:
        name = str(name).lower()

    for node in node_tree.nodes:
        if 'OUTPUT' in node.bl_static_type:
            if name in (node.label.lower(), node.name.lower()):
                node.is_active_output = True
                return
    raise RuntimeError("Cannot find material shader node with name %r" % name)


def find_material_outputs_nodes(material):
    """
    Find the material Output and shaders connected to its "Surface" input
    """
    material.use_nodes = True
    node_tree = material.node_tree

    if not node_tree:
        return []

    outputs = []
    for node in node_tree.nodes:
        if 'OUTPUT' in node.bl_static_type:
            outputs.append(node)
    return outputs


def create_texture_node_from_image(material, image):
    """
    :param image: Blender loaded image or path (str)
    """
    if isinstance(image, str):
        image = bpy.data.images.load(image)
    tex_image_node = material.node_tree.nodes.new("ShaderNodeTexImage")
    tex_image_node.image = image
    return tex_image_node


def connect_material_nodes(material, src_node, output_name, dst_node, input_name):
    """

    :type material: bpy.types.Material
    :type src_node: bpy.types.Node
    :type dst_node: bpy.types.Node
    :param material: Blender material which contains shading nodes
    :param src_node: Source node
    :param output_name: Source output attribute name
    :param dst_node: Destination node
    :param input_name: Destination input attribute name
    :return:
    """
    return material.node_tree.links.new(dst_node.inputs[input_name], src_node.outputs[output_name])


def get_nodes(node_tree, attr=None, value=None):
    """
    get all nodes you want

    Args:
        node_tree (blender node tree): the node tree where you want to search for nodes
        attr (str): the attribute used to search
        value (str): the value the attribute have to match

    Returns:
        list or node obj: all nodes found
    """

    if not hasattr(node_tree.nodes[0], attr):
        raise ValueError("this attribute %s does not exist for node object" % attr)

    all_nodes = [node for node in node_tree.nodes if getattr(node, attr) == value]

    if len(all_nodes) == 1:
        return all_nodes[0]

    return all_nodes


def get_object_materials(object):
    """
    :param bpy.types.Object object:
    :return list: list of bpy.types.Material
    """
    return [material.material for material in object.material_slots if material and material.material]


def get_material_textures(material):
    """
    :param bpy.types.Material material:
    :return:
    """
    if material.use_nodes and material.node_tree:
        textures = []
        for node in material.node_tree.nodes:
            if isinstance(node, bpy.types.ShaderNodeTexImage):
                try:
                    textures.append(node.image.filepath)
                except AttributeError as e:
                    print(e)
                    break
        return textures
    else:
        return [tex_slot.texture for tex_slot in material.texture_paint_slots]
