# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import os

from . import utils


try:
    import maya.cmds as cmds
except ImportError:
    cmds = None


def get_bake_range(messager, start=-1, end=-1):
    '''
    Returns the start, end, step and nb frames that would be baked.
    '''
    messager('Fetching Bake range from playbackOptions.')

    if start - end == 0:
        start = cmds.playbackOptions(q=True, min=True)
        end = cmds.playbackOptions(q=True, max=True)
    end = max(start + 1, end)
    step = 1
    nb_frames = int(((end - start) + 1) / step)

    messager('  -> %s to %s by %s (%s frames)' % (start, end, step, nb_frames))
    return start, end, step, nb_frames


def has_keyframes(first, last):
    cmds.select(cmds.ls(["*", "*::*"]))
    return bool(cmds.keyframe(time=(first, last), query=True, valueChange=True, timeChange=True))


def remove_keys(first, last, attributes=None, messager=None, changes=None):
    """
    :param int first: first frame of the range to delete
    :param int last: last frame of the range to delete
    :param list[str] attributes: list of all attributes from which we delete keyframes, if None, it will remove all
    keyframes of the scene
    :param (str)->None messager: function to use to display some info
    :param maya.api.OpenMayaAnim.MAnimCurveChange changes: all changes involved by some programmed modification
    of animCurves, it allows to undo these changes after doing all modifications
    """
    import maya.api.OpenMaya as om
    import maya.api.OpenMayaAnim as oma

    messager = messager or utils.print_message
    messager('Remove keys from %r to %r' % (first, last))

    if not attributes:
        curves = cmds.ls(type="animCurve")
    else:
        curves = cmds.listConnections(attributes, type="animCurve")

    anim_curves = _filter_to_keep_only_temporal(curves)
    cmds.select(anim_curves)
    sel = om.MGlobal.getActiveSelectionList()

    if not changes:
        changes = oma.MAnimCurveChange()

    for i in range(sel.length()):
        object = sel.getDependNode(i)
        if object.apiType() < om.MFn.kAnimCurve or object.apiType() > om.MFn.kAnimCurveUnitlessToUnitless:
            continue

        curve = oma.MFnAnimCurve(object)
        k = 0
        while k < curve.numKeys:
            try:
                time = curve.input(k).value
            except AttributeError:
                time = curve.input(k)
            if first < time < last:
                curve.remove(k, changes)
            else:
                k += 1
    return changes

def _filter_to_keep_only_temporal(self, curves):
    """
    Filter animation curves by keeping only temporaly animated ones
    """
    ANIM_CURVE_TYPES = [f'animCurve{_}' for _ in ('TL', 'TU', 'TA', 'TT')]
    anim_curves = []
    for curve in curves:
        if cmds.nodeType(curve) in ANIM_CURVE_TYPES:
            anim_curves.append(curve)
    return anim_curves


def get_animation_keys(first=-1, last=-1, attributes=None, messager=None):
    import maya.api.OpenMaya as om
    import maya.api.OpenMayaAnim as oma

    messager = messager or utils.print_message
    messager('Fetch keys from %r to %r' % (first, last))

    if not attributes:
        curves = cmds.ls(type="animCurve")
    else:
        curves = cmds.listConnections(attributes, type="animCurve")

    cmds.select(curves)
    sel = om.MGlobal.getActiveSelectionList()

    keys = dict()

    for i in range(sel.length()):
        object = sel.getDependNode(i)
        if object.apiType() < om.MFn.kAnimCurve or object.apiType() > om.MFn.kAnimCurveUnitlessToUnitless:
            continue

        curve = oma.MFnAnimCurve(object)
        k = 0
        if cmds.listConnections(curve.name(), d=False, s=True, plugs=True) or []:
            continue
        origin = set(cmds.listConnections(curve.name(), d=True, s=False, plugs=True) or [])
        if len(origin) != 1:
            continue
        origin = next(iter(origin))

        keys[origin] = dict()
        while k < curve.numKeys:
            time = curve.input(k)
            try:
                time = time.value
            except AttributeError:
                time = time
            if first == last == -1 or first < time < last:
                keys[origin][time] = curve.value(k)
            k += 1
    return keys


