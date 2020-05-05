"""
This module give several functions to manipulate Maya scene. These functions are specific to the Organ pipe
"""
import os
import datetime
import logging

from .. import utils

logger = None


def print_message(text, *args):
    global logger
    if logger is None:
        logger = logging.getLogger('kabaret.organ.maya')
    logger.info(text, *args)


def ensure_file_exists(filename, force, default_file_content=None, messager=None):
    messager = messager or print_message

    if utils.ensure_file_exists(filename, add_to_reversion=True, messager=messager) or force:
        if default_file_content:
            with open(filename, 'w') as fh:
                fh.write(default_file_content)


def init_file(filename, publish_message, file_content=None, messager=None):
    messager = messager or print_message

    ensure_file_exists(filename, True,  file_content, messager)
    utils.publish_file(filename, publish_message, True, messager)


def default_maya_content(scene_filename):
    file_content = \
        "//Maya ASCII 2015 scene" \
        "//Name: %s" \
        "//Last modified: %s" \
        "//Codeset: 1252" \
        "requires maya \"2015\";"
    return file_content % (scene_filename, datetime.datetime.now().isoformat().replace('T', ' '))


def init_maya_scene(scene_filename, publish_message, messager=None):
    default_content = default_maya_content(scene_filename)
    return init_file(scene_filename, publish_message, default_content, messager)


def save_maya_scene(scene_filename='', messager=None):
    messager = messager or print_message

    from . import maya
    if scene_filename:
        maya.save_scene_as(scene_filename, messager)
    else:
        maya.save_scene(messager)


def update_facial(mod_filename, facial_filename, publish_message, messager=None):
    messager = messager or print_message
    
    messager('Updating Facial Scene...')
    ok = utils.copy_file_and_publish(mod_filename, facial_filename, publish_message, also_validate=True, messager=messager)
    if ok:
        messager('Facial Scene Updated.')


def update_setup(mod_filename, setup_filename, publish_message, messager=None):
    messager = messager or print_message
    
    messager('Updating Setup Scene...')
    ok = utils.copy_file_and_publish(mod_filename, setup_filename, publish_message, also_validate=True, messager=messager)
    if ok:
        messager('Setup Scene Updated.')


def init_setup_scene_with_mod(maya_settings, setup_scene, mod_scene, messager=None):
    messager = messager or print_message

    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.init_shad_anim' % (__name__,))

    if not os.path.exists(setup_scene):
        init_maya_scene(setup_scene, 'Creation while importing Mod', messager)

    maya.open_new_scene(setup_scene, maya_settings, messager)

    maya.ensure_reference(mod_scene, 'mod', messager)
    maya.save_scene(messager)


def init_setup_with_body_template(maya_settings, body_template, setup_filename, messager=None):
    messager = messager or print_message

    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.init_shad_anim' % (__name__,))

    if not os.path.exists(setup_filename):
        init_maya_scene(setup_filename, 'Creation while importing Body Template', messager)

    maya.open_new_scene(setup_filename, maya_settings, messager)
    maya.import_file(body_template, '', messager, preserve_references=True)
    maya.save_scene(messager)


def init_shad_anim(maya_settings, setup_scene, bksn_set_name, shad_anim_scene, messager=None):
    messager = messager or print_message
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.init_shad_anim' % (__name__,))

    # init a reversionned file if it does not exists yet:
    ensure_file_exists(shad_anim_scene, True, default_maya_content(shad_anim_scene), messager)

    maya.open_scene(shad_anim_scene, maya_settings, messager)
    # test workaround for "cannot change file type" fucking message:
    maya.save_scene(messager)
    
    maya.add_reference(setup_scene, 'Setup', messager)
    
    try:
        maya.assert_selection_set_exists('Setup:'+bksn_set_name, messager)
    except Exception as error:
        messager('[WARNING] while checking bksn selection set: %s' % (error,))
        
    maya.save_scene(messager)

    utils.publish_file(shad_anim_scene, 'Initialized from Setup', True, messager)


def init_shad_render(maya_settings, setup_scene, shad_render_scene, messager=None):
    messager = messager or print_message
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.init_shad_render' % (__name__,))

    ensure_file_exists(shad_render_scene, True, default_maya_content(shad_render_scene), messager)
        
    maya.open_scene(shad_render_scene, maya_settings, messager)
    maya.add_reference(setup_scene, 'Setup', messager)
    
    maya.save_scene(messager)

