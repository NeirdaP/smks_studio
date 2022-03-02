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


def get_nodes(node_tree, node_type=None, attr=None, value=None):
    """
    find nodes from given

    :param bpy.types.NodeTree node_tree: the node tree where you want to search for nodes
    :param type node_type:
    :param str attr: attribute to check
    :param str value: value to
    :return: list of found nodes or the node if the search give one node
    """
    result = []

    for node in node_tree.nodes:
        if node_type and not isinstance(node, node_type):
            continue

        if attr is not None and value is not None:
            if not hasattr(node, attr):
                raise RuntimeError("Cannot find attribute {} for node {}".format(attr, node))
            if getattr(node, attr) != value:
                continue
        result.append(node)

    if len(result) == 1:
        return result[0]

    return result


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
        return textures
    else:
        return [tex_slot.texture for tex_slot in material.texture_paint_slots]


def clean_materials(materials=None):
    """
    Clean materials, for now, it remove ShaderNodeGroup which reference to nothing
    :param materials:
    """
    if not materials:
        materials = bpy.data.materials

    for material in materials:
        if not material.use_nodes:
            continue

        for node in material.node_tree.nodes:
            if isinstance(node, bpy.types.ShaderNodeGroup):
                if not node.node_tree:
                    material.node_tree.nodes.remove(node)


def copy_mesh_properties(src_objects, dst_objects):
    """
    Find meshes into dst_objects which correspond to meshes from src_objects and copy
    some properties from source to destination. Especially:
        * Materials assignments
        * Modifiers
        * material indexes

    Note: it find corresponding meshes according to name or attribute "initial_name"
    :param list[bpy.types.Object] src_objects:
    :param list[bpy.types.Object] dst_objects:
    """
    src_data_dict = dict()

    for src_object in src_objects:
        if src_object.type != "MESH":
            continue

        src_name = src_object.name.rsplit('.', 1)[0]

        src_data_dict[src_name] = dict(object=src_object, materials=list())
        for slot in src_object.material_slots:
            if not slot or not slot.material:
                continue
            src_data_dict[src_name]['materials'].append(slot.material)

        modifiers = list()
        for modifier in src_object.modifiers.values():
            attrs = dict()
            for attr in dir(modifier):
                if attr == 'type':
                    continue
                if not attr.startswith('_') and type(getattr(modifier, attr)) in (bool, str, int, float,):
                    attrs[attr] = getattr(modifier, attr)
            modifiers.append(dict(
                name=modifier.name,
                type=modifier.type,
                attrs=attrs
            ))
        src_data_dict[src_name]['modifiers'] = modifiers
        try:
            src_data_dict[src_object["initial_name"]] = src_data_dict[src_name]
        except KeyError:
            pass

    for dst_object in dst_objects:
        if dst_object.type != "MESH":
            continue

        dst_name = dst_object.name.rsplit('.', 1)[0]

        src_data = src_data_dict.get(dst_name)
        if not src_data:
            continue
        src_object = src_data['object']

        if src_data:
            dst_object.data.materials.clear()
            for i, material in enumerate(src_data["materials"]):
                dst_object.data.materials.append(material)

            if len(dst_object.material_slots) > 1:
                for shaded_polygon, baked_polygon in zip(src_object.data.polygons, dst_object.data.polygons):
                    material_index = shaded_polygon.material_index
                    baked_polygon.material_index = material_index

        for existing in src_data['modifiers']:
            modifier = dst_object.modifiers.new(name=existing["name"], type=existing["type"])
            for key, value in existing["attrs"].items():
                try:
                    setattr(modifier, key, value)
                except Exception as e:
                    print(e)
