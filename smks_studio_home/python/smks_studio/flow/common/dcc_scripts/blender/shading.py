# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import bpy


def find_material_output_node(material):
    """
    Find the material Output and shaders connected to its "Surface" input
    """
    material.use_nodes = True
    node_tree = material.node_tree

    if not node_tree:
        return None, []

    for node in node_tree.nodes:
        if 'OUTPUT' in node.bl_static_type:
            if node.is_active_output:
                input = node.inputs["Surface"]
                return node, [link.from_node for link in input.links]

    raise RuntimeError("Cannot find material shader node")


def create_texture_node_from_image(material, image):
    """
    :param image: Blender loaded image or path (str)
    """
    tex_image_node = material.node_tree.nodes.new("ShaderNodeTexImage")
    if isinstance(image, str):
        image = bpy.data.images.load(image)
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