#def hooked_update_for_anim(
#        maya_settings, 
#        setup_scene,
#        hook_filename,
#        asset_oid, 
#        to_bake_set_name, 
#        for_anim_scene, 
#        messager,
#    ):
#    messager = messager or print_message
#    
#    from . import maya
#    if not maya.is_mayapy(messager):
#        raise Exception('You must be in maya to execute %s.update_for_anim' % (__name__,))
#
#    if hook_filename is not None:
#        try:
#            hook = utils.wild_import(hook_filename)
#        except:
#            import traceback
#            traceback.print_exc()
#            raise Exception(
#                'Error on wild import from %r :/' % (
#                    hook_filename
#                )
#            )
#    else:
#        class Hook:
#            def pre_reap(self, oid, messager): pass
#            def post_reap(self, oid, messager): pass
#        hook = Hook()
#        
#        
#    # init a reversionned file if it does not exists yet:
#    utils.ensure_file_exists(for_anim_scene, add_to_reversion=True, messager=messager)
#    
#    maya.open_scene(setup_scene, maya_settings, messager)
#
#    try:
#        hook.pre_reap(asset_oid, messager)
#    except:
#        import traceback
#        traceback.print_exc()
#        raise Exception(
#            'Error on pre_reap hook from %r :/' % (
#                hook_filename
#            )
#        )
#        
#    maya.reap_setup_for_anim(to_bake_set_name, messager)
#
#    try:
#        hook.post_reap(asset_oid, messager)
#    except:
#        import traceback
#        traceback.print_exc()
#        raise Exception(
#            'Error on pre_reap hook from %r :/' % (
#                hook_filename
#            )
#        )
#    
#    maya.save_scene_as(for_anim_scene, messager)
#    
#    utils.publish_file(for_anim_scene, 'Updated from Anim', True, messager)


def update_for_anim(maya_settings, setup_scene,
                    bksn_set_name, for_anim_scene, rumba_node,
                    bksn_static_set_name, static_cache,
                    static_cache_write_path, after_reap_script, messager):
    messager = messager or print_message
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.update_for_anim' % (__name__,))

    try:
        os.makedirs(os.path.dirname(for_anim_scene))
    except OSError:
        pass

    maya.open_scene(setup_scene, maya_settings, messager)
    maya.rename_current_scene(for_anim_scene, messager)
    maya.reap_for_anim(messager)

    if after_reap_script:
        utils.exec_hook(after_reap_script)

    got_some_static_stuff = False
    bake_error = None
    bksn_error = None

    try:
        maya.assert_selection_set_exists(bksn_set_name, messager)
    except Exception as e:
        bksn_error = e

    if bksn_static_set_name is not None:
        try:
            got_some_static_stuff = maya.bake_static_cache(bksn_static_set_name, static_cache_write_path, messager)
        except Exception as e:
            bake_error = e
            messager(str(e))
    if bksn_error and bake_error:
        utils.trash_file(static_cache, messager)
        raise Exception("Errors:\n%s\n\n%s" % (str(bksn_error), str(bake_error)))

    maya.save_scene_as(for_anim_scene, messager)
    try:
        import mtorba.exporter
    except ImportError as e:
        messager("Cannot Update Rumba node, Skipped ! " + str(e))
    else:
        messager("Update Rumba node")
        ensure_file_exists(rumba_node, False, '', messager)
        try:
            mtorba.exporter.export(rumba_node)
        except Exception as e:
            import traceback
            messager("Error when creating Rumba node: \n%s" % traceback.format_exc())
        else:
            utils.publish_file(rumba_node, 'Updated from Anim', True, messager)

    utils.publish_file(for_anim_scene, 'Updated from Anim', True, messager)
    utils.publish_file(static_cache, '(Re)Baked', True, messager)

    return got_some_static_stuff


def ensure_is_casted(bank_name, asset_type, asset_name, ref_index, ref_namespace, for_anim_scene, messager):
    messager = messager or print_message
    messager('Ensuring is casted: %r' % (asset_name,))
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %.update_anim_casting' % (__name__,))
    
    maya.ensure_is_casted(
        bank_name, asset_type, asset_name, ref_index, 
        ref_namespace, for_anim_scene, messager
    )


