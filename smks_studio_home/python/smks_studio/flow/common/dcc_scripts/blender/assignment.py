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


def connect_texture_to_material(texture_node, material, destination_node, input_name):
    material.node_tree.links.new(destination_node.inputs[input_name], texture_node.outputs["Color"])
     

##----------------------------------------------------------------------------------------------------------------##
# LECTURE DU FICHIER JSON : RECUPERATION DES DATAS
##----------------------------------------------------------------------------------------------------------------##


def make_shader_from_json(json_path):
    # open(path) -> file object
    with open(json_path) as reader:
        data = json.load(reader)

    for shader_name, shader in data["shaders"].items():
        # RECUPERATION DU NOM DE LA SHAPE GEO
        # RECUPERATION DU 'material_name'
        material = bpy.data.materials.new(shader['material_name'])
        material.use_fake_user = True
        output, shader_nodes = find_material_output_node(material)
        shader_node = shader_nodes[0]

        for mesh in shader['shapes']:
            pass

        # VERIFICATION DE LA PRESENCE DE LA DIFFUSE COLOR DANS LE SHADER
        for texture in shader['data']['textures']:
            # Traitement pour les differents types de channel a pluger dans le shader
            if texture['channel'] == "diffuseColor":
                # RECUPERATION DU LINK DE LA MAP DIFFUSECOLOR
                map = texture['map']
                if '/' in map or '\\' in map:
                    map_basename = os.path.basename(map)
                    try:
                        image = bpy.data.images[map_basename]
                    except KeyError:
                        map_basename = map_basename.replace('_lnf.t', '.t').replace('.tx', '.tif')
                        try:
                            image = bpy.data.images[map_basename]
                        except KeyError:
                            image = map
                    try:
                        texture_node = create_texture_node_from_image(material, image)
                    except RuntimeError as e:
                        print("Error when loading image %s: %s" % (map, e))
                    else:
                        connect_texture_to_material(texture_node, material, shader_node, "Base Color")

        #RECUPERATION DES ATTRIBUTS DU SHADER --> Roughness
        roughness = shader['data']['attributes']['roughness']
        print(roughness)
        #Mise de la nouvelle valeur de roughness dans le shader
        if roughness:
            set_material_roughness(material, roughness)
        
        
        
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