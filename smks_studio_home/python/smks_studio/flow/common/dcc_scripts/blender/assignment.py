"""
CREATION DES ELEMENTS DANS BLENDER A PARTIR DES DATAS
.. codeauthor:: Meddy Boy <https://gitlab.com/meddyboy>

helper:

    #Creation du node MIX
    bpy.data.materials["shd_steveTvSpec_eyeSpec"].node_tree.nodes.new("ShaderNodeMixRGB")

    #Creation du node RGB
    bpy.data.materials["shd_steveTvSpec_eyeSpec"].node_tree.nodes.new("ShaderNodeRGB")

    #Creation du node IMAGE
    bpy.data.materials["shd_steveTvSpec_eyeSpec"].node_tree.nodes.new("ShaderNodeTexImage")


Change log:
    rename functions and variables into snake_case
    add material parameter for changing parameters to the given material
    add find_material_output_node to get the BSDF node
"""

import json
import bpy
import os
from pprint import pprint


def rename_material(material, name):
    """
    Rename the given material, if material is None, rename the active material
    """
    if not material:
        material = bpy.context.object.active_material
    material.name = name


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


def set_material_roughness(material, roughness):
    output, shaders = find_material_output_node(material)
    shader = shaders[0]
    shader.inputs["Roughness"].default_value = roughness


def create_texture_node_from_image(material, image):
    """
    :param image: Blender loaded image or path (str)
    """
    tex_image_node = material.node_tree.nodes.new("ShaderNodeTexImage")
    if isinstance(image, str):
        image = bpy.data.images.load(image)
    tex_image_node.image = image
    return tex_image_node


def connect_material_nodes(material, source_node, output_name, destination_node, input_name):
    material.node_tree.links.new(destination_node.inputs[input_name], source_node.outputs[output_name])
     

##----------------------------------------------------------------------------------------------------------------##
# LECTURE DU FICHIER JSON : RECUPERATION DES DATAS
##----------------------------------------------------------------------------------------------------------------##

def create_and_connect_texture(texture_path, material, shader_node, shader_attribute="Base Color", color_space='sRGB'):
    if '/' in texture_path or '\\' in texture_path:
        map_basename = os.path.basename(texture_path)
        try:
            image = bpy.data.images[map_basename]
        except KeyError:
            map_basename = map_basename.replace('_lnf.t', '.t').replace('.tx', '.tif')
            try:
                image = bpy.data.images[map_basename]
            except KeyError:
                image = texture_path
        try:
            texture_node = create_texture_node_from_image(material, image)
        except RuntimeError as e:
            print("Error when loading image %s: %s" % (texture_path, e))
        else:
            texture_node.image.colorspace_settings.name = color_space
            connect_material_nodes(material, texture_node, "Color", shader_node, shader_attribute)
            return texture_node
    return None


def create_and_connect_normal_texture(texture_path, material, shader_node):
    if '/' in texture_path or '\\' in texture_path:
        map_basename = os.path.basename(texture_path)
        try:
            image = bpy.data.images[map_basename]
        except KeyError:
            map_basename = map_basename.replace('_lnf.t', '.t').replace('.tx', '.tif')
            try:
                image = bpy.data.images[map_basename]
            except KeyError:
                image = texture_path

        try:
            texture_node = create_texture_node_from_image(material, image)
        except RuntimeError as e:
            print("Error when loading image %s: %s" % (texture_path, e))
        else:
            normal_map = material.node_tree.nodes.new("ShaderNodeNormalMap")
            texture_node.image.colorspace_settings.name = 'Non-Color'
            connect_material_nodes(material, texture_node, "Color", normal_map, "Color")
            connect_material_nodes(material, normal_map, "Normal", shader_node, "Normal")
            return texture_node
    return None


def set_shader_color(material, shader_node, input_name, color, weight=1.0):
    pass


def add_smooth_value_attribute(obj, smoothValue):
    """
    Add the smooth value [smoothValue] to every object

    Args:
        obj (str) : blender object
        smoothValue (int) : smooth to apply to the object
    """
    obj["smooth"] = smoothValue
    obj.data["smooth"] = smoothValue