def get_namespace(casting_info):
    # Last time I checked, layout_casting and each anim_casting where a list of:
    # bank, asset_type, name, index, namespace, for_anim
    # so:
    return casting_info[4]


def str_change_in_file(src_path, replace_map, dst_path):
    '''
    Reads src_path content, apply replace_map, save to dst_path
    replace_map must be a 2D list of (regexp, new_value_with_capture_tokens)
    '''

    import re

    with open(src_path, 'rb') as r:
        content = r.read()

    for (pattern, repl) in replace_map:
        content = re.sub(pattern, repl, content)
    # time.sleep(0.5) # We has issue that come from the rvs file-system (But I think this is useless.)

    dst_dir = os.path.dirname(dst_path)
    if not os.path.exists(dst_dir):
        os.makedirs(dst_dir)
    with open(dst_path, 'wb') as w:
        w.write(content)


def split_layout(layout_scene, anim_scene, first, last, layout_casting, anim_casting, messager):
    
    messager = messager or print_message
    
    messager('Spliting %s for %r [%s->%s]' % (layout_scene, anim_scene, first, last))

    layout_namespaces = set()
    for casting_info in layout_casting:
        layout_namespaces.add(get_namespace(casting_info))
    messager(' namespaces in layout: %r' % layout_namespaces)
        
    anim_namespaces = set()
    for casting_info in anim_casting:
        anim_namespaces.add(get_namespace(casting_info))
    messager(' namespaces in anim: %r' % anim_namespaces)
    
    namespaces_to_uncheck = layout_namespaces - anim_namespaces
    messager(' namespaces to unload: %r' % namespaces_to_uncheck)

    # ---- Create Map
    replace_map = [
        (
            r'playbackOptions -min \d+ -max \d+ -ast \d+ -aet \d+', 
            'playbackOptions -min %i -max %i -ast %i -aet %i' % (first, last, first, last)
        ),
    ]
    
    # - Unload refs
    for namespace in namespaces_to_uncheck:
        replace_map += [
            (
                r'file -rdi 1 -ns "%s" -rfn ' % namespace,
                r'file -rdi 1 -ns "%s" -deferReference 1 -rfn ' % namespace,
            ),
        ]
        
    str_change_in_file(layout_scene, replace_map, anim_scene)
    utils.publish_file(anim_scene, 'Initialized by Layout split', True, messager)


def bake_anim(maya_settings, anim_scene, alembic_path, alembic_write_path, bksn_set_patterns,
              attr_sets_to_bake, attr_values_to_store, attr_bake_name, messager):

    messager = messager or print_message
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.bake_anim()' % (__name__,))

    if not os.path.isdir(os.path.dirname(alembic_write_path)):
        raise ValueError('The folder for alembic archive does not exists: %r' % (alembic_path,))

    maya.open_scene(anim_scene, maya_settings, messager)
    to_bake = maya.bake_sets_to_shape_transforms(attr_sets_to_bake, attr_values_to_store, attr_bake_name, messager)
    start, end, step, nb_frames = maya.get_bake_range(messager)
    bksn_shapes = maya.get_selection_set_shapes(bksn_set_patterns, skip_layout=True, messager=messager)
    maya.export_alembic_cache(alembic_path, to_bake + bksn_shapes, messager, with_cams=True, start=start, end=end)

    utils.publish_file(alembic_path, '(Re)Baked', True, messager)


def cook_archive(maya_settings, inputs, to_keep, replacements_namespaces, cooked_scene, messager):
    """
    :param maya_settings:
    :param inputs: list of Maya inputs (dict with
     { path: Alembics or Maya scene, position: tuple xyz, namespace: string})
    :param to_keep: should be removed ! Used for filtering scene after inputs importation
    :param replacements_namespaces: list of replacements of shapes (tuple of namespaces to_replace and replacer)
    :param cooked_scene:
    :param messager:
    :return:
    """
    messager = messager or print_message
    
    from . import maya

    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.cook_archive()' % (__name__,))

    maya.open_new_scene(cooked_scene, maya_settings, messager)

    maya._ensure_alembic_loaded(messager)
    for input in inputs:
        path = input["path"]
        namespace = input.get('namespace')
        if input.get('as_reference', False):
            new_nodes = maya.add_reference(path, namespace, messager)
        else:
            new_nodes = maya.import_file(path, namespace, messager)
        maya.set_vray_selection_attributes(new_nodes, messager)

    if to_keep:
        maya.filter_scene(to_keep, messager)

    visited = set()
    for to_replace_namespace, replacer_namespace in replacements_namespaces:
        maya.process_replacement(to_replace_namespace, replacer_namespace, False, visited, messager=messager)

    maya.save_scene(messager)
    utils.publish_file(cooked_scene, '(Re)Cooked', True, messager)