def get_animation_keys_by_frames(first=-1, last=-1, attributes=None, messager=None):
    import maya.api.OpenMaya as om
    import maya.api.OpenMayaAnim as oma

    messager = messager or utils.print_message
    messager('Fetch keys from %r to %r' % (first, last))

    if not attributes:
        curves = cmds.ls(type="animCurve")
    else:
        curves = cmds.listConnections(attributes, type="animCurve")

    cmds.select(curves)
    sel = om.MGlobal.getActiveSelectionList()

    keys = dict()

    for i in range(sel.length()):
        object = sel.getDependNode(i)
        if object.apiType() < om.MFn.kAnimCurve or object.apiType() > om.MFn.kAnimCurveUnitlessToUnitless:
            continue

        curve = oma.MFnAnimCurve(object)
        k = 0
        if cmds.listConnections(curve.name(), d=False, s=True, plugs=True) or []:
            continue
        origin = set(cmds.listConnections(curve.name(), d=True, s=False, plugs=True) or [])
        if len(origin) != 1:
            continue
        origin = next(iter(origin))

        while k < curve.numKeys:
            time = curve.input(k)
            try:
                time = time.value
            except AttributeError:
                time = time
            if first == last == -1 or first < time < last:
                try:
                    keys[time][origin] = curve.value(k)
                except KeyError:
                    keys[time] = dict({origin: curve.value(k)})
            k += 1
    return keys


def remove_objects_animation_keys(objects, first=None, last=None, messager=None):
    """
    Remove all keyframes of the given objects in the given range. To remove
    all keyframes, set first and last to None (default behavior)
    :param list[str] objects: list of objects of which keyframes must be removed
    :param first: first frame to take
    :param last: last frame to take
    """
    if not messager:
        messager = utils.print_message
    messager('Remove keys from {} to {} of {} objects'.format(
        first, last, len(objects))
    )

    time = ()
    if first is not None and last is not None:
        time = (first, last)
    cmds.cutKey(objects, clear=True, time=time, option='keys')


def animated_attributes(first, last):
    return cmds.listConnections(cmds.ls(type="animCurve"), plugs=True) or []


def offset_keyframes(first, last, time_offset, messager):
    messager('Offset keys from %r to %r by %r' % (first, last, time_offset))

    first, last, time_offset = int(first), int(last), int(time_offset)
    attributes = animated_attributes(first, last)
    try:
        cmds.keyframe(attributes, edit=True, relative=True, timeChange=time_offset, time=(first, last), option="segmentOver")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("Cannot offset {} attributes at the same time".format(len(attributes)))
    else:
        return

    for attr in attributes:
        try:
            cmds.keyframe(attr, edit=True, relative=True, timeChange=time_offset, time=(first, last), option="segmentOver")
        except Exception as e:
            messager("\t Cannot offest %s: %s\t\tTrying another way..." % (attr, e))
            object, attr = attr.rsplit('.', 1)
            try:
                cmds.cutKey(object, attribute=attr, time=(first, last), option="keys")
                cmds.pasteKey(object, attribute=attr, time=(first+time_offset, last+time_offset), option="replace")
            except Exception as e2:
                messager("\t\tFailed: %s" % e2)
            else:
                messager("\t\tSucceed.")


def add_to_bksn(objects, bksn_set_name, messager=None):
    messager = messager or utils.print_message

    utils.add_objects_to_set(objects, bksn_set_name, messager)


def create_additional_anim_output(messager=None):
    from .utils import assert_selection_set_exists
    messager = messager or utils.print_message
    messager("Ensuring the additional_anim_output set exists.")

    try:
        assert_selection_set_exists("additional_anim_output", messager)
    except:
        cmds.sets(name="additional_anim_output")


def init_shad_anim(maya_settings, setup_scene, bksn_set_name, shad_anim_scene, messager=None):
    messager = messager or utils.print_message

    utils.open_new_scene(shad_anim_scene, maya_settings, messager)
    if not os.path.isfile(shad_anim_scene):
        utils.save_scene()
    utils.add_reference(setup_scene, namespace='Setup', messager=messager)

    try:
        utils.assert_selection_set_exists('Setup:' + bksn_set_name, messager)
    except Exception as error:
        messager('[WARNING] while checking bksn selection set: %s' % (error,))

    utils.save_scene()


def init_asset_anim(maya_settings, for_anim_scene, anim_scene, messager=None):
    messager = messager or utils.print_message

    utils.open_new_scene(anim_scene, maya_settings, messager)
    if not os.path.isfile(for_anim_scene):
        utils.save_scene()
    utils.add_reference(for_anim_scene, namespace='ForAnim', messager=messager)
    utils.save_scene()