def make_shader_from_json(json_path):
    # open(path) -> file object
    with open(json_path) as reader:
        data = json.load(reader)

    for _, smooth_list in data["smooth_data"].items():
        for smooth in smooth_list:
            obj_name = smooth['name'].rsplit('|', 1)[-1]
            try:
                obj = bpy.data.objects[obj_name]
            except KeyError:
                print("Cannot find %r" % obj_name)
            else:
                sub_surf_modifier = obj.modifiers.new("BaseSmooth", "SUBSURF")
                add_smooth_value_attribute(obj, sub_surf_modifier)
                sub_surf_modifier.levels = smooth['smooth_level']
                sub_surf_modifier.render_levels = smooth['smooth_level']

    for shader_name, shader in data["shaders"].items():
        # RECUPERATION DU NOM DE LA SHAPE GEO
        # RECUPERATION DU 'material_name'
        material = bpy.data.materials.new(shader['material_name'])
        material.use_fake_user = True
        output, shader_nodes = find_material_output_node(material)
        shader_node = shader_nodes[0]

        diffuse_tex = None
        normal_tex = None
        spec_tex = None
        opacity_tex = None

        for mesh in shader['shapes']:
            obj_name = mesh.rsplit('|', 1)[-1]
            try:
                obj = bpy.data.objects[obj_name]
            except KeyError:
                print("Cannot find %r" % obj_name)
            else:
                obj.active_material = material

        # VERIFICATION DE LA PRESENCE DE LA DIFFUSE COLOR DANS LE SHADER
        for texture in shader['data'].get('textures', []):
            # Traitement pour les differents types de channel a pluger dans le shader
            if texture['channel'] == "diffuseColor":
                # RECUPERATION DU LINK DE LA MAP DIFFUSECOLOR
                diffuse_tex = create_and_connect_texture(texture['map'], material, shader_node, "Base Color")
            elif texture['channel'] == "shadingNormal":
                normal_tex = create_and_connect_normal_texture(texture['map'], material, shader_node)
            elif texture['channel'] == "ambientColor":
                # TODO:
                pass
            elif texture['channel'] == "specularColor":
                spec_tex = create_and_connect_texture(texture['map'], material, shader_node, "Specular", 'Non-Color')
            elif texture['channel'] == "opacity":
                opacity_tex = create_and_connect_texture(texture['map'], material, shader_node, "Alpha", 'Non-Color')

        # RECUPERATION DES ATTRIBUTS DU SHADER --> Roughness
        attributes = shader['data'].get('attributes')
        # Mise de la nouvelle valeur de roughness dans le shader
        if attributes:
            roughness = attributes.get('roughness')
            if roughness:
                shader_node.inputs["Roughness"].default_value = (1-roughness)
            specular = attributes.get('specularWeight')
            if specular is not None:
                shader_node.inputs["Specular"].default_value = specular

            diffuse = attributes.get('diffuseColor')
            if diffuse:
                shader_node.inputs["Base Color"].default_value = diffuse


        
        
        
''""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""''      
        
        
'''  Si besoin plus tard.  
    if elementVerif['channel'] == "shadingNormal":
        #print (elementNormal['channel'])
        #FONCTION A FAIRE : CREER UNE MAP NORMAL DS LE SHADER
        #NormalCreate():
        
    if elementVerif['channel'] == "specularColor":
        #print (elementSpecColor['channel'])
        #FONCTION A FAIRE : CREER UNE MAP SPECULAIRE DS LE SHADER
        #SpecColorlCreate()
          
    if elementVerif['channel'] == "ambientColor":
       print (elementAmbColor['channel'])
       #FONCTION A FAIRE : CREER UNE MAP AMBIENTCOLOR DS LE SHADER
        AmbColorCreate()

    if elementVerif['channel'] == "opacity":
        print (elementOpacity['channel'])  
        #FONCTION A FAIRE : REGLER L OPACITE
        OpacitySetup():     
   
    def NormalCreate(liste de paramètres):
        print("Creation de la normal map")

    def SpecColorlCreate(liste de paramètres):
        print("Creation de la specular map")      
 '''   