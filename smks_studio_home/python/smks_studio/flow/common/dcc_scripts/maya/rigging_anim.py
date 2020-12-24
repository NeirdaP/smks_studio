# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from . import utils


def get_bake_range(messager, start=-1, end=-1):
    '''
    Returns the start, end, step and nb frames that would be baked.
    '''
    messager('Fetching Bake range from playbackOptions.')

    import maya.cmds  # @UnresolvedImport

    if start - end == 0:
        start = maya.cmds.playbackOptions(q=True, min=True)
        end = maya.cmds.playbackOptions(q=True, max=True)
    end = max(start + 1, end)
    step = 1
    nb_frames = int(((end - start) + 1) / step)

    messager('  -> %s to %s by %s (%s frames)' % (start, end, step, nb_frames))
    return start, end, step, nb_frames


def has_keyframes(first, last):
    import maya.cmds  # @UnresolvedImport

    maya.cmds.select(maya.cmds.ls('*'))
    return bool(maya.cmds.keyframe(time=(first, last), query=True, valueChange=True, timeChange=True))


def remove_keys(first, last, messager):
    messager('Remove keys from %r to %r' % (first, last))

    import maya.cmds  # @UnresolvedImport

    maya.cmds.select(maya.cmds.ls("*"))
    maya.cmds.currentTime(first - 1)
    maya.cmds.cutKey(time=(first, last), option='keys')


def shift_keys(first, last, time_shift, messager):
    messager('Shift keys from %r to %r by %r' % (first, last, time_shift))

    import maya.cmds  # @UnresolvedImport

    maya.cmds.select(maya.cmds.ls("*"))
    maya.cmds.keyframe(edit=True, relative=True, timeChange=int(time_shift),
                       time=(int(first), int(last)))


def add_to_bksn(objects, bksn_set_name, messager=None):
    messager = messager or utils.print_message

    utils.add_objects_to_set(objects, bksn_set_name, messager)


def init_shad_anim(maya_settings, setup_scene, bksn_set_name, shad_anim_scene, messager=None):
    messager = messager or utils.print_message

    utils.open_new_scene(shad_anim_scene, maya_settings, messager)
    if not os.path.isfile(shad_anim_scene):
        utils.save_scene(messager)
    utils.add_reference(setup_scene, namespace='Setup', messager=messager)

    try:
        utils.assert_selection_set_exists('Setup:' + bksn_set_name, messager)
    except Exception as error:
        messager('[WARNING] while checking bksn selection set: %s' % (error,))

    utils.save_scene(messager)


def init_setup_scene_with_mod(maya_settings, setup_scene, mod_scene, messager=None):
    messager = messager or utils.print_message

    if not os.path.exists(setup_scene):
        utils.init_maya_scene(setup_scene, messager)

    utils.open_new_scene(setup_scene, maya_settings, messager)

    utils.ensure_reference(mod_scene, 'mod', messager)
    utils.save_scene(messager)


def init_setup_with_body_template(maya_settings, body_template, setup_filename, messager=None):
    messager = messager or utils.print_message

    utils.open_new_scene(setup_filename, maya_settings, messager)

    if not os.path.isfile(setup_filename):
        utils.save_scene(messager)
    utils.import_file(body_template, '', preserve_references=True, messager=messager)
    utils.save_scene(messager)


def split_layout(layout_scene, anim_scene, shots_start_frame, first, last,
                 references, messager=None):
    messager = messager or utils.print_message

    messager(
        'Spliting %s for %r [%s->%s] (start_override: %r)' % (layout_scene, anim_scene, first, last, shots_start_frame))
    messager(' references: %r' % references)

    utils.open_scene(layout_scene, None, messager)
    original_first, original_last = utils.get_range(messager)
    duration = last - first
    start_frame_to_keep = int(original_first - duration)
    end_frame_to_keep = int(original_last + duration)
    with utils.tempory_context():
        if shots_start_frame:
            if has_keyframes(start_frame_to_keep, end_frame_to_keep):
                pass
            try:
                shift_keys(start_frame_to_keep, end_frame_to_keep, shots_start_frame - first,
                                messager)
            except RuntimeError as e:
                messager("ERROR: %r" % e)
            utils.set_range(shots_start_frame, shots_start_frame + duration, messager)
        else:
            shots_start_frame = first
            utils.set_range(first, last, messager)

        for namespace, to_load in references.items():
            if not to_load:
                utils.unload_reference(namespace, messager)
            else:
                try:
                    utils.ensure_reference(utils.reference_path(namespace), namespace, messager)
                except Exception as e:
                    import traceback
                    messager("Error when loading %r: %r\n%s\n" % (namespace, e, traceback.format_exc()))
        utils.save_scene(anim_scene, messager)
        if shots_start_frame != first:
            shift_keys(0 - duration, 200 + duration, first - shots_start_frame,
                            messager)
        utils.set_range(original_first, original_last, messager)
    utils.rename_current_scene(layout_scene, messager)


def bake_anim(alembic_write_path, bksn_set_patterns, to_skip_set_patterns, first, last, messager,
              samples=1, progress_visitor=None):
    from . import bake
    messager = messager or utils.print_message

    bksn_shapes = set()
    for pattern in bksn_set_patterns:
        messager("Search shapes for set pattern %r" % pattern)
        bksn_shapes.update(utils.get_shapes(utils.list_set_content(pattern), messager))

    # shapes_to_skip = set()
    # for pattern in to_skip_set_patterns:
    #     messager("Search shapes to skip for set pattern %r" % pattern)
    #     shapes_to_skip.update(maya.get_shapes(maya.list_set_content(pattern), messager))

    bake.export_alembic_cache(alembic_write_path, list(bksn_shapes), messager, with_cams=True,
                         samples=samples, progress_visitor=progress_visitor, start=first, end=last)


def make_controller(name, node, dimensions=None):
    import maya.cmds as cmds
    import logging
    import sys

    from smks_core.rigging import create
    from smks_core.utils.maya.bounding_boxes import get_node_dimensions
    from smks_core.utils.maya.lib import ALL_AXES

    logging.getLogger("smks_core").setLevel(logging.DEBUG)

    if dimensions is None:
        dimensions = get_node_dimensions(node)
    if sum(dimensions) < 0.001:
        dimensions = [1, 1, 1]
    controller = create.create_preset_curve(scale=dimensions, shape_direction=ALL_AXES[1], name=name)

    controller = cmds.ls(str(controller), l=True)
    try:
        cmds.parent(node, controller)
    except Exception as e:
        print("Cannot parent %s to %s: %s" % (node, controller, e))