def init_setup_scene_with_mod(maya_settings, setup_scene, mod_scene, asset, type_ref='Mod', do_actorize=False, messager=None):
    from smks_studio.flow.common.dcc_scripts.maya import utils
    from third_party.smks_core.api.smks_studio import actorize

    messager = messager or utils.print_message

    utils.open_new_scene(setup_scene, maya_settings, messager)

    if type_ref == 'Mod Reference':
        utils.ensure_reference(mod_scene, namespace='mod', messager=messager)
        maya_meshes = utils.reference_roots(ref='mod')
        if do_actorize:
            if len(maya_meshes):
                actorize(maya_meshes, asset=asset)
    elif type_ref == 'Mod':
        utils.import_file(mod_scene)
        maya_mesh = utils.ls(transforms=True)
        if do_actorize:
            actorize(maya_mesh, asset=asset)
    else:
        pass

    utils.save_scene()


def init_setup_with_body_template(maya_settings, body_template, setup_filename, messager=None):
    messager = messager or utils.print_message

    utils.open_new_scene(setup_filename, maya_settings, messager)

    if not os.path.isfile(setup_filename):
        utils.save_scene()
    utils.import_file(body_template, '', preserve_references=True, messager=messager)
    utils.save_scene()


def offset_time(start, end, time_offset, messager=None):
    """
    Offsets animation and simulation times by time_offset into the given range.
    Also offsets Alembic Bake, Particle Simulation (nParticle), Point Emitter
    :param start:
    :param end:
    """
    messager = messager or utils.print_message
    messager("Offset time from {} to {} by {}".format(start, end, time_offset))

    try:
        offset_keyframes(start, end, time_offset, messager)
    except RuntimeError as e:
        messager("ERROR: %r" % e)

    for node in (cmds.ls(type="AlembicNode") + cmds.ls(type="audio")):
        offset_value = cmds.getAttr('{0}.offset'.format(node))
        camera_offset = offset_value + time_offset
        cmds.setAttr('{0}.offset'.format(node), camera_offset)

    to_offset = []

    for particule in cmds.ls(type="nParticle"):
        attribute = "%s.startFrame" % particule
        connection = cmds.listConnections(attribute, s=True, d=False, plugs=True)
        while connection and 'animCurve' not in cmds.objectType(connection[0].split('.')[0]):
            attribute = connection[0]
            connection = cmds.listConnections(attribute, s=True, d=False, plugs=True)
        to_offset.append(attribute)

    for particule in cmds.ls(type="pointEmitter"):
        attribute = "%s.rate" % particule
        connection = cmds.listConnections(attribute, s=True, d=False, plugs=True)
        while connection and 'animCurve' not in cmds.objectType(connection[0].split('.')[0]):
            attribute = connection[0]
            connection = cmds.listConnections(attribute.split('.output')[0].split('.outColor')[0], s=True, d=False,
                                              plugs=True)
        if 'frame' in attribute.lower():
            to_offset.append(attribute)

    for attribute in to_offset:
        keyframes = cmds.keyframe(attribute, q=True, valueChange=True, timeChange=True)
        if keyframes:
            for i in range(int(len(keyframes) / 2)):
                key_i = i * 2
                time, value = keyframes[key_i], keyframes[key_i + 1]
                cmds.keyframe(attribute, e=True, time=(time, time), valueChange=value + time_offset)
        else:
            cmds.setAttr(attribute, cmds.getAttr(attribute) + time_offset)