def cook_hair_scene(maya_settings, hair_scene, anim_scene, asset_hair_scene, scalp_set_name, asset_name, asset_id, playback_range, messager):
    messager = messager or print_message
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.cook_hair_scene()' % (__name__,))

    messager('====> cook_hair_scene'+repr((maya_settings, hair_scene, anim_scene, asset_hair_scene, scalp_set_name, asset_name, asset_id, playback_range)))

    anim_ns = 'AnimBake'
    asset_hair_ns = 'Hair'

    ensure_file_exists(hair_scene, True, default_maya_content(hair_scene), messager)

    maya.open_scene(hair_scene, maya_settings, messager)
    first, last = playback_range
    maya.set_range(first, last, messager)
    maya.add_reference(anim_scene, anim_ns, messager)
    maya.add_reference(asset_hair_scene, asset_hair_ns, messager)

    try:
        maya.cook_hair(asset_name, asset_id, anim_ns, asset_hair_ns, scalp_set_name, messager)
    except RuntimeError:
        maya.save_scene(messager)
        raise

    maya.save_scene(messager)
    utils.publish_file(hair_scene, message='Initialized.', also_validate=True, messager=messager)


def bake_hair(asset_type, asset_name, asset_namespace, maya_settings,
              hair_scene, export_path, vrak_basename, also_validate, messager):
    messager = messager or print_message

    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.bake_hair()' % (__name__,))
    
    messager('====> bake_hair'+repr((hair_scene, export_path)))
    maya.open_scene(hair_scene, maya_settings, messager)
    exported = maya.bake_hair(export_path, messager)

    vrak_path = os.path.join(export_path, vrak_basename)
    
    vrak_content = ['# Vrak Fur Loading\n\n']
    for cache_path, yeti_node_name in exported:
        epath = 'ASSETS/%s/%s/%s/FUR_CACHE/%s' % (asset_type, asset_name, asset_namespace, yeti_node_name)
        vrak_content.extend([
            "set_kind(%r, 'YetiFurCache')"%(epath,),
            "set(%r, cache_path=%r)"%(epath, cache_path),
            "set(%r, user_attribute=%r)"%(epath, asset_name),
        ])
    with open(vrak_path, 'w') as fh:
        fh.write('\n'.join(vrak_content)+'\n')
    
    utils.publish_file(export_path, '(Re)Bake Hair', also_validate, messager)
    

def init_lighting_scene(maya_settings, lighting_scene, first, last, inputs, replacements_namespaces, messager):
    messager = messager or print_message
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.init_lightin_scene()' % (__name__,))

    maya.open_new_scene(lighting_scene, maya_settings, messager)

    maya.activate_vray(messager)
    maya.create_global_render_layer('VRAK', messager)
    maya.apply_maya_settings(maya_settings, messager)
    maya.apply_vray_settings(maya_settings, messager)
    maya.set_range(first, last, messager)

    for input in inputs:
        path = input["path"]
        namespace = input.get("namespace")
        if input.get("as_reference", True):
            maya.add_reference(path, namespace or '', messager)
        else:
            maya.import_file(path, namespace or '', messager)

    visited = set()
    for to_replace_namespace, replacer_namespace in replacements_namespaces:
        maya.process_replacement(to_replace_namespace, replacer_namespace, False, visited, messager=messager)

    maya.save_scene_as(lighting_scene, messager)


def import_files(files_by_namespace, messager=None):
    messager = messager or print_message

    from . import maya
    for namespace, files in files_by_namespace.items():
        for file in files:
            messager(file)
            base, ext = os.path.splitext(file)
            if ext in ('.ma', '.mb'):
                maya.add_reference(file, namespace, messager)
    maya.save_scene(messager)


