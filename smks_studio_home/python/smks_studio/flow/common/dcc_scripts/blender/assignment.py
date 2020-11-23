"""
CREATION DES ELEMENTS DANS BLENDER A PARTIR DES DATAS
.. codeauthor:: Meddy Boy <https://gitlab.com/meddyboy>

Change log:
    rename functions and variables into snake_case
    add material parameter for changing parameters to the given material
    add find_material_output_node to get the BSDF node
"""

import json
import bpy
import os
from pprint import pprint

from . import shading


def create_and_connect_texture(texture_path, material, shader_node,
                               shader_attribute="Base Color", color_space='sRGB', location=[250, 250]):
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

        print("\t create texture %s" % texture_path)
        try:
            texture_node = shading.create_texture_node_from_image(material, image)
        except RuntimeError as e:
            print("Error when loading image %s: %s" % (texture_path, e))
        else:
            texture_node.image.colorspace_settings.name = color_space
            texture_node.location = location
            shading.connect_material_nodes(material, texture_node, "Color", shader_node, shader_attribute)
            return texture_node
    return None


def create_and_connect_normal_texture(texture_path, material, shader_node, location=[250, 250]):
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

        print("\t create normal %s" % texture_path)
        try:
            texture_node = shading.create_texture_node_from_image(material, image)
        except RuntimeError as e:
            print("Error when loading image %s: %s" % (texture_path, e))
        else:
            normal_map = material.node_tree.nodes.new("ShaderNodeNormalMap")
            normal_map.location = location
            texture_node.image.colorspace_settings.name = 'Non-Color'
            texture_node.location = [location[0]-300, location[1]]
            shading.connect_material_nodes(material, texture_node, "Color", normal_map, "Color")
            shading.connect_material_nodes(material, normal_map, "Normal", shader_node, "Normal")
            return texture_node
    return None


def set_shader_color(material, shader_node, input_name, color, weight=1.0):
    pass


def add_smooth_value_attribute(obj, smoothValue):
    """
    Add the smooth value [smoothValue] to every object

    Args:
        obj (object) : blender object
        smoothValue (int) : smooth to apply to the object
    """
    obj["smooth"] = smoothValue
    obj.data["smooth"] = smoothValue


def find_obj(obj_name):
    try:
        return bpy.data.objects[obj_name]
    except KeyError:
        for object in bpy.data.objects:
            try:
                if object["initial_name"] == obj_name:
                    return object
            except KeyError:
                pass
    return None


def create_textures(material, shader_node, textures):
    for texture in textures:
        # Traitement pour les differents types de channel a pluger dans le shader
        if texture['channel'] == "diffuseColor":
            # RECUPERATION DU LINK DE LA MAP DIFFUSECOLOR
            diffuse_tex = create_and_connect_texture(texture['map'], material,
                                                     shader_node, "Base Color", location=[-400, 200])
        elif texture['channel'] == "shadingNormal":
            normal_tex = create_and_connect_normal_texture(texture['map'], material, shader_node,
                                                           location=[-400, -200])
        elif texture['channel'] == "ambientColor":
            # TODO:
            pass
        elif texture['channel'] == "specularColor":
            # NOTE: do not use spec
            # spec_tex = create_and_connect_texture(texture['map'], material, shader_node, "Specular", 'Non-Color')
            pass
        elif texture['channel'] == "opacity":
            opacity_tex = create_and_connect_texture(texture['map'], material, shader_node, "Alpha", 'Non-Color',
                                                     location=[-350, 0])


def make_shader_from_json(json_path, material_prefix='', material_suffix=''):
    with open(json_path) as reader:
        data = json.load(reader)

    for _, smooth_list in data["smooth_data"].items():
        for smooth in smooth_list:
            obj_name = smooth['name'].rsplit('|', 1)[-1]
            obj = find_obj(obj_name)
            if not obj:
                print("Cannot find %r" % obj_name)
            else:
                smooth_value = smooth.get('smooth_level', 0)
                add_smooth_value_attribute(obj, smooth_value)

                if smooth_value and not [modifier for modifier in obj.modifiers if modifier.type == "SUBSURF"]:
                    sub_surf_modifier = obj.modifiers.new("BaseSmooth", "SUBSURF")
                    sub_surf_modifier.levels = smooth_value
                    sub_surf_modifier.render_levels = smooth_value

    for shader_name, shader in data["shaders"].items():
        # RECUPERATION DU NOM DE LA SHAPE GEO
        # RECUPERATION DU 'material_name'
        material_name = shader['material_name'].replace('shd_', 'MAT_')
        material_name = "%s%s%s" % (material_prefix, material_name, material_suffix)
        try:
            bpy.data.materials[material_name]
        except KeyError:
            material = bpy.data.materials.new(material_name)
            print("CREATE %s:" % material.name)
        else:
            return

        material.use_fake_user = True
        output, shader_nodes = shading.find_material_output_node(material)
        shader_node = shader_nodes[0]

        for mesh in shader['shapes']:
            obj_name = mesh.rsplit('|', 1)[-1]
            obj = find_obj(obj_name)
            if not obj:
                print("Cannot find %r" % obj_name)
            else:
                obj.active_material = material

        # VERIFICATION DE LA PRESENCE DE LA DIFFUSE COLOR DANS LE SHADER
        textures = shader['data'].get('textures')
        if textures is None:
            sub_shaders = shader['data'].values()
            material.node_tree.nodes.remove(shader_node)
            i = 0
            shader_node = None
            for sub_shader in sub_shaders:
                if not isinstance(sub_shader, dict):
                    continue
                textures = sub_shader.get('textures')
                if textures:
                    shader_node = material.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
                    shader_node.location = [0, 600 * i]
                    create_textures(material, shader_node, textures)
                    i += 1
            if shader_node:
                shading.connect_material_nodes(material, shader_node, "BSDF", output, "Surface")
        else:
            create_textures(material, shader_node, textures)

        # RECUPERATION DES ATTRIBUTS DU SHADER --> Roughness
        attributes = shader['data'].get('attributes')
        # Mise de la nouvelle valeur de roughness dans le shader
        if attributes:
            roughness = attributes.get('roughness')
            if roughness is not None:
                shader_node.inputs["Roughness"].default_value = (1-roughness)
            specular = attributes.get('specularWeight')
            if specular is not None:
                shader_node.inputs["Specular"].default_value = specular

            diffuse = attributes.get('diffuseColor')
            if diffuse is not None:
                shader_node.inputs["Base Color"].default_value = diffuse