def split_layout(layout_scene, anim_scene, shots_start_frame, first, last,
                 references, original_first=None, original_last=None,
                 to_keep=None, split_visitor=None, preroll=0, messager=None):
    """
    Cut a scene according to given range and send it to a new scene.
    The animations are shifted to bring the given range to the start of the scene.
    It Also removed references that are not used.

    :param preroll: preroll frames to add in the scene range
    :param layout_scene: source scene file to split
    :param anim_scene: destination scene
    :param shots_start_frame: start frame.
    :param first: start frame to take
    :param last: last frame to take
    :param dict[str, bool] references: dict of reference to keep
    :param original_first: first frame of the layout
    :param original_last: last frame of the layout
    :param to_keep: additional objects to delete
    :param split_visitor: additional process to execute before saving new scene
    :param messager: messager printer
    :return:
    """

    messager = messager or utils.print_message

    messager(
        'Spliting {} for {} [{}->{}] (start_override: {})'
        '\n\tPreroll: {}'.format(
            layout_scene, anim_scene, first, last, shots_start_frame, preroll
        )
    )
    messager(' references: %r' % references)

    if original_first is None or original_last is None:
        original_first, original_last = utils.get_range()

    messager("\t Original scene: {} -> {}".format(original_first, original_last))
    duration = last - first
    original_duration = original_last - original_first
    to_keep = to_keep or []

    # load all needed references
    for namespace, to_load in references.items():
        if not to_load:
            continue
        try:
            utils.load_reference(namespace, messager=messager)
        except Exception as e:
            import traceback
            messager("Error when loading {}: {}\n{}\n".format(
                namespace, e, traceback.format_exc()
            ))
        else:
            ref_node = namespace if namespace.endswith("RN") else namespace + "RN"
            to_keep += cmds.referenceQuery(ref_node, nodes=True)

    with utils.temporary_context():
        messager("Set new range...")
        if shots_start_frame:
            # destination - start
            offset_value = shots_start_frame - first
            start_frame_to_keep = int(original_first - duration)
            end_frame_to_keep = int(original_last + duration)

            if offset_value != 0:
                offset_time(start_frame_to_keep, end_frame_to_keep, offset_value, messager)

            first, last = shots_start_frame, shots_start_frame + duration

        utils.set_range(first, last, messager)

        messager("Get animated attributes...")
        attributes = animated_attributes(first-original_duration, last+original_duration)

        messager("Bake {} attributes at the first frame {}".format(len(attributes), first - preroll))
        cmds.currentTime(first)
        for attribute in attributes:
            try:
                value = cmds.getAttr(attribute)
            except RuntimeError as e:  # attribute have no data values
                print(e)
                continue
            if value is None:  # unknown behavior
                logging.getLogger("kabaret.smks_studio.maya").warning("value of {} is None".format(attribute))
                continue
            object, attribute = attribute.split(".", 1)
            cmds.setKeyframe(object, attribute=attribute, time=first - preroll, value=value)

        messager("Bake {} attributes at the last frame {}".format(len(attributes), last + preroll))
        cmds.currentTime(last)
        for attribute in attributes:
            try:
                value = cmds.getAttr(attribute)
            except RuntimeError as e:  # attribute have no data values
                print(e)
                continue
            if value is None:  # unknown behavior
                logging.getLogger("kabaret.smks_studio.maya").warning("value of {} is None".format(attribute))
                continue
            object, attribute = attribute.split(".", 1)
            cmds.setKeyframe(object, attribute=attribute, time=last + preroll, value=value)

        changes = remove_keys(first-original_duration, first-preroll-1, attributes, messager=messager)
        remove_keys(last+preroll+1, last+original_duration, attributes, messager=messager, changes=changes)

        if split_visitor:
            split_visitor()

        utils.export_scene(anim_scene, cmds.ls(to_keep), messager=messager)
        changes.undoIt()


def make_controller(name, node, dimensions=None):
    import logging
    from third_party.smks_core.api.smks_studio import get_node_dimensions, preset_curve, ALL_AXES

    logging.getLogger("smks_core").setLevel(logging.DEBUG)

    if dimensions is None:
        dimensions = get_node_dimensions(node)
    if sum(dimensions) < 0.001:
        dimensions = [1, 1, 1]
    controller = preset_curve(scale=dimensions, shape_direction=ALL_AXES[1], name=name)

    controller = cmds.ls(str(controller), l=True)
    try:
        cmds.parent(node, controller)
    except Exception as e:
        print("Cannot parent %s to %s: %s" % (node, controller, e))


def import_studiolib():
    import supa.third_party as lib
    import sys
    import os

    studiolib_face_path = os.path.join(
        os.path.dirname(lib.__file__), "studiolibrary")
    studiolib_python_path = os.path.join(studiolib_face_path, "src")
    if studiolib_python_path not in sys.path:
        sys.path.append(studiolib_python_path)


def export_anim_file(animPathToExport, file_path, objects=None, messager=None):

    import_studiolib()

    from studiolibrarymaya import animitem
    import maya.cmds as cmds
    import tempfile
    import shutil

    if objects is None:
        objects = cmds.ls(selection=True) or []

    animitem.load(animPathToExport, objects=objects, option='replace all', connect=False, currentTime=False)

    cmds.loadPlugin('fbxmaya.mll')
    file_type = "FBX export"

    try:
        os.makedirs(os.path.dirname(file_path))
    except OSError:
        pass

    messager('Exporting File %s as %s' % (file_path, file_type))

    tmpfile = tempfile.NamedTemporaryFile(suffix='.fbx', delete=False).name

    try:
        cmds.file(
            tmpfile,
            exportAll=True,
            force=True,
            type=file_type
        )
    except Exception as e:
        raise RuntimeError('Export of %s impossible because %s' % (file_type, e))

    shutil.move(tmpfile, file_path)