def add_reference(reference_path, namespace='', messager=None):
    messager = messager or print_message

    from . import maya
    maya.add_reference(reference_path, namespace, messager)


def import_file(reference_path, namespace='', messager=None):
    messager = messager or print_message

    from . import maya
    maya.import_file(reference_path, namespace, messager)


def init_lighting_stage(vrak_stage, pipe_stages, asset_stages, messager):
    messager = messager or print_message
    
    messager('Init Lighting Vrak Stage')
    
    stage_script = []
    stage_script += ['#']
    stage_script += ['# Lighting Stage %s' % (vrak_stage,)]
    stage_script += ['# Initalized by %s.init_lighting_stage()' % (__name__,)]
    stage_script += ['#']

    stage_script += ['']
    stage_script += ['# - Pipe Stages -']
    messager('Adding Pipe Stages Layers...')
    for stage_path in pipe_stages:
        messager('Adding Layer %r'%stage_path)
        stage_script += ['include(%r, under="")' % (stage_path,)]
        
    stage_script += ['']
    stage_script += ['# - Asset Stages -']
    messager('Adding Asset Stages Layers...')
    for stage_path in asset_stages:
        messager('Adding Layer %r'%stage_path)
        stage_script += ['include(%r, under="")' % (stage_path,)]
    
    stage_script += ['']

    utils.save_to_file(vrak_stage, stage_script, messager)
    utils.publish_file(vrak_stage, message='Initialized.', also_validate=True, messager=messager)


def handle_baked_assignations(messager):
    from . import maya

    messager = messager or print_message

    maya.assign_from_baked_assignations(None, messager)


def init_for_cfx_scene(maya_settings, for_cfx_scene, anim_archive_read_path, filter_attr_name, filter_attr_values, messager):
    messager = messager or print_message
    
    messager('Init For-CFX Scene %s' % (for_cfx_scene,))
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.init_for_cfx_scene()' % (__name__,))
    
    ok, why = utils.can_write(for_cfx_scene, True, messager)
    if not ok:
        raise Exception('Cannot save cooked scene: %s' % (why,))
    
    maya.open_new_scene(for_cfx_scene, maya_settings, messager)
    maya.import_alembic_cache(anim_archive_read_path, None, "_ASSETS_", messager)
    maya.filter_shape_by_attr(filter_attr_name, filter_attr_values, delete_others=True, messager=messager)
    maya.save_scene(messager)
    utils.publish_file(for_cfx_scene, '(Re)Init from Anim Archive', True, messager)


def init_cfx_scene(maya_settings, for_cfx_scene, cfx_scene, first, last, messager):
    messager = messager or print_message
    
    messager('Init CFX Scene %s' % (cfx_scene,))
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.init_cfx_scene()' % (__name__,))
    
    if not os.path.exists(for_cfx_scene):
        raise Exception('A VALID For-Cfx scene does not exists, cannot create Cfx scene (%r)' % (for_cfx_scene,))

    ensure_file_exists(cfx_scene, True, default_maya_content(cfx_scene), messager)
        
    maya.open_scene(cfx_scene, maya_settings, messager)
    maya.add_reference(for_cfx_scene, 'For_Cfx', messager)
    maya.set_range(first, last, messager)
    maya.save_scene(messager)
    also_validate = False  # WE DONT VALIDATE, THIS SCENE NEEDS TO BE WORKED !
    utils.publish_file(cfx_scene, '(Re)Init', also_validate, messager)


def export_cfx(cfx_scene, cfx_archive_path, cfx_archive_write_path, cfx_set_patterns, messager):

    messager = messager or print_message
    
    messager('Export CFX to alembic archive %s' % (cfx_archive_write_path,))
    
    from . import maya
    if not maya.is_mayapy(messager):
        raise Exception('You must be in maya to execute %s.export_cfx()' % (__name__,))

    if not os.path.isdir(os.path.dirname(cfx_archive_write_path)):
        raise ValueError('The folder for cfx archive does not exists: %r' % (cfx_archive_path,))

    maya.open_scene(cfx_scene, maya_settings=None, messager=messager)
    maya.bake(cfx_archive_write_path, cfx_set_patterns, with_cams=False, messager=messager)
    
    utils.publish_file(cfx_archive_path, '(Re)Baked CFX', True, messager)
