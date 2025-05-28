"""
This module give several functions to manipulate Maya scene.
"""
import contextlib
import datetime
import fnmatch
import glob
import logging
import os
import re
import tempfile

import six
from six import string_types as basestring

from math import floor
from collections import defaultdict

from smks_studio.utils.file import (
    copy_file, UPDATE_IF_EXISTS
)

try:
    import maya.cmds as cmds
    import maya.mel as mel
    import maya.OpenMaya as OpenMaya
except (ImportError, SyntaxError) as e:
    import traceback
    logging.getLogger("kabaret.smks_studio.maya").exception(
        "Cannot import cmds ! You should use this module in Maya"
    )
    print("Aaaaaaaaaaaaaaaaq")
    traceback.print_exc()
    cmds = None
    mel = None
    OpenMaya = None

logger = None
_to_unit = {
    15: 'game', 24: 'film', 25: 'pal',
    30: 'ntsc', 48: 'show', 50: 'palf',
    60: 'ntscf',
}
_to_rate = dict([(value, key) for key, value in _to_unit.items()])
SMKS_ATTRIBUTE = 'smks_asset_namespace'
AXES_TRANSFORM_ATTRS = ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz')
TRANSFORM_ATTRS = ('translate', 'rotate', 'scale')


def print_message(*args):
    global logger
    if logger is None:
        logger = logging.getLogger('kabaret.smks_studio.maya')
    logger.debug(' '.join(str(a) for a in args))


def get_logger():
    global logger
    if logger is None:
        logger = logging.getLogger('kabaret.smks_studio.maya')
    return logger


@contextlib.contextmanager
def temporary_context():
    """
    Makes all instructions within the context (in the "with" instruction) temporary
    --> It stores these instructions in an undo context and undo it at the end
    """
    cmds.undoInfo(openChunk=True)
    e = None
    try:
        yield
    except Exception as e:
        import traceback
        traceback.print_exc()
    finally:
        cmds.undoInfo(closeChunk=True)
        try:
            cmds.undo()
        except RuntimeError:  # There are no more commands to undo.
            pass
        if e is not None:
            raise e

@contextlib.contextmanager
def excluded_from_context():
    """
    Excludes all instructions within the context (in the "with" instruction)
    """
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        yield
    finally:
        cmds.undoInfo(stateWithoutFlush=True)

@contextlib.contextmanager
def undoable():
    """
    Makes all instructions within the context (in the "with" instruction) undoable, if 
    a undo is performed after that, all these instructions will be cancelled
    """
    cmds.undoInfo(openChunk=True)
    try:
        yield
    finally:
        cmds.undoInfo(closeChunk=True)


@contextlib.contextmanager
def not_undoable():
    """
    Makes all instructions within the context (in the "with" instruction) not undoable
    these instructions cannot be undo
    """
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        yield
    finally:
        cmds.undoInfo(stateWithoutFlush=True)


def reset_pivots(objects):
    for obj in objects:
        cmds.move(0, 0, 0, "{}.scalePivot".format(obj), "{}.rotatePivot".format(obj))
        try:
            cmds.makeIdentity(obj, apply=True)
            cmds.deformer(obj, type='ffd')
            cmds.delete(obj, constructionHistory=True)
        except RuntimeError as e:
            print(e)


def remove_transforms(objects):
    for object in objects:
        for attr in AXES_TRANSFORM_ATTRS:
            if not cmds.attributeQuery(attr, node=object, exists=True):
                continue
            cmds.setAttr("%s.%s" % (object, attr), lock=False)
            try:
                if attr.startswith('s'):
                    cmds.setAttr("%s.%s" % (object, attr), 1)
                else:
                    cmds.setAttr("%s.%s" % (object, attr), 0)
            except RuntimeError:
                pass


def list_connections(object, **kwargs):
    """
    :param object: Maya object name
    :param kwargs: cmds.listConnections extra options (except connections and plugs)
    :return: dict of connections (keys are destination attributes, values are list of sources attrs)
    """
    connections = cmds.listConnections(object, c=True, plugs=True, **kwargs) or []
    i = 0
    result = dict()
    while i < len(connections):
        if connections[i] not in result:
            result[connections[i]] = []
        result[connections[i]].append(connections[i + 1])
        i += 2
    return result


def unlock_transforms(object, remove_connections=False, recursive=True):
    for attr in AXES_TRANSFORM_ATTRS:
        if not cmds.attributeQuery(attr, node=object, exists=True):
            continue
        obj_attr = "%s.%s" % (object, attr)
        cmds.setAttr(obj_attr, lock=False)
        if remove_connections:
            remove_attribute_incoming_connections(obj_attr)

    for attr in TRANSFORM_ATTRS:
        if not cmds.attributeQuery(attr, node=object, exists=True):
            continue
        cmds.setAttr("%s.%s" % (object, attr), lock=False)
    try:
        cmds.setAttr("%s.inheritsTransform" % object, lock=False)
        cmds.setAttr("%s.inheritsTransform" % object, True)
    except Exception:
        pass

    if recursive:
        for child in (cmds.listRelatives(object, children=True, f=True) or []):
            unlock_transforms(child, remove_connections=remove_connections, recursive=True)


@contextlib.contextmanager
def unlock_transforms_context(object):
    unlocked = []
    for attr in AXES_TRANSFORM_ATTRS:
        if not cmds.attributeQuery(attr, node=object, exists=True):
            continue
        object_attr = "%s.%s" % (object, attr)
        if cmds.getAttr(object_attr, lock=True):
            cmds.setAttr(object_attr, lock=False)
            unlocked.append(object_attr)

    for attr in TRANSFORM_ATTRS:
        if not cmds.attributeQuery(attr, node=object, exists=True):
            continue

        object_attr = "%s.%s" % (object, attr)
        if cmds.getAttr(object_attr, lock=True):
            cmds.setAttr(object_attr, lock=False)
            unlocked.append(object_attr)

    object_attr = "%s.inheritsTransform" % object
    if cmds.getAttr(object_attr, lock=True):
        try:
            cmds.setAttr("%s.inheritsTransform" % object, lock=False)
            cmds.setAttr("%s.inheritsTransform" % object, True)
        except Exception:
            pass
        else:
            unlocked.append(object_attr)

    yield

    for to_lock in unlocked:
        cmds.setAttr(to_lock, lock=True)


def lock_transforms(objects):
    if not isinstance(objects, list):
        objects = [objects]

    for object in objects:
        for attr in AXES_TRANSFORM_ATTRS:
            if not cmds.attributeQuery(attr, node=object, exists=True):
                continue
            cmds.setAttr("%s.%s" % (object, attr), lock=True)
        for attr in TRANSFORM_ATTRS:
            if not cmds.attributeQuery(attr, node=object, exists=True):
                continue
            cmds.setAttr("%s.%s" % (object, attr), lock=True)
        try:
            cmds.setAttr("%s.inheritsTransform" % object, lock=True)
        except Exception:
            pass


def apply_pipeline_scale(objects, ext, export_origin, scale_info):
    """
    Apply the proper scale considering the export origin and the scale that has already been applied.
    Also see : https://www.notion.so/supamonks/Scale-Rescale-Burrow-Inter-DCC-82860f3a463449ea85028830b1ac4a1b
    :param list objects: Imported objects on which the scale will be apply
    :param str ext: Extension of the import (can be .abc, .fbx)
    :param str export_origin: Origin of the export (can be "Maya", "Blender", "Houdini"
    :param scale_info: Scale that has already been applied
    :return: Tuple of the scale and the list of objects
    :rtype: (float,list)
    """
    if ext == ".abc":
        if export_origin == ("Blender", "Houdini"):
            scale = 10.0 * (1.0 / scale_info)
        else:
            scale = 1.0 / scale_info
    elif ext == ".fbx":
        if export_origin == ("Blender", "Houdini"):
            scale = 0.1 * (1.0 / scale_info)
        else:
            scale = 1.0 / scale_info
    else:
        scale = 1.0
        print("Scale for {} type of file is not defined".format(ext))

    scale_objects(objects, (scale, scale, scale,))
    return scale, objects


def scale_objects(objects, scale):
    objects = cmds.ls(objects, type="transform")
    for obj in objects:

        orig_scale = cmds.xform(obj, q=True, s=True)
        new_scale = []
        for scale1, scale2 in zip(scale, orig_scale):
            new_scale.append(scale1 * scale2)
        cmds.xform(obj, s=new_scale)


def apply_transforms(objects):
    """
    Apply transform matrix of objects and return to identity
    Unlock transforms if needed
    """
    for object in objects:
        for child in (cmds.listRelatives(object, allDescendents=True, fullPath=True) or []):
            unlock_transforms(child)
        unlock_transforms(object)

        cmds.makeIdentity(
            object, apply=True, translate=True, rotate=True, scale=True,
            normal=True, preserveNormals=True
        )


def freeze_vertices_transforms(objects):
    """
    Apply vertices transforms of the given objects
    """
    for object in objects:
        cmds.lattice(object, objectCentered=True)
        cmds.delete(object, constructionHistory=True)


def clear_transforms(objects):
    for object in objects:
        set_transformations(object, translates=(0, 0, 0), rotates=(0, 0, 0), scales=(1, 1, 1))


def ls(filter='', **kwargs):
    if not filter and kwargs:
        return cmds.ls(**kwargs)
    return cmds.ls(filter, **kwargs)


def select(filter='', **kwargs):
    if not filter and kwargs:
        return cmds.select(**kwargs)
    return cmds.select(filter, **kwargs)


def ensure_file_exists(path, force, default_file_content=None, messager=None):
    if os.path.exists(path) and not force:
        return False

    try:
        os.makedirs(os.path.dirname(path))
    except OSError:
        pass

    if not default_file_content:
        default_file_content = default_maya_content(path)
    with open(path, 'w') as fh:
        fh.write(default_file_content)


def init_file(filename, file_content=None, messager=None):
    messager = messager or print_message
    ensure_file_exists(filename, True, file_content, messager)


def default_maya_content(scene_filename):
    file_content = \
        "//Maya ASCII 2015 scene" \
        "//Name: %s" \
        "//Last modified: %s" \
        "//Codeset: 1252" \
        "requires maya \"2015\";"
    return file_content % (scene_filename, datetime.datetime.now().isoformat().replace('T', ' '))


def init_maya_scene(scene_filename, messager=None):
    default_content = default_maya_content(scene_filename)
    return init_file(scene_filename, default_content, messager)


def get_maya_time_unit(frame_rate):
    return _to_unit.get(frame_rate, '%sfps' % frame_rate)


def search_and_replace(pattern, replace_word, type="transform"):
    renamed = []
    for object in cmds.ls("::*{}*".format(pattern), type=type, sn=True):
        short_object = object.rsplit("|", 1)[-1]
        new = cmds.rename(object, short_object.replace(pattern, replace_word))
        if new != object:
            renamed.append(new)
    return renamed


def apply_maya_settings(settings, messager):
    """

    :param settings: dict with
     * padding=4
     * height=1080
     * frame_rate=25
     * start=-1 # do not set range start
     * end=-1 # do not set range end
     * width=1920
     * maya_project_path=<str>
     * user_away_path=<str>
    :param messager:
    :return:
    """
    messager("Apply settings %r" % settings)
    frame_rate = settings.get('frame_rate') or 25

    def set_frame_rate(rate):
        units = get_maya_time_unit(rate)
        cmds.currentUnit(time=units)
        cmds.optionVar(stringValue=('workingUnitTimeDefault', units))

    set_frame_rate(frame_rate)

    w = int(settings.get('width', 10))
    h = int(settings.get('height', 10))
    if w != -1:
        cmds.setAttr("defaultResolution.width", w)
    if h != -1:
        cmds.setAttr("defaultResolution.height", h)

    padding = settings.get('padding', 4)
    cmds.setAttr("defaultRenderGlobals.extensionPadding", padding)

    calculated_dar = w / (h * 1.0)
    cmds.setAttr("defaultResolution.deviceAspectRatio", calculated_dar)

    start = settings.get('start', -1)
    if start >= 0:
        cmds.playbackOptions(min=start)
    else:
        minimum = floor(cmds.playbackOptions(min=True, q=True))
        cmds.playbackOptions(min=minimum, ast=minimum)

    end = settings.get('end', -1)
    if end >= 0:
        cmds.playbackOptions(max=end)
    else:
        maximum = floor(cmds.playbackOptions(max=True, q=True))
        cmds.playbackOptions(max=maximum, aet=maximum)

    cmds.currentTime(cmds.playbackOptions(min=True, q=True), e=True)

    proj_path = settings.get('maya_project_path')
    if proj_path is None:
        messager('   Warning: Maya Project Path not found in settings.')
    else:
        try:
            os.makedirs(proj_path)
        except OSError:
            pass
        mel.eval('setProject("%s")' % proj_path)

    color_config = settings.get("ocio_config_file")
    if color_config and os.path.exists(color_config):
        rendering_space = settings.get("rendering_color_space")
        color_config = color_config.replace("\\", "/")
        messager('Applying color space %r' % rendering_space)
        cmds.colorManagementPrefs(e=True, configFilePath=color_config)
        cmds.colorManagementPrefs(e=True, cmEnabled=True)
        cmds.colorManagementPrefs(e=True, cmConfigFileEnabled=True)
        cmds.colorManagementPrefs(e=True, ocioRulesEnabled=True)

        monitor_space = settings.get("monitor_color_space")
        if not monitor_space.endswith("(ACES)"):
            monitor_space = monitor_space + " (ACES)"
        cmds.colorManagementPrefs(e=True, viewTransformName=monitor_space)
        cmds.colorManagementPrefs(e=True, renderingSpaceName=rendering_space)
        cmds.colorManagementFileRules('Default', edit=True, colorSpace='Utility - sRGB - Texture')

    user_away_path = settings.get('user_away_path')
    if user_away_path is None:
        messager('   Warning: User Away Path not found in settings.')
    else:
        try:
            os.makedirs(proj_path)
        except OSError:
            pass


def open_new_scene(scene_filename, maya_settings, messager=None):
    messager = messager or print_message

    messager('Opening Empty Scene for %r' % scene_filename)

    try:
        os.makedirs(os.path.dirname(scene_filename))
    except OSError:
        pass

    cmds.file(newFile=True, force=True)
    if scene_filename:
        cmds.file(rename=scene_filename)

    apply_maya_settings(maya_settings, messager)


def open_scene(scene_filename, maya_settings=None, messager=None, verbose=False, **kwargs):
    """
    Opens the scene and apply settings (unless maya_settings is None)
    """
    messager = messager or print_message

    old_prompt = cmds.file(q=True, prompt=True)
    cmds.file(prompt=verbose)

    messager('Opening Scene {} ({})'.format(scene_filename, kwargs))
    try:
        if os.path.realpath(cmds.file(sn=True, q=True)) != os.path.realpath(scene_filename):
            cmds.file(scene_filename, open=True, force=True, **kwargs)
            messager('Current Scene: {}'.format(cmds.file(sn=True, q=True)))
        else:
            messager('Current Scene is already {}'.format(scene_filename))
    except Exception as e:
        import traceback
        if hasattr(e, 'message'):
            message = e.message
        else:
            message = str(e)
        if "Unrecognized" in message:
            raise RuntimeError("Cannot open {}: {}".format(scene_filename, message))
        messager(traceback.format_exc())

    cmds.file(prompt=old_prompt)
    cmds.file(rename=os.path.abspath(scene_filename))
    if maya_settings is not None:
        apply_maya_settings(maya_settings, messager)


def rename_current_scene(scene_path, messager):
    messager('Rename scene into %r' % scene_path)
    try:
        os.makedirs(os.path.dirname(scene_path))
    except:
        pass
    cmds.file(rename=scene_path)


def current_scene_name():
    return os.path.basename(cmds.file(q=True, sn=True))


def current_scene_path():
    return cmds.file(q=True, sn=True)


def save_scene(scene_filename='', messager=None):
    import shutil

    messager = messager or print_message

    file_path = scene_filename or cmds.file(q=True, sn=True) or "untitled.ma"
    tmp_local_file = os.path.join(tempfile.gettempdir(), os.path.basename(file_path))

    try:
        os.makedirs(os.path.dirname(file_path))
    except OSError:
        pass
    cmds.file(rename=tmp_local_file)

    clean_maya_covid()

    attempt = 0
    while attempt < 3:
        try:
            if file_path.endswith('.ma'):
                messager('Saving ascii scene %r' % tmp_local_file)
                cmds.file(save=True, force=True, type="mayaAscii")
            else:
                messager('Saving binary scene %r' % tmp_local_file)
                cmds.file(save=True, force=True, type="mayaBinary")
        except Exception as e:
            messager("Error when saving %r" % e)
            for node in cmds.ls(type="unknown"):
                if cmds.objExists(node):
                    cmds.lockNode(node, l=False)
                    cmds.delete(node)
        else:
            break
        attempt = attempt + 1

    if attempt >= 3:
        cmds.file(save=True, force=True)

    with open(file_path, "w"):
        pass

    shutil.move(tmp_local_file, file_path)
    cmds.file(rename=file_path)

    messager("End save !")


def set_export_extra_attributes(object_list, messager=None):
    """
    Set export attributes 'smks_Export_Origin' and 'smks_Scale_info'
    :param object_list: List of object that will get the extra attributes
    :param (float) scale_info: Scale information of the export
    """
    messager = messager or print_message

    for obj in cmds.ls(object_list):
        try:  # Try except if the attribute already exists
            cmds.addAttr(obj, longName='smks_Export_Origin', dataType="string")
        except RuntimeError as error:
            messager(error)
        cmds.setAttr('{}.smks_Export_Origin'.format(obj), "Maya", type="string")


def save_copy(file_path, messager=None):
    messager = messager or print_message

    try:
        os.makedirs(os.path.dirname(file_path))
    except OSError:
        pass

    ext = file_path.rsplit('.', 1)[-1]
    if ext not in ('ma', 'mb'):
        file_path = file_path + ".ma"

    attempt = 0
    original_path = cmds.file(q=True, sn=True) or "Untitled.ma"
    cmds.file(rename=file_path)
    while attempt < 3:
        try:
            if file_path.endswith('.ma'):
                messager('Export ascii scene %r' % file_path)
                cmds.file(force=True, save=True, type="mayaAscii")
            else:
                messager('Export binary scene %r' % file_path)
                cmds.file(force=True, save=True, type="mayaBinary")
        except Exception as e:
            messager("Error when exporting %r" % e)
            for node in cmds.ls(type="unknown"):
                if cmds.objExists(node):
                    cmds.lockNode(node, l=False)
                    cmds.delete(node)
        else:
            break
        attempt = attempt + 1
    if attempt >= 3:
        cmds.file(force=True, save=True)
    cmds.file(rename=original_path)


def export_scene(file_path, objects=None, keep_reference=True, messager=None):
    messager = messager or print_message

    try:
        os.makedirs(os.path.dirname(file_path))
    except OSError:
        pass

    ext = file_path.rsplit('.', 1)[-1]
    if ext not in ('ma', 'mb'):
        file_path = file_path + ".ma"

    if file_path.endswith('.ma'):
        file_type = "mayaAscii"
    elif file_path.endswith(".mb"):
        file_type = "mayaBinary"
    else:
        raise ValueError("Cannot export file with extension {}".format(file_path.rsplit('.', 1)[-1]))

    if not objects:
        objects = cmds.ls(transforms=True)

    objects = cmds.ls(objects)

    attempt = 0
    while attempt < 3:
        cmds.select(objects, r=True, ne=True)
        messager("Exporting {}".format(objects))
        try:
            messager('Export {} scene {}'.format(file_type, file_path))
            cmds.file(
                file_path, force=True, exportSelected=True, type=file_type,
                preserveReferences=keep_reference
            )
        except Exception as e:
            messager("Error when exporting {}: {}".format(file_path, e))
            for node in cmds.ls(type="unknown"):
                if cmds.objExists(node):
                    cmds.lockNode(node, l=False)
                    cmds.delete(node)
        else:
            break
        attempt = attempt + 1
    if attempt >= 3:
        raise RuntimeError("Export {} to {} failed !".format(cmds.file(sn=True, q=True), file_path))


def set_namespace(objects, namespace):
    if not cmds.namespace(exists=namespace):
        cmds.namespace(add=namespace)
    for o in objects:
        cmds.rename(o, "{}:{}".format(namespace, o.rsplit(':', 1)[-1]))


def reap_reference(namespace, rmv_namespace=True):
    ref = namespace
    if not ref.endswith('RN'):
        ref += 'RN'

    if not cmds.objExists(ref):
        return

    ref_path = cmds.referenceQuery(ref, filename=True)
    cmds.file(ref_path, loadReference=ref)
    cmds.file(ref_path, importReference=True)

    if rmv_namespace:
        cmds.namespace(mergeNamespaceWithRoot=True, removeNamespace=namespace)


def reap_references(rmv_namespace=True, messager=None):
    messager = messager or print_message
    messager('Reaping scene references')

    ref_paths = cmds.file(query=True, reference=True)
    visited = set()
    while ref_paths:
        for path in ref_paths:
            visited.add(path)
            try:
                node = cmds.referenceQuery(path, referenceNode=True)
                cmds.referenceQuery(path, namespace=True)
            except RuntimeError as e:
                messager(str(e))
            else:
                if cmds.referenceQuery(node, isLoaded=True):
                    namespace = cmds.referenceQuery(path, namespace=True)
                    messager("Import file %s" % path)
                    cmds.file(path, importReference=True)
                    if rmv_namespace and namespace and len(namespace) > 1:
                        namespace = namespace[1:]
                        cmds.namespace(mergeNamespaceWithRoot=True, removeNamespace=namespace)
                else:
                    remove_reference(node)

        paths = cmds.file(query=True, reference=True) or list()
        ref_paths = [path for path in paths if path not in visited]


def reap_references_for_pattern(pattern, remove_namespace=False, messager=None):
    import fnmatch

    messager = messager or print_message
    messager('Reaping scene references')

    references = cmds.file(query=True, reference=True)
    ref_nodes = [cmds.referenceQuery(i, referenceNode=True) for i in references]

    for node in ref_nodes:
        try:
            if not cmds.referenceQuery(node, isLoaded=True):
                continue
        except RuntimeError as e:
            messager("The node %r is invalid: %s" % (node, e))
            cmds.lockNode(node, lock=False)
            cmds.delete(node)
            continue

        namespace = cmds.referenceQuery(node, namespace=True)
        namespace = namespace[1:]
        if fnmatch.fnmatch(namespace, pattern):
            messager("Import file %s" % node)
            file_path = cmds.referenceQuery(node, filename=True)
            cmds.file(file_path, importReference=True)
            if namespace and remove_namespace:
                cmds.namespace(mergeNamespaceWithRoot=True, removeNamespace=namespace)


def clean_ref_nodes(messager=None):
    messager = messager or print_message
    messager('Reaping scene references')

    ref_nodes = cmds.ls(references=True)
    for ref in ref_nodes:
        try:
            if not cmds.referenceQuery(ref, isLoaded=True):
                continue
        except RuntimeError as e:
            messager("The node %r is invalid: %s" % (ref, e))
            cmds.lockNode(ref, lock=False)
            cmds.delete(ref)
            continue


def list_objects_in_namespace(namespace, messager=None):
    if not messager:
        messager = print_message
    try:
        return cmds.ls(
            cmds.namespaceInfo(namespace, lod=True, r=True, dp=True),
            dagObjects=True
        )
    except RuntimeError:
        messager("WARNING: Cannot find %r namespace" % namespace)
    return []


def list_root_in_namespaces(namespace, messager=None):
    if not messager:
        messager = print_message
    try:
        objects = cmds.ls(cmds.namespaceInfo(namespace, lod=True, r=True, dp=True), transforms=True, l=True)
    except RuntimeError:
        messager("WARNING: Cannot find %r namespace" % namespace)
        return []
    roots = set()
    for object in objects:
        root = ''
        for part in object.split('|')[1:]:
            root += '|' + part
            if namespace in part.split(':'):
                roots.add(root)
                break
    return roots


def copy_attrs(src, dst, messager=None, to_skip=None):
    if not messager:
        messager = print_message
    if not to_skip:
        to_skip = {'visibility'}
    src_attrs = [attr for attr in cmds.listAttr(src, write=True) if attr not in to_skip]
    try:
        cmds.copyAttr(src, dst, values=True, attribute=sorted(src_attrs))
    except RuntimeError as e:
        messager(str(e))


def get_shapes(objects, messager=None):
    objects = cmds.listRelatives(objects, allDescendents=True, fullPath=True) or []
    to_export = set(cmds.ls(objects, shapes=True, l=True) or [])
    if messager:
        messager('  get %r shape(s).' % (len(to_export)))
    return list(to_export)


def get_shape_parent(shape):
    result = cmds.listRelatives(shape, parent=True, fullPath=True)
    if result:
        return result[0]
    return ''


def get_shapes_transforms(shapes):
    """
    Get transforms of shapes, if there is common parents, refactor it and take
    the uppermost parent
    """
    parents = set()
    for shape in shapes:
        if not cmds.objExists(shape):
            continue
        parent = cmds.listRelatives(shape, parent=True, fullPath=True)
        if parent:
            while parent:
                parent = parent[0]
                if cmds.objectType(parent, isType='transform'):
                    parents.add(parent)
                    break
                parent = cmds.listRelatives(parent, parent=True, fullPath=True)
        else:
            parents.add(shape)
    parents = sorted(list(parents), key=lambda x: len(x))
    result = []
    for parent in parents:
        ok = True
        for existing in result:
            if existing + '|' in parent:
                ok = False
                break
        if ok:
            result.append(parent)
    return result


def get_world_transformations(object):
    translates = cmds.xform(object, query=True, worldSpace=True, t=True)
    rotates = cmds.xform(object, query=True, worldSpace=True, ro=True)
    scales = cmds.xform(object, query=True, worldSpace=True, s=True)
    return translates, rotates, scales


def get_transformations(object):
    translates = cmds.xform(object, query=True, t=True)
    rotates = cmds.xform(object, query=True, ro=True)
    scales = cmds.xform(object, query=True, s=True)
    return translates, rotates, scales


def set_transformations(object, translates, rotates, scales):
    cmds.xform(object, t=translates)
    cmds.xform(object, ro=rotates)
    cmds.xform(object, s=scales)


def delete_all_leaves(to_keep=None, clean_transforms=True):
    if not to_keep:
        to_keep = []

    deleted = set()
    while 1:
        to_delete = set()
        parents = set()
        for object in cmds.ls(leaf=True, transforms=True, geometry=True, long=True):
            if cmds.objExists(object) and object not in to_keep:
                if cmds.objectType(object) != "transform":
                    object = cmds.listRelatives(object, p=True, f=True)
                    if object:
                        object = object[0]
                    else:
                        continue
                parent = cmds.listRelatives(object, p=True, f=True)
                if parent:
                    parents.add(parent[0])
                to_delete.add(object)
        if not to_delete or to_delete == deleted:
            break
        for object in to_delete:
            try:
                cmds.delete(object)
            except Exception as e:
                print(e)
        deleted = to_delete
        if clean_transforms:
            clean_unsed_transforms(list(parents), to_keep)


def delete_others(to_keep, messager=None):
    import maya.cmds as cmds

    messager = messager or print_message

    to_keep = set(
        cmds.ls(to_keep, l=True) or [] +
        cmds.listRelatives(to_keep, shapes=True, f=True) or [] +
        cmds.listConnections(to_keep, d=True, s=False) or []
    )

    messager("Deleting all except {}".format(to_keep))

    all_objects = cmds.ls("::*", l=True, transforms=True)
    for existing in sorted(all_objects, key=lambda x: len(x), reverse=True):
        if not cmds.objExists(existing):
            continue
        if all(existing not in tk for tk in to_keep):
            try:
                unlock_nodes(existing)
            except (ValueError, RuntimeError) as e:
                pass
            try:
                cmds.delete(existing)
            except (ValueError, RuntimeError) as e:
                messager("Deleting {}:".format(existing), e)


def clean_unsed_transforms(transforms=None, to_keep=None):
    if not transforms:
        transforms = cmds.ls(leaf=True, transforms=True, l=True)
        transforms = cmds.listRelatives(transforms, p=True, fullPath=True) or []
    else:
        transforms = cmds.ls(transforms, transforms=True) or []

    # Cannot remove referenced transforms
    transforms = [transform for transform in transforms if not get_reference_of([transform])]

    if to_keep is None:
        to_keep = []
    for tranform in transforms:
        parent = tranform
        while parent:
            if parent in to_keep:
                break
            try:
                descendents = cmds.listRelatives(parent, children=True) or []
                if descendents:
                    types = set(cmds.objectType(descendent) for descendent in descendents)
                    if types.intersection(["nurbsCurve", "joint"]) and \
                            not cmds.listConnections(descendents, d=True, s=False):
                        sources = cmds.listConnections(descendents, d=False, s=True)
                        cmds.delete(descendents)
                        clean_unsed_transforms(sources, to_keep=to_keep)
                    else:
                        break
            except (ValueError, RuntimeError):
                break
            to_delete = parent
            try:
                parent = get_shape_parent(parent)
            except ValueError:
                break

            cmds.delete(to_delete)


def find_backward_compatible_set(set_name, namespace=None):
    """
    Output sets used to have the asset name in their names, but it's not the case anymore
    This function makes the old set names still compatible with the new system
    :param str set_name: set name to find
    :param str namespace: namespace that has the set
    :return: backward compatible set name
    :rtype: str
    """
    base_set_name = set_name
    if namespace:
        set_name = "{}:{}".format(namespace, set_name)

    if not cmds.objExists(set_name):
        sets = cmds.ls(type="objectSet")
        for selection_set in sets:
            if namespace:
                if selection_set.startswith(namespace) and selection_set.endswith(base_set_name):
                    set_name = selection_set
                    break
            else:
                if selection_set.endswith(set_name):
                    set_name = selection_set
                    break
    return set_name


def get_smks_attribute(object, max_level=-1):
    i = 0
    parent = object
    smks_namespace = None
    while cmds.ls(parent) and (max_level < 0 or i < max_level):
        try:
            smks_namespace = cmds.getAttr('%s.%s' % (parent, SMKS_ATTRIBUTE))
        except:
            smks_namespace = None
            parent = cmds.listRelatives(parent, p=True, fullPath=True)
            if parent:
                parent = parent[0]
        else:
            break
        i = i + 1
    return smks_namespace


def set_string_attribute(node, attr, value):
    if not cmds.attributeQuery(attr, node=node, exists=True):
        cmds.addAttr(node, ln=attr, dt="string")
        cmds.setAttr('%s.%s' % (node, attr), e=True, channelBox=True)
    cmds.setAttr('%s.%s' % (node, attr), value, type="string")


def set_smks_attribute(nodes, ref_namespace, messager=None):
    messager = messager or print_message

    messager("Set attribute smks_asset_namespace: %r on %d nodes" % (ref_namespace, len(nodes)))

    for node in (cmds.ls(nodes, transforms=True, geometry=True)):
        set_string_attribute(node, SMKS_ATTRIBUTE, ref_namespace)


def check_smks_attribute(object, value):
    return get_smks_attribute(object) == value


def smks_attribute_match(object1, object2):
    return get_smks_attribute(object1) == get_smks_attribute(object2)


def add_objects_to_set(objects, set_name, messager=None):
    cmds.select(objects)
    add_selection_to_set(set_name, messager)


def remove_objects_from_set(objects, set_name):
    try:
        cmds.sets(objects, remove=set_name)
    except TypeError as e:
        if "No object" not in str(e):  # another error
            raise


def assert_selection_set_exists(selection_set_name, messager=None):
    messager = messager or print_message
    messager('Ensuring the selection set %r exists' % (selection_set_name,))

    try:
        content = cmds.sets(selection_set_name, q=True)

    except ValueError:
        raise Exception('Could not select the %r selection set.' % (selection_set_name,))


def list_set_content(set_name, all_descendants=False):
    """
    Lists all objects in a given set
    :param set_name: Name of the set
    :param all_descendants: Look for objects in the set + all objects below them
    :return: set content
    :rtype: list[str]
    """
    sets = cmds.ls(set_name, sets=True, l=True)
    if not sets:
        return []
    try:
        content = cmds.ls(cmds.sets(sets, q=True), l=True)
    except ValueError:
        return []
    if all_descendants:
        content = content + (cmds.listRelatives(content, allDescendents=True, fullPath=True) or [])
    return content


def filter_set_content(set_name, all_descendants=True, object_types=None):
    """
    Lists all objects in a given set
    :param set_name: Name of the set
    :param all_descendants: Look for objects in the set + all objects below them
    :param list[str] object_types: List of maya object types to filter the content
    :return: filtered set content
    :rtype: list[str]
    """
    content = list_set_content(set_name)
    if not content:
        return content
    if not object_types:
        object_types = ["mesh", "camera"]
    content = filter_objects(content, all_descendants, object_types)
    return content


def bake_visibility(objects, start_frame, end_frame):
    """
    Bakes visibility on objects by going through the timeline
    A bit longer than checking all hierarchy, but definitely less a mess and more solid
    :param list[str] objects: objects to bake visibility
    :param int start_frame: start frame of visibility bake
    :param int end_frame: end frame of visibility bake
    """
    objects_vis = {}
    for obj in objects:
        objects_vis[obj] = {"visible": [], "not_visible": []}

    for frame in range(start_frame, end_frame + 1):
        cmds.currentTime(frame, e=True)
        for obj in objects:
            visible = cmds.ls(obj, v=True)
            if visible:
                objects_vis[obj]["visible"].append(frame)
            else:
                objects_vis[obj]["not_visible"].append(frame)

    for obj, vis_data in objects_vis.items():
        if vis_data["visible"]:
            cmds.setKeyframe(obj, t=vis_data["visible"], at="v", v=True)
        if vis_data["not_visible"]:
            cmds.setKeyframe(obj, t=vis_data["not_visible"], at="v", v=False)


def bake_visibility_from_hierarchy(objects, start_frame, end_frame):
    """
    Bakes visibility on given objects
    Checks all parents visibility and connections and set keys accordingly directly on each objects

    WARNING: This does not support tangents other than blocking, and detection of connections that control's visibility
    might be wonky. Use at your own risks

    :param list[str] objects: list of objects to bake visibilities
    :param int start_frame: start frame of bake
    :param int end_frame: end frame of bake
    """

    def find_controller_connection(object_list, attribute=None, reversed_value=False):
        """
        Recursive function that finds the first controller connected to the given object
        Also tells if the final value has been reversed (by checking if reversed nodes are encountered)

        :param list[str] object_list: WARNING: Don't give a list with more than one object,
                                      or you might have unexpected results.
                                      This attribute is a list only for recursive purposes.
        :param attribute: attribute to look for, if None is specified, looks for all connections
        :param bool reversed_value: Recursive purpose
        :return: controller_name, reversed_value
        :rtype: str, bool
        """
        if not object_list:
            return
        for obj in object_list:
            if attribute:
                obj = "{}.{}".format(obj, attribute)
            connections = cmds.listConnections(obj, d=False, p=True)

            if not connections:
                return None, False
            nodes = [connection.split(".")[0] for connection in connections]
            for connection in connections:
                node = connection.split(".", 1)[0]
                if cmds.objectType(node) == "reverse":
                    reversed_value = not reversed_value
                elif cmds.objectType(node) == "transform" and cmds.objectType(
                        cmds.listRelatives(node, s=True)[0]) == "nurbsCurve":
                    return connection, reversed_value

            return find_controller_connection(nodes, reversed_value=reversed_value)

    def compute_value(value, reverse):
        """
        Computes value depending on reverse
        Reverses value if reverse is True
        :param bool value: value
        :param bool reverse: reverse
        :return: computed value
        :rtype: bool
        """
        if reverse:
            return not value
        else:
            return value

    for obj in objects:
        keys_data = dict()
        hidden_ranges = set()
        # Check all the parents to get there visibilities

        hierarchy = cmds.ls(obj, long=True)[0].split('|')[1:]
        for parent in hierarchy:
            reverse = False
            attribute = "{}.visibility".format(parent)
            num_key_count = cmds.keyframe(attribute, query=True, keyframeCount=True)
            if not num_key_count:
                # No key on visibility for this node
                # Check for direct connections
                controller_connection, reverse = find_controller_connection([parent], attribute="visibility")

                if controller_connection:
                    # Direct connection found
                    attribute = controller_connection
                    num_key_count = cmds.keyframe(attribute, query=True, keyframeCount=True)

                if not num_key_count:
                    # No key and no connection on visibility
                    visible = cmds.getAttr(attribute)
                    if not visible:
                        hidden_ranges.update(range(start_frame, end_frame + 1))
                        keys_data[start_frame] = {"value": compute_value(False, reverse),
                                                  "itt": "spline",
                                                  "ott": "step"}
                        break
                    continue
            times = [int(key) for key in
                     cmds.keyframe(attribute, query=True, index=(0, num_key_count), timeChange=True)]
            values = cmds.keyframe(attribute, query=True, index=(0, num_key_count), valueChange=True)
            otts = cmds.keyTangent(attribute, q=True, index=(0, num_key_count), ott=True)
            itts = cmds.keyTangent(attribute, q=True, index=(0, num_key_count), itt=True)

            for i, (time, value, ott, itt) in enumerate(zip(times, values, otts, itts)):
                stored_value = None
                stored_data = keys_data.get(time)
                if stored_data:
                    stored_value = stored_data.get("value")

                if stored_value != 0 and value != stored_value:
                    keys_data[time] = {"value": compute_value(value, reverse), "ott": ott, "itt": itt}

                if not value:
                    if i == 0 and not time == start_frame:
                        hidden_ranges.update(range(start_frame, time))
                        keys_data[start_frame] = {"value": compute_value(False, reverse),
                                                  "itt": "spline",
                                                  "ott": "step"}
                    start_range = time
                    if time == times[-1]:
                        end_range = end_frame + 1
                    else:
                        end_range = times[i + 1]
                    hidden_ranges.update(range(start_range, end_range))

        hidden_ranges = list(hidden_ranges)
        hidden_ranges.sort()

        # Set keyframes on object visibility
        for i, frame in enumerate(hidden_ranges):
            attribute = "visibility"
            # As the visibility attribute on meshes is a native boolean attribute in maya,
            # we can't choose the tangents we want when creating a keyframe on it,
            # step is automatic even if tangent is specified in the setKeyframe command
            # so we have to edit the tangents afterwards

            if i == 0 or frame == hidden_ranges[-1]:
                cmds.setKeyframe(
                    [obj],
                    at=attribute,
                    time=frame,
                    value=keys_data[frame]["value"])
                cmds.keyTangent(
                    [obj],
                    at=attribute,
                    time=(frame, frame),
                    itt=keys_data[frame]["itt"],
                    ott=keys_data[frame]["ott"]
                )

            else:
                previous_frame = hidden_ranges[i - 1]

                if frame - previous_frame >= 2:
                    cmds.setKeyframe(
                        [obj],
                        at=attribute,
                        time=previous_frame,
                        value=keys_data[previous_frame]["value"]
                    )
                    cmds.setKeyframe(
                        [obj],
                        at=attribute,
                        time=frame,
                        value=keys_data[frame]["value"]
                    )

                    cmds.keyTangent(
                        [obj],
                        at=attribute,
                        time=(previous_frame, previous_frame),
                        itt=keys_data[previous_frame]["itt"],
                        ott=keys_data[previous_frame]["ott"]
                    )
                    cmds.keyTangent(
                        [obj],
                        at=attribute,
                        time=(frame, frame),
                        itt=keys_data[frame]["itt"],
                        ott=keys_data[frame]["ott"]
                    )

            if frame == hidden_ranges[-1] and frame != end_frame:
                next_frame = frame + 1
                cmds.setKeyframe(
                    [obj],
                    at=attribute,
                    time=next_frame,
                    value=keys_data[next_frame]["value"]
                )

                cmds.keyTangent(
                    [obj],
                    at=attribute,
                    time=(next_frame, next_frame),
                    itt=keys_data[next_frame]["itt"],
                    ott=keys_data[next_frame]["ott"]
                )


def filter_objects(content, all_descendants=True, object_types=None):
    """
    Filters the given list of objects
    Objects must exist in the scene
    :param content:
    :param all_descendants:
    :param object_types:
    :return:
    """

    content = cmds.ls(content, l=True)
    if all_descendants:
        content = content + (cmds.listRelatives(content, allDescendents=True, fullPath=True) or [])
    if not object_types:
        return content

    content = [obj for obj in content if
               cmds.objectType(obj) == "transform"
               and cmds.listRelatives(obj, s=True)
               and cmds.objectType(cmds.listRelatives(obj, s=True, fullPath=True)[0]) in object_types]

    return content


def ensure_group_exists(group_path, messenger=None):
    if not messenger:
        messenger = print_message
    messenger('Ensuring Group exists: %r' % group_path)

    from . import ent

    group = ent.Ent(group_path)

    if not group.exists():
        root = group[1]  # first one is '' (the world)
        if not root.exists():
            cmds.group(name=root, world=True, empty=True)
        parent = root
        path = parent
        for name in group[2:]:
            path = parent | name
            if not path.exists():
                cmds.group(name=path[-1], parent=parent, empty=True)
            parent = path
        while path:
            for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz'):
                cmds.setAttr(path + '.' + attr, lock=True)
            path = path.parent()


def ensure_is_casted(bank_name, asset_type, asset_name, ref_index,
                     ref_namespace, for_anim_scene, namespaced_group=False, messager=None):
    messager = messager or print_message
    messager('Ensuring is casted: %r' % asset_name)
    messager('Adding asset for anim: %r' % (for_anim_scene,))
    messager('Bank: %r' % (bank_name,))
    messager('Asset Type: %r' % (asset_type,))
    messager('Asset Name: %r' % (asset_name,))
    messager('Ref Index: %r' % (ref_index,))
    messager('Ref Namespace: %r' % (ref_namespace,))

    import maya.cmds  # @UnresolvedImport
    from . import namespace
    from . import ent
    import os

    # This get ride of namespaces left after unloading refs.
    # I have no idea whether it is dangerous or not :P
    namespace.prune_all()

    ROOT = ent.Ent.WORLD | '_ASSETS_'
    group = ROOT | bank_name | asset_type | asset_name | 'id' + str(ref_index)
    if namespaced_group:
        namespaced_group = ref_namespace
    else:
        namespaced_group = ''

    if not os.path.exists(for_anim_scene):
        raise ValueError("The For Anim scene does not exist on disk: %s" % (for_anim_scene,))

    new_nodes = ensure_reference(
        for_anim_scene, ref_namespace, reload=True, messager=messager
    )
    messager('=> Added.')

    # find the root dag objectslib of the referenced scene:
    roots = set()
    locks = dict()
    if namespaced_group:
        group = group.set_namespace(namespaced_group)
    ensure_group_exists(group, messager)
    for node in maya.cmds.ls(new_nodes, l=True):
        locks[node] = maya.cmds.lockNode(node, q=True, lock=True)[0]
        maya.cmds.lockNode(node, lock=False)
        if group not in node and '|' in node:
            root = node.split('|', 2)
            if len(root) > 1:
                if root[0]:
                    roots.add(root[0])
                else:
                    roots.add('|'.join(root[:2]))

    new_roots = []
    if not roots:
        messager("[WARNING] No DAG Object found in this Asset scene: %r" % (for_anim_scene,))
    else:
        if len(roots) > 1:
            messager(
                "[WARNING] The Asset scene %r has more "
                "than one root DAG objectslib: %s" % (for_anim_scene, roots)
            )

        for root in roots:
            maya.cmds.lockNode(root, lock=False)
            try:
                new_roots.append(ent.Ent(maya.cmds.parent(root, group)[0]))
            except Exception as e:
                messager("[WARNING] Cannot reparent %r : %s" % (root, e))
                new_roots.append(root)
        messager('=> Moved to group %s' % (group,))
    return new_roots


def get_range(messager=None):
    first = min(cmds.playbackOptions(q=True, min=True), cmds.playbackOptions(q=True, ast=True))
    last = max(cmds.playbackOptions(q=True, max=True), cmds.playbackOptions(q=True, aet=True))
    return first, last


def set_range(first, last, messager=None):
    messager = messager or print_message
    messager('Updating Playback and Animation Range to %s->%s' % (first, last))
    cmds.playbackOptions(min=first, ast=first, max=last, aet=last)


def import_files(files_by_namespace, messager=None):
    messager = messager or print_message

    for namespace, files in files_by_namespace.items():
        for file in files:
            messager(file)
            base, ext = os.path.splitext(file)
            if ext in ('.ma', '.mb'):
                import_file(file, namespace=namespace, messager=messager)


def match_shapes_namespaces_with_transforms(force=True):
    """
    Add namespace to all shapes depending on namespace of their transform
    Keep in mind that references cannot be renamed
    :param bool force: when set to True,
    if the outcome name is already taken by another object,
    will try to rename this other object first
    """
    for shape in cmds.ls("*", type="mesh"):
        transform = cmds.listRelatives(shape, p=True)
        if not transform:
            continue
        else:
            transform = transform[0]
        namespace = ":".join(transform.split(":")[:-1])
        new_name = "{}:{}".format(namespace, shape.split("|")[-1])
        if namespace and new_name != shape:
            try:
                if cmds.objExists(new_name) and force:
                    cmds.rename(new_name, new_name + "1")
                cmds.rename(shape, new_name)
            except RuntimeError as e:
                print(e)
                #  Cannot rename a read only node (such as references)
                pass


def clean_shape_names():
    """
    Rename ShapeDeformed to Shape
    """

    for shape_deformed in cmds.ls("*Deformed", type="mesh", recursive=True):
        original_name = shape_deformed[:-len("Deformed")]
        for shape in cmds.ls(original_name, type="mesh"):
            # If there is another shape with the original name, rename it
            orig_name = shape + "Orig"
            cmds.rename(shape, orig_name.split("|")[-1])

        cmds.rename(shape_deformed, original_name.split("|")[-1])


def ensure_object_visible(object):
    if cmds.ls(object, v=True):
        return
    long_obj = cmds.ls(object, l=True)[0].rsplit("|", 1)[0]
    while long_obj:
        try:
            cmds.setAttr(long_obj + ".v", True)
        except Exception:
            pass
        long_obj = long_obj.rsplit("|", 1)[0]


def _fill_pivot_data(transform, transform_real_name, data_dict):
    for axis in ("X", "Y", "Z"):
        for attr in ("scalePivot", "rotatePivot"):
            plug = "{}.{}{}".format(transform, attr, axis)
            if cmds.listConnections(plug, s=True, d=False):
                continue
            value = cmds.getAttr(plug)
            plug_real_name = plug.split("|")[-1]
            data_dict["transforms"][transform_real_name][plug_real_name] = value


def _fill_visibility_data(transform, transform_real_name, data_dict):
    plug = "{}.v".format(transform)
    if cmds.listConnections(plug, s=True, d=False):
        return
    value = cmds.getAttr(plug)
    plug_real_name = plug.split("|")[-1]
    data_dict["transforms"][transform_real_name][plug_real_name] = value


def _fill_xform_data(transform, transform_real_name, data_dict):
    for attr in ("t", "r", "s"):
        for axis in ("x", "y", "z"):
            plug = "{}.{}{}".format(transform, attr, axis)
            # Skip if they have connections from the alembic node
            if cmds.listConnections(plug, s=True, d=False):
                continue
            value = cmds.getAttr(plug)
            plug_real_name = plug.split("|")[-1]
            data_dict["transforms"][transform_real_name][plug_real_name] = value


def copy_vertices(objects, relations, worker=None):
    """
    Copy vertices of given objects based on a relations dict
    Args:
        objects: objects to copy vertices
        relations: dict of relations for each objects
        worker: worker
    """
    import maya.OpenMaya as om
    if not worker:
        worker = print_message
    for obj, relation in zip(objects, relations):
        if not relation.get("source") or not cmds.objectType(relation.get("source")) == "mesh":
            continue

        if relation.get("source") and not cmds.listConnections("{}.inMesh".format(relation["source"])):
            if not relation.get("destination"):
                continue

            source = relation["source"]
            destination = relation["destination"]

            source_shape_name = source
            destination_shape_name = destination

            if not cmds.ls(source_shape_name, v=True):
                get_logger().debug("SKIP {}, as it is not visible".format(source_shape_name))
                continue

            source_sel_list = om.MSelectionList()
            om.MGlobal.getSelectionListByName(source_shape_name, source_sel_list)
            source_dag_path = om.MDagPath()
            source_mobject = om.MObject()
            source_sel_list.getDagPath(0, source_dag_path, source_mobject)
            source_mesh_node = source_dag_path.node()
            source_mesh_fn = om.MFnMesh(source_mesh_node)
            source_points_array = om.MPointArray()
            source_normal_array = om.MFloatVectorArray()
            source_mesh_fn.getPoints(source_points_array, om.MSpace.kObject)
            source_mesh_fn.getNormals(source_normal_array, om.MSpace.kObject)

            destination_sel_list = om.MSelectionList()
            om.MGlobal.getSelectionListByName(destination_shape_name, destination_sel_list)
            destination_dag_path = om.MDagPath()
            destination_mobject = om.MObject()
            destination_sel_list.getDagPath(0, destination_dag_path, destination_mobject)
            destination_mesh_node = destination_dag_path.node()
            try:
                destination_mesh_fn = om.MFnMesh(destination_mesh_node)
            except Exception as e:
                worker.warning("WARNING: No geometry found for {}: {}".format(obj, e))
                continue

            destination_points_array = om.MPointArray()
            destination_mesh_fn.getPoints(destination_points_array, om.MSpace.kObject)
            if source_points_array.length() != destination_points_array.length():
                worker.warning("WARNING: Vertex count of alembic is not matching render actor for '{}'"
                               "You may find unexpected results for this mesh".format(obj))
                continue
            try:
                destination_mesh_fn.setPoints(source_points_array, om.MSpace.kObject)
            except RuntimeError as e:
                worker.log_error("Error occurred with {} when copying vertices: {}".format(obj, e))
            else:
                get_logger().debug("Successfully copied vertices of '{}'".format(obj))
            try:
                destination_mesh_fn.setNormals(source_normal_array, om.MSpace.kObject)
            except RuntimeError as e:
                worker.log_error("Error occurred with {} when copying normals: {}".format(obj, e))


def merge_alembic(
        alembic_path,
        merge_list,
        force_copy_vertices=False,
        worker=None):
    """
    Merges the given alembic to the given objects
    Args:
        alembic_path (str): path of the alembic
        merge_list (list[str]): list of object to merge the alembic on
        force_copy_vertices (bool): If true, copies vertices
        of the source to the destination
        worker: worker
    """

    import maya.mel as mel

    if not worker:
        worker = print_message
    temp_group_name = "alembic_import_tmp"
    temp_node = "temp_alembic_node"
    temp_node = cmds.createNode("addDoubleLinear", n=temp_node)
    cmds.group(n=temp_group_name, em=True, w=True)
    cmd = 'AbcImport -mode import -reparent "|{}" "{}";'.format(temp_group_name, alembic_path)

    data_dict = {"transforms": defaultdict(dict),
                 "connections": defaultdict(dict)}
    relation_dict = defaultdict(dict)
    failures = []

    # First we add shapes of meshes from the merge_list (if not already in there)

    merge_list_with_shapes = []
    for obj in merge_list:
        merge_list_with_shapes.append(obj)
        if cmds.objectType(obj) == "transform":
            shapes = cmds.listRelatives(obj, s=True, type="mesh")
            for shape in shapes:
                if shape not in merge_list:
                    merge_list_with_shapes.append(shape)

    # We add the current objects contained in the scene from the merge_list in the relation_dict,
    # they will be the destination
    # (We add them before importing the alembic, as the names would clash)

    for obj in merge_list_with_shapes:
        relation_dict[obj]["destination"] = cmds.ls(obj, l=True)[0]

    # Then we import the alembic
    alembic_node = mel.eval(cmd)
    alembic_content = cmds.listRelatives(temp_group_name, ad=True, f=True) or []
    if not alembic_content:
        worker.warning("Warning: Alembic '{}' is empty".format(alembic_path))
    transforms = [obj for obj in alembic_content if cmds.objectType(obj) == "transform"]

    # We add the imported stuff as the source in the relation dict
    for obj in alembic_content:
        relation_dict[obj.split("|")[-1]]["source"] = obj

    # If the imported content of the alembic has no connection with alembic node,
    # alembic node is not created

    if alembic_node:
        # Connect a temp node to the alembic node, so it's not deleted automatically
        # by Maya if it has no more connection at some point in the process
        cmds.connectAttr("{}.speed".format(alembic_node), "{}.input1".format(temp_node))

        # Get all connections from alembic node
        plugs = cmds.listConnections(alembic_node, s=False, sh=True, p=True, scn=True)

        for destination_plug in plugs:
            destination_node = destination_plug.split(".")[0].split("|")[-1]
            source_plug = cmds.listConnections(destination_plug, s=True, d=False, p=True, scn=True)[0]
            destination_plug_real_name = destination_plug.split("|")[-1]
            data_dict["connections"][destination_node][source_plug] = destination_plug_real_name

    # Check for the alembics shapes, if they have no connections in the .inMesh,
    # connect there .outMesh directly to the source object
    if force_copy_vertices:
        relations = [relation_dict.get(obj) for obj in relation_dict.keys()]
        copy_vertices(
            objects=relation_dict.keys(),
            relations=relations,
            worker=worker
        )
    # Get all transforms data
    for transform in transforms:
        transform_real_name = transform.split("|")[-1]
        _fill_xform_data(transform, transform_real_name, data_dict)

        # Get Visibility
        _fill_visibility_data(transform, transform_real_name, data_dict)

        # Get Pivot
        _fill_pivot_data(transform, transform_real_name, data_dict)

    # Remove all nodes imported by the alembic

    for t in transforms:
        basename = t.split("|")[-1]
        cmds.rename(t, basename + "_old")

    cmds.delete(temp_group_name)

    for obj in merge_list_with_shapes:
        obj_short = obj.rsplit("|", 1)[-1]
        if (obj_short not in relation_dict or "source" not in relation_dict[obj_short]) and obj_short not in data_dict["transforms"]:
            if (obj not in relation_dict or "source" not in relation_dict[obj]) and obj not in data_dict["transforms"]:
                failures.append("{} not found in alembic, skipping".format(obj_short))
                continue
        else:
            obj = obj_short

        found = False
        # Apply transforms
        if data_dict["transforms"].get(obj):
            for attr, value in data_dict["transforms"][obj].items():
                try:
                    cmds.setAttr(attr, value)
                except RuntimeError as e:
                    failures.append("{}: Cannot set attr {}={}, skipping ({})".format(obj, attr, value, e))
                else:
                    if attr.endswith(".v") and value:
                        ensure_object_visible(obj)
                    found = True

        # Apply connections
        if data_dict["connections"].get(obj):
            found = True
            for source, destination in data_dict["connections"][obj].items():
                cmds.connectAttr(source, destination, force=True)
                # print_message("connected {} to {}".format(source, destination))
        if not found:
            print_message("no connection of {} found, skipping".format(obj))

    if cmds.objExists(temp_node):
        cmds.delete(temp_node)

    return failures


def add_reference(scene_path, parent=None, namespace='', loaded=True, messager=None, group=None):
    """
    :param str scene_path: path of the scene to reference
    :param str parent: parent of the added reference, if None is specified, parent is root
    :param str namespace: namespace to give to the reference
    :param bool loaded: if False, unload the reference after importing it
    :param messager: messenger
    :param str group: group name to add above the imported reference, if None is specified, no group is added
    :return:
    """
    messager = messager or print_message
    messager('Adding Reference to (%s:)%s' % (namespace, scene_path))

    file_type = "mayaAscii"
    if scene_path.endswith('.abc'):
        ensure_alembic_loaded(messager)
        file_type = "Alembic"
    elif scene_path.endswith('.mb'):
        file_type = "mayaBinary"

    if not group:
        new_nodes = cmds.file(
            scene_path,
            reference=True,
            type=file_type,
            namespace=namespace,
            returnNewNodes=True,
            mergeNamespacesOnClash=True,
        )
    else:
        new_nodes = cmds.file(
            scene_path,
            groupReference=True,
            groupName=group,
            reference=True,
            type=file_type,
            namespace=namespace,
            returnNewNodes=True,
            mergeNamespacesOnClash=True
        )

    if not loaded:
        messager('\t Unload Reference %s' % namespace)
        cmds.file(unloadReference='%sRN' % namespace)
        return []
    if parent and cmds.objExists(parent):

        parented = []
        for root in reference_roots(namespace):
            try:
                locked = cmds.lockNode(root, q=True)[0]
                cmds.lockNode(root, lock=False)
                new_root = cmds.parent(root, parent)
                parented += new_root
                descendents = cmds.listRelatives(new_root, allDescendents=True)
                if descendents:
                    parented += descendents
                cmds.lockNode(new_root, lock=locked)
            except RuntimeError as e:
                print("ERROR", e)
        return parented + ls(new_nodes, transforms=False)
    return new_nodes


def change_reference(ref_node, scene_path, loaded=True, messager=None):
    messager = messager or print_message
    messager('Change reference of %s:%s' % (ref_node, scene_path))

    if not cmds.objExists(ref_node) and not ref_node.endswith("RN"):
        ref_node = cmds.ls(ref_node + "RN")[0]
        if not ref_node:
            messager("Cannot find reference %s" % ref_node)
            return

    current_path = os.path.abspath(cmds.referenceQuery(ref_node, filename=True, unresolvedName=True)).rsplit('{', 1)[0]
    messager("%s %s" % (current_path, os.path.abspath(scene_path)))
    if current_path == os.path.abspath(scene_path):
        messager("\tReference is already from %s" % scene_path)
        return

    file_type = "mayaAscii"
    if scene_path.endswith('.abc'):
        file_type = "Alembic"
    elif scene_path.endswith('.mb'):
        file_type = "mayaBinary"

    if loaded:
        new_nodes = cmds.file(
            str(scene_path),
            type=file_type,
            loadReference=str(ref_node),
            returnNewNodes=True,
        )
        return new_nodes

    cmds.file(
        str(scene_path),
        type=file_type,
        loadReference=str(ref_node),
        loadReferenceDepth="none"
    )
    return []


def light_change_reference(ref_node, scene_path, messager=None):
    messager = messager or print_message
    messager('Change reference (light) of %s:%s' % (ref_node, scene_path))

    if not cmds.objExists(ref_node) and not ref_node.endswith("RN"):
        ref_node = cmds.ls(ref_node + "RN")[0]
        if not ref_node:
            messager("Cannot find reference %s" % ref_node)
            return

    file_type = "mayaAscii"
    if scene_path.endswith('.abc'):
        file_type = "Alembic"
    elif scene_path.endswith('.mb'):
        file_type = "mayaBinary"

    cmds.file(
        str(scene_path),
        type=file_type,
        loadReference=str(ref_node),
        loadReferenceDepth="none",
    )


def unload_reference(ref, messager=None):
    messager = messager or print_message

    messager('Unloading Reference %s' % ref)
    if os.path.dirname(ref):  # is path
        node = cmds.referenceQuery(ref, referenceNode=True)
        ref_scene_path = ref
    else:  # is namespace
        node = ref
        if 'RN' not in node:
            node += 'RN'
        try:
            ref_scene_path = cmds.referenceQuery(node, filename=True)
        except Exception as e:
            import traceback
            messager("ERROR: Cannot find {}: {}".format(node, e))
            return
    cmds.file(ref_scene_path, unloadReference=node)


def load_reference(ref, force=False, messager=None, **kwargs):
    messager = messager or print_message

    messager('loading Reference {} ({})'.format(ref, kwargs))
    if os.path.dirname(ref):  # is path
        node = cmds.referenceQuery(ref, referenceNode=True)
        ref_scene_path = ref
    else:  # is namespace
        node = ref
        if 'RN' not in node:
            node += 'RN'
        ref_scene_path = cmds.referenceQuery(node, filename=True, unresolvedName=True)
    if force or not cmds.referenceQuery(node, isLoaded=True):
        try:
            cmds.file(ref_scene_path, loadReference=node, **kwargs)
        except RuntimeError as e:
            raise RuntimeError("Cannot load reference {}:{} : {}".format(
                node, ref_scene_path, e
            ))


def remove_reference(ref, messager=None):
    messager = messager or print_message

    if os.path.isdir(os.path.dirname(ref)):  # is path
        file = ref
        node = cmds.referenceQuery(ref, referenceNode=True)
    else:
        file = cmds.referenceQuery(ref, filename=True)
        node = ref
    messager('Remove Reference %s <%s>' % (node, file))

    try:
        cmds.lockNode(node, lock=False)
        cmds.file(file, rfn=node, removeReference=True)
    except Exception as e:
        messager("\tCannot remove it: %s" % e)


def remove_all_references(messager=None):
    """
    Removes all references in the scene
    :param messager: Messager
    """
    messager = messager or print_message

    ref_paths = cmds.file(query=True, reference=True)
    for path in ref_paths:
        node = cmds.referenceQuery(path, referenceNode=True)
        remove_reference(node, messager=messager)


def get_all_references():
    """
    get all references in the scene
    """
    return cmds.ls(type="reference")


def ensure_reference(ref_scene_path, namespace, parent=None, loaded=True, reload=False, messager=None):
    messager = messager or print_message

    messager('Ensuring Reference to (%s:)%s %s' % (namespace, ref_scene_path, "(Disabled)" if not loaded else ''))
    node = namespace

    if 'RN' not in node:
        node += 'RN'

    try:
        existing_path = cmds.referenceQuery(node, filename=True)
    except RuntimeError as e:
        messager(e)
        return add_reference(ref_scene_path, parent=parent, namespace=namespace, loaded=loaded, messager=messager)
    if loaded:
        if reload or not cmds.referenceQuery(node, isLoaded=True) or \
                os.path.abspath(existing_path) != os.path.abspath(ref_scene_path):
            try:
                cmds.file(ref_scene_path, loadReference=node)
            except RuntimeError as e:
                # In case the reference node cannot be loaded, if it points on a file that does not exist
                messager(e)
        for root in reference_roots(namespace):
            try:
                locked = cmds.lockNode(root, q=True)[0]
                cmds.lockNode(root, lock=False)
                cmds.parent(root, parent)
                cmds.lockNode(root, lock=locked)
            except (RuntimeError, ValueError):
                pass
    return cmds.referenceQuery(node, nodes=True, dagPath=True)


def reload_reference(ref_scene_path, namespace, messager=None):
    messager = messager or print_message
    messager('Reloading Reference to (%s:)%s' % (namespace, ref_scene_path))

    ref_node = cmds.ls(namespace + 'RN', rf=True)
    if ref_node:
        ref_scene_path = cmds.referenceQuery(ref_node, filename=True)

    try:
        cmds.file(ref_scene_path, selectAll=True)
    except RuntimeError as e:
        messager("Cannot find %s, going to add it ! (%s)" % (ref_scene_path, str(e)))
        return add_reference(ref_scene_path, namespace=namespace, messager=messager)
    else:
        node = cmds.referenceQuery(ref_scene_path, referenceNode=True)
        cmds.file(ref_scene_path, unloadReference=node)
        cmds.file(ref_scene_path, loadReference=node)
        cmds.file(ref_scene_path, selectAll=True)
        return cmds.ls(sl=True)


def reference_path(ref, resolved=False):
    node = ref
    try:
        filepath = cmds.referenceQuery(node, filename=True, unresolvedName=not resolved)
    except RuntimeError as e:
        print(e)
        filepath = cmds.referenceQuery(node + 'RN', filename=True, unresolvedName=not resolved)

    filepath = re.sub(r"{\d*}", "", filepath)
    return filepath


def get_reference_of(objects):
    """
    :param objects:
    :return list: list of references linked to given objects, return an empty list if objects are not referenced
    """
    references = set()
    for object in objects:
        try:
            references.add(cmds.referenceQuery(object, referenceNode=True))
        except RuntimeError as e:
            if "referenced" not in str(e):
                raise
    return list(references)


def roots_of(objects, reference=True):
    """
    Gets transform roots
    :param reference: if True get the reference roots
    """
    roots = set()
    objects = cmds.ls(objects, transforms=True, l=True)
    if not reference:
        for node in objects:
            roots.add("|" + node.split("|", 2)[1])
    else:
        for node in objects:
            parent = cmds.listRelatives(node, p=True, fullPath=True)
            if not parent or not cmds.referenceQuery(parent, isNodeReferenced=True):
                roots.add(cmds.ls(node, l=True)[0])
            else:
                roots.update(roots_of(parent, reference=True))
    return list(roots)


def reference_roots(ref):
    ref_node = ref
    if not ref_node.endswith('RN'):
        ref_node += 'RN'
    try:
        transforms = cmds.ls(cmds.referenceQuery(ref_node, nodes=True, dagPath=True), l=True, transforms=True)
    except RuntimeError as e:
        print_message("ERROR", e, ref)
        return []

    if not transforms:
        print_message("There is no objects in reference {}".format(ref))
        return []

    parent = transforms[0] + '|'
    parents = []
    for t in transforms[1:]:
        if not t.startswith(parent):
            parents.append(parent[:-1])
            parent = t + '|'

    if not parents or parents[-1] != parent[:-1]:
        parents.append(parent[:-1])

    return parents


def remove_ref_edits(ref_node, edit_command="setAttr", edit_filter="", recursive=True):
    """
    Remove reference edits of the given type
    :param edit_filter: word to find in the edits to remove
    :param ref_node: reference node
    :param edit_command: editCommand option of
    https://help.autodesk.com/cloudhelp/2023/ENU/Maya-Tech-Docs/CommandsPython/referenceEdit.html#flageditCommand
    :param recursive: also remove in sub ref
    """

    if not ref_node.endswith('RN'):
        ref_node += 'RN'

    print_message("Remove edits from {}".format(ref_node))

    if recursive:
        for sub_ref in cmds.ls(cmds.referenceQuery(ref_node, nodes=True), rf=True):
            try:
                remove_ref_edits(sub_ref, edit_command, edit_filter, recursive)
            except RuntimeError as e:
                print_message(e)

    try:
        loaded = cmds.referenceQuery(ref_node, isLoaded=True)
    except RuntimeError:
        loaded = False

    if loaded:
        unload_reference(ref_node)

    edits = cmds.referenceQuery(
        ref_node, editCommand=edit_command, editNodes=True, editAttrs=True
    )

    for edit in edits:
        if edit_filter and edit_filter not in edit:
            continue
        cmds.referenceEdit(
            edit, failedEdits=True, successfulEdits=True,
            removeEdits=True, editCommand=edit_command
        )

    if loaded:
        load_reference(ref_node)


def export_fbx_file(file_path, messager=None):
    import tempfile
    import shutil

    messager = messager or print_message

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


def export_obj_file(file_path, messager=None):
    cmds.loadPlugin('objExport.mll')
    file_type = "OBJexport"

    try:
        os.makedirs(os.path.dirname(file_path))
    except OSError:
        pass

    messager('Exporting File %s as %s' % (file_path, file_type))

    try:
        cmds.file(
            file_path,
            exportAll=True,
            force=True,
            type=file_type
        )
    except Exception as e:
        raise RuntimeError('Export of %s impossible because %s' % (file_type, e))


def import_aovs(file_path):
    """
    Imports aovs of the given file path into the current scene
    :param file_path: full path of the json aovs
    """
    import json
    import maya.app.renderSetup.model.aovs as aovs
    import maya.app.renderSetup.model.jsonTranslatorGlobals as jsonTranslatorGlobals

    with open(file_path, "r") as file:
        data = json.load(file)
    aovs.decode(data, jsonTranslatorGlobals.DECODE_AND_ADD)


def export_aovs(file_path):
    """
    Exports aovs of the current scene to the given file path (as a json file)
    :param file_path: full path of the json
    """
    import json
    import maya.app.renderSetup.model.aovs as aovs
    data = aovs.encode()

    with open(file_path, "w") as file:
        json.dump(data, fp=file, indent=2, sort_keys=True, separators=(',', ': '))


def import_render_settings(file_path):
    """
    Imports render settings of the given file path into the current scene
    :param file_path: full path of the json render settings
    """
    import json
    import maya.app.renderSetup.model.renderSettings as renderSettings

    with open(file_path, "r") as file:
        data = json.load(file)
    renderSettings.decode(data)

def import_render_layers(file_path):
    import maya.app.renderSetup.model.renderSetup as renderSetup
    import json
    render_layer_encoding = []

    for layer in renderSetup.instance().getRenderLayers():
        render_layer_encoding.append(layer.encode())

    with open(file_path, 'r') as file:
        json_dicts = json.load(file)

        for json_dict in json_dicts:
            render_layer_encoding.append(json_dict)

        renderSetup.instance().decode({'renderSetup': {'renderLayers': render_layer_encoding}},
                                      renderSetup.DECODE_AND_OVERWRITE, None)

def export_render_layers(file_path):
    """
    Exports render layers of the current scene to the given file path (as a json file)
    :param file_path: full path of the json
    """
    import maya.app.renderSetup.model.renderSetup as renderSetup
    import json

    render_layer_encoding = []

    for layer in renderSetup.instance().getRenderLayers():
        render_layer_encoding.append(layer.encode())

    with open(file_path, "w+") as file:
        json.dump(render_layer_encoding, fp=file, indent=2, sort_keys=True)

def export_render_settings(file_path):
    """
    Exports render settings of the current scene to the given file path (as a json file)
    :param file_path: full path of the json
    """
    import json
    import maya.app.renderSetup.model.renderSettings as renderSettings

    data = renderSettings.encode()

    with open(file_path, "w") as file:
        json.dump(data, fp=file, indent=2, sort_keys=True, separators=(',', ': '))


def import_alembic(file_path, parent=None):
    ensure_alembic_loaded()
    if parent:
        ensure_group_exists(parent)

    return cmds.AbcImport(file_path, fitTimeRange=True, setToStartFrame=True, mode="import", reparent=parent)


def import_file(file_path, namespace='', preserve_references=True, parent=None, messager=None):
    from smks_studio.utils.file import compute_smart_path
    messager = messager or print_message

    file_type = "mayaAscii"
    if file_path.endswith('.abc'):
        ensure_alembic_loaded()
        file_type = "Alembic"
    elif file_path.endswith('.fbx'):
        cmds.loadPlugin('fbxmaya.mll')
        file_type = "FBX"
    elif file_path.endswith('.mb'):
        file_type = "mayaBinary"

    messager('Importing File (%s:)%s as %s' % (namespace, file_path, file_type))
    if not os.path.isfile(compute_smart_path(file_path)):
        raise RuntimeError("%s (%s) is not a valid file to import" % (file_path, file_type))

    if namespace:
        new_nodes = cmds.file(
            file_path,
            i=True,
            type=file_type,
            returnNewNodes=True,
            preserveReferences=preserve_references,
            namespace=namespace
        )

    else:
        new_nodes = cmds.file(
            file_path,
            i=True,
            type=file_type,
            returnNewNodes=True,
            preserveReferences=preserve_references
        )
    if parent and cmds.objExists(parent):
        parented = []
        for root in roots_of(new_nodes, False):
            try:
                new_root = cmds.parent(root, parent)
                parented += new_root + (cmds.listRelatives(new_root, allDescendents=True, fullPath=True) or [])
            except RuntimeError:
                pass
        return parented + ls(new_nodes, transforms=False, l=True)
    return new_nodes


def find_center_position_of_meshes(meshes):
    """
    Finds the center position of the bounding box of given meshes
    :param list[str] meshes: list of meshes
    :return: center position
    :rtype: list[float, float, float]
    """
    # Get the bounding box values for the first selected object
    first_object = meshes[0]
    bbox_min = cmds.getAttr(first_object + ".boundingBoxMin")[0]
    bbox_max = cmds.getAttr(first_object + ".boundingBoxMax")[0]

    # Initialize the total bounding box min and max values
    total_bbox_min = list(bbox_min)
    total_bbox_max = list(bbox_max)

    # Calculate the total bounding box by iterating over all selected objects
    for obj in meshes[1:]:
        bbox_min = cmds.getAttr(obj + ".boundingBoxMin")[0]
        bbox_max = cmds.getAttr(obj + ".boundingBoxMax")[0]

        for i in range(3):
            total_bbox_min[i] = min(total_bbox_min[i], bbox_min[i])
            total_bbox_max[i] = max(total_bbox_max[i], bbox_max[i])

    # Calculate the center position based on the total bounding box
    center_position = [(total_bbox_min[0] + total_bbox_max[0]) / 2.0,
                       (total_bbox_min[1] + total_bbox_max[1]) / 2.0,
                       (total_bbox_min[2] + total_bbox_max[2]) / 2.0]

    return center_position


def get_object_name_from_path(path):
    return path.split("|")[-1]


def handle_baked_assignations(messager):
    from smks_core.api.smks_studio import assign_from_baked_assignations
    assign_from_baked_assignations(None)


def bake_constrained_ctrls(*args, **kwargs):
    """
    It will bake all controllers connected to a constraint not referenced.
    May not work if a constraint is not directly connected to the attribute
    con/straintParentInverseMatrix (How can we make it more robust?)
    """
    try:
        messager = kwargs.pop("messager")
    except KeyError:
        messager = print_message

    ctrls = []
    start = cmds.playbackOptions(query=True, animationStartTime=True)
    end = cmds.playbackOptions(query=True, animationEndTime=True)
    constraints = [i for i in cmds.ls(type='constraint') if not cmds.referenceQuery(i, isNodeReferenced=True)]

    for constraint in constraints:
        try:
            ctrls = ctrls + [
                cmds.connectionInfo(constraint + '.constraintParentInverseMatrix', sourceFromDestination=True).split(
                    '.')[0]]
        except (ValueError, IndexError, AttributeError):
            pass
    ctrls = [i for i in ctrls if i]  # Remove empty constraints

    if ctrls:
        messager("Baking {} controllers".format(len(ctrls)))
        # Bake simulation as its more SOLIIIID
        cmds.bakeResults(ctrls, simulation=True, t=(start, end), *args, **kwargs)
        cmds.delete(constraints)

    return ctrls


def add_selection_to_set(name, messager=None):
    messager = messager or print_message

    selected = cmds.ls(sl=True) or []
    messager('Populate %s set with %s.' % (name, selected))
    try:
        assert_selection_set_exists(name, messager)
        cmds.sets(selected, addElement=name)
    except:
        cmds.sets(name=name)


def remove_selection_from_set(name):
    selected = cmds.ls(sl=True) or []
    try:
        cmds.sets(selected, remove=name)
    except TypeError as e:
        if "No object" not in str(e):  # another error
            raise


def repath_texture(new_texture_folder_path, messager):
    file_nodes = cmds.ls(type='file')
    textures = dict()

    for root, folders, files in os.walk(new_texture_folder_path):
        for file in files:
            textures[os.path.splitext(file)[0]] = os.path.join(root, file).replace('\\', '/')

    for node in file_nodes:
        old_path = cmds.getAttr(node + '.fileTextureName')
        basename = os.path.basename(old_path)
        new_path = textures.get(os.path.splitext(basename)[0])
        if new_path:
            messager("Repath from %s to %s" % (old_path, new_path))
            cmds.setAttr(node + '.fileTextureName', new_path, type='string')


def ensure_yeti_loaded(messager=None):
    messager('Ensuring Yeti plugins is loaded.')

    if not cmds.pluginInfo('pgYetiMaya', loaded=True, q=True):
        messager('  -> Loading Yeti...')
        cmds.loadPlugin('pgYetiMaya')
        cmds.pluginInfo("pgYetiMaya", edit=True, autoload=True)
    else:
        messager('  -> Already loaded.')


def ensure_alembic_loaded(messager=None):
    messager = messager or print_message
    messager('Ensuring Alembic plugins are loaded.')
    if (
            not cmds.pluginInfo('AbcExport', loaded=True, q=True)
            or
            not cmds.pluginInfo('AbcImport', loaded=True, q=True)
    ):
        messager('  -> Loading them...')
        cmds.loadPlugin('AbcExport')
        cmds.loadPlugin('AbcImport')
    else:
        messager('  -> Already loaded.')
        return


def _ensure_gpuCache_loaded(messager=None):
    messager = messager or print_message
    messager('Ensuring gpuCache is loaded.')
    if not cmds.pluginInfo('gpuCache', loaded=True, q=True):
        messager('  -> Loading it...')
        cmds.loadPlugin('gpuCache')
    else:
        messager('  -> Already loaded.')


def ensure_golaem_loaded(messager=None):
    messager = messager or print_message
    messager('Ensuring Golaem plugins is loaded.')

    if not cmds.pluginInfo('glmCrowd.mll', loaded=True, q=True):
        messager('  -> Loading Golaem...')
        cmds.loadPlugin('glmCrowd.mll')
    else:
        messager('  -> Golaem already loaded.')


def ensure_golaem_unloaded(messager=None):
    messager = messager or print_message
    messager('Ensuring Golaem plugins is unloaded.')

    if not cmds.pluginInfo('glmCrowd.mll', loaded=False, q=True):
        messager('  -> Unloading Golaem...')
        cmds.unloadPlugin('glmCrowd.mll')
    else:
        messager('  -> Golaem already unloaded.')


def release_golaem_license(messager=None):
    messager = messager or print_message
    messager('Ensuring Golaem license is not used.')

    if cmds.glmCheckLicense(full=True):
        messager('  -> Releasing Golaem License...')
        cmds.glmCheckLicense(release=True)
    else:
        messager('  -> Golaem already in PLE or no golaem license found')


def conform_objects_names(messager=None):
    if not messager:
        messager = print_message
    for obj in cmds.ls("*", "*:*", transforms=True, geometry=True):
        try:
            dst_name = cmds.getAttr(obj + '.initial_name')
        except:
            messager("WARN: Cannot find initial name of %s" % obj)
            continue
        if dst_name != obj:
            try:
                obj = cmds.rename(obj, dst_name)
            except RuntimeError as e:
                messager("Cannot rename %s: %s" % (obj, e))


def get_relatives(o):
    return (cmds.listRelatives(o, p=True, f=True) or []) + \
        (cmds.listRelatives(o, allDescendents=True, f=True) or []) + \
        (cmds.listRelatives(o, shapes=True, f=True) or [])


def move_to_matrix_position(asset, translateValues, rotateValues, scaleValues):
    cmds.xform(asset, absolute=True, translation=translateValues, rotation=rotateValues)
    try:
        cmds.setAttr("{}.scale".format(asset), *scaleValues, type="float3")
    except RuntimeError:
        # if cannot scale with ordinary attrs, try a rigging special attribute
        # cmds.setAttr(asset + ".lineupSize", lock=False)
        cmds.setAttr(asset + ".lineupSize", sum(scaleValues) / len(scaleValues))
        # cmds.setAttr(asset + ".lineupSize", lock=True)


def remove_smooth_preview():
    for object in cmds.ls("*"):
        cmds.displaySmoothness(object, polygonObject=0)


def make_transforms(transform_path):
    current = ""
    for part in transform_path.split('|'):
        transform = "%s|%s" % (current, part)
        if not cmds.objExists(transform):
            if current:
                cmds.group(empty=True, name=part, parent=current)
            else:
                cmds.group(empty=True, name=part)
        current = transform
    return current


def get_main_window(on_fail_message=""):
    from qtpy import QtWidgets

    try:
        from shiboken import wrapInstance  # @UnresolvedImport
    except ImportError:
        from shiboken2 import wrapInstance
    import maya.OpenMayaUI  # @UnresolvedImport

    mw = None
    ptr = maya.OpenMayaUI.MQtUtil.mainWindow()
    if ptr is not None:
        try:
            mw = wrapInstance(long(ptr), QtWidgets.QMainWindow)
        except NameError:
            mw = wrapInstance(int(ptr), QtWidgets.QMainWindow)
    if not mw:
        raise RuntimeError("Could not find the Main Window. {}".format(on_fail_message))
    return mw


def get_selection():
    return cmds.ls(selection=True)


def get_maya_frame_rate(time_unit=None):
    if not time_unit:
        time_unit = cmds.currentUnit(q=True, time=True)
    time_unit = time_unit.strip()
    if 'fps' in time_unit:
        return int(time_unit.replace('fps', ''))
    return _to_rate[time_unit]


def show(objects):
    cmds.showHidden(objects)


def filter_shape_by_attr(filter_attr_name, filter_attr_values, delete_others, messager):
    action = delete_others and 'Keeping only' or 'Looking for'
    messager('%s shape tranform if attr %s has one of %s)' % (action, filter_attr_name, filter_attr_values,))

    matches = []
    unmatches = []
    geometries = cmds.ls(geometry=True)
    transforms = cmds.listRelatives(geometries, p=True, path=True, f=True)
    for transform in transforms:
        tr = transform
        while not cmds.attributeQuery(filter_attr_name, node=tr, exists=True):
            tr = cmds.listRelatives(tr, p=True, f=True)
            if tr:
                tr = tr[0]
            else:
                break
        if not tr:
            unmatches.append(transform)
            continue
        v = cmds.getAttr(tr + '.' + filter_attr_name)
        try:
            v = eval(v)
        except NameError:
            v = str(v)
        match = False
        for f in filter_attr_values:
            if f in v:
                matches.append(transform)
                match = True
                break
        if not match:
            unmatches.append(transform)

    messager('%i transform matches.' % (len(matches),))

    if delete_others:
        messager('Deleting %i other shape(s)...' % (len(unmatches),))

        parents = set(cmds.listRelatives(unmatches, parent=True, f=True) or [])
        cmds.delete(unmatches)
        clean_unsed_transforms([str(parent) for parent in parents])

    return matches


def store_smks_attributes(attributes_per_namespace, messager):
    messager('Register Namespaces:')
    namespaces = cmds.namespaceInfo(listOnlyNamespaces=True)
    for namespace in namespaces:
        roots = list(list_root_in_namespaces(namespace, messager))
        messager(" - Namespace %s: %d roots" % (namespace, len(roots)))
        if roots:
            attributes = attributes_per_namespace.get(namespace) or ""
            selection_attribute = "%s=sel" % namespace.rsplit('_id', 1)[0]
            if selection_attribute not in attributes:
                attributes += ";" + selection_attribute
            set_smks_attribute(roots, namespace, messager)
            set_vray_selection_attributes(roots, attributes, messager)


def set_vray_selection_attributes(nodes, attributes, messager=None):
    messager = messager or print_message

    nodes = cmds.ls(nodes, transforms=True)
    messager('Setting Vray Selection Attributes')
    setted = 0

    if isinstance(attributes, dict):
        attributes = ';'.join("%s=%s" % (key, value) for key, value in attributes.items())
    for node in nodes:
        vray_attr = ''

        if not cmds.attributeQuery('vrayUserAttributes', node=node, exists=True):
            try:
                cmds.vray('addAttributesFromGroup', node, "vray_user_attributes", 1)
            except AttributeError:
                cmds.addAttr(node, ln='vrayUserAttributes', dt="string")
        else:
            vray_attr = (cmds.getAttr(node + '.vrayUserAttributes') or "") + ';'
        messager("Set vray attribute on %s" % node)
        value = vray_attr + attributes
        messager("\t" + value)
        cmds.setAttr(node + '.vrayUserAttributes', value, type='string')
        setted = setted + 1
    messager('\t%d nodes set' % setted)


def unlock_all(messager):
    messager("Unlock all nodes")
    cmds.lockNode(cmds.ls('*'), lock=False)


def unlock_nodes(nodes):
    cmds.lockNode(nodes, lock=False)


def get_alembic_start_frame(alembic_node):
    start_frame = cmds.getAttr('{0}.startFrame'.format(alembic_node))
    return start_frame


def edit_alembic_node_offset(alembic_node, offset_value):
    cmds.setAttr('{0}.offset'.format(alembic_node), int(offset_value))


def clean_sequencer():
    if cmds.ls(type='shot'):
        for sh in cmds.ls(type='shot'):
            cmds.shot(sh, edit=True, lock=False)
            cmds.shot(sh, edit=True, unlinkAudio=True)
            cmds.delete(sh)


def organize_sequencer(shot_cam, sequence_in, sequence_out, messager=None):
    if not messager:
        messager = print_message

    messager('Add Shot to Sequencer:', shot_cam, sequence_in, sequence_out)
    cmds.shot(
        shot_cam,
        shotName=shot_cam.split(':')[0],
        currentCamera=shot_cam,
        startTime=sequence_in,
        endTime=sequence_out,
        sequenceStartTime=sequence_in,
        sequenceEndTime=sequence_out
    )


def add_sound(sound_path, sound_name, shot_in, messager=None):
    import maya.mel

    if not messager:
        messager = print_message

    messager("Adding sound %s:%s at %s" % (sound_name, sound_path, shot_in))

    if cmds.ls(sound_name):
        messager("\tDeleting existing")
        cmds.delete(sound_name)

    cmds.sound(name=sound_name, offset=shot_in, file=sound_path)
    gPlayBackSlider = maya.mel.eval('$tmpVar=$gPlayBackSlider')
    cmds.timeControl(gPlayBackSlider, edit=True, sound=sound_name)


def clear_sound_files():
    for s in cmds.ls(type='audio'):
        cmds.delete(s)


def lock_selected_asset_transforms(asset):
    for attr in AXES_TRANSFORM_ATTRS:
        cmds.setAttr('{0}.{1}'.format(asset, attr), lock=True)


def all_parents(objects):
    parents = set()
    for ctrl in cmds.ls(objects, l=True):
        parent = ''
        for part in ctrl.split('|')[1:][:-1]:
            parent += '|' + part
            parents.add(parent)
    return list(parents)


def convert_mp4_to_mov(path):
    import shutil
    if path.endswith('.mp4'):
        dest = path.replace('.mp4', '.mov')
        if os.path.exists(dest):
            return dest
        else:
            shutil.copy2(path, dest)
            return dest


def create_camera_for_board(board_path, is_mov=True, parent='', offset=0, frame_in='', frame_out=''):
    if cmds.objExists('BOARD_CAM*'):
        cmds.delete('BOARD_CAM*')

    sh_camera = cmds.camera(name='BOARD_CAM')
    cmds.setAttr('{0}.visibility'.format(sh_camera[0]), False)

    if is_mov:
        type_id = 2
        if board_path.endswith('.mp4'):
            board_path = convert_mp4_to_mov(board_path)
    else:
        type_id = 0

    ip_node_list = cmds.imagePlane(
        name='{0}_ip'.format(sh_camera[0]),
        camera=sh_camera[0],
        lookThrough=sh_camera[0],
        fileName=board_path
    )

    for ip_node in ip_node_list:
        if 'ipShape' in ip_node:
            cmds.setAttr('{0}.useFrameExtension'.format(ip_node), True)
            cmds.setAttr('{0}.type'.format(ip_node), type_id)
            if offset != 0:
                cmds.setAttr('{0}.frameOffset'.format(ip_node), offset)
            if frame_in:
                cmds.setAttr('{0}.frameIn'.format(ip_node), frame_in)
            if frame_out:
                cmds.setAttr('{0}.frameOut'.format(ip_node), frame_out)

            # For some reasons, displayOnlyIfCurrent does not toggle the UI 'looking through camera' its connected to
            # (but it works nonetheless...)
            cmds.setAttr('{0}.displayOnlyIfCurrent'.format(ip_node), True)

    if parent:
        cmds.parent(sh_camera[0], parent)

    return sh_camera[0]


def tear_off_clean_camera(shot_camera, w=1280, h=720, display_resolution=True, safe_action=True, safe_title=True):
    global WIN

    if 'WIN' in globals():
        try:
            cmds.deleteUI(WIN)
        except:
            pass

    change_default_resolution(w, h)

    camera_label = 'BOARD_CAM'
    WIN = cmds.window(w=1280, h=720)
    fra = cmds.frameLayout(lv=0)
    mod = cmds.modelPanel(l=camera_label)
    sho = cmds.showWindow()

    if 'Shape' not in shot_camera:
        camera_shape = cmds.listRelatives(shot_camera, children=True, type='camera')

    cmds.lookThru(camera_shape, mod)

    cmds.modelEditor(mod, edit=True, allObjects=False)
    cmds.modelEditor(mod, edit=True, imagePlane=True)
    cmds.modelEditor(mod, edit=True, grid=False)

    shot_cam_shape = cmds.listRelatives(shot_camera, children=True)
    for shape in shot_cam_shape:
        cmds.camera(shape, edit=True, displayResolution=display_resolution)
        cmds.camera(shape, edit=True, displaySafeAction=safe_action)
        cmds.camera(shape, edit=True, displaySafeTitle=safe_title)


def change_default_resolution(w=1920, h=1080):
    cmds.setAttr('defaultResolution.width', w)
    cmds.setAttr('defaultResolution.height', h)


def get_render_resolution():
    w = cmds.getAttr('defaultResolution.width')
    h = cmds.getAttr('defaultResolution.height')
    return int(w), int(h)


def get_all_audios(start, end):
    import bisect

    audios = []
    for audio in cmds.ls(type="audio"):
        audio_start = cmds.getAttr("%s.offset" % audio)
        audio_end = start + int(cmds.getAttr("%s.duration" % audio))
        audios.append((audio, audio_start, audio_end))
    audios = sorted(audios, key=lambda x: x[2])
    keys = [audio[2] for audio in audios]

    audio_i = bisect.bisect_left(keys, start)
    sounds = []
    if audio_i >= 0:
        while audio_i < len(audios) and audios[audio_i][1] < end:
            sounds.append(audios[audio_i][0])
            audio_i += 1
    return sounds


def delete_history(asset_list, remove_connections=False, **kwargs):
    errors = []
    for asset in asset_list:
        try:
            cmds.delete(asset, constructionHistory=True, **kwargs)
        except ValueError as e:
            errors.append(str(e))
        else:
            if remove_connections:
                try:
                    unlock_transforms(asset, remove_connections=True)
                except RuntimeError as e:
                    errors.append(str(e))
    if errors:
        raise RuntimeError("Some errors happened:\n - {}".format(
            "\n - ".join(errors)
        ))


def remove_attribute_incoming_connections(attribute):
    """
    Remove all incoming connections (such as constraints)
    for the given attribute
    """
    connections = list_connections(attribute, source=True)
    for destination, sources in connections.items():
        cmds.setAttr(destination, lock=False)
        for s in sources:
            try:
                cmds.disconnectAttr(s, destination)
            except RuntimeError as e:
                try:
                    cmds.disconnectAttr(destination, s)
                except RuntimeError as e:
                    print(e)


def remove_objects_incoming_connections(objects):
    """
    Remove all incoming connections (such as constraints)for the given objects
    """
    for asset in objects:
        for attr in cmds.listAttr(asset, connectable=True, settable=True):
            # Maya is a dumb and can return an attribute which does not exist
            if not cmds.attributeQuery(attr, node=asset, exists=True):
                continue
            obj_attr = "{}.{}".format(asset, attr)
            connections = list_connections(obj_attr, source=True)
            for destination, sources in connections.items():
                for s in sources:
                    try:
                        cmds.disconnectAttr(s, destination)
                    except RuntimeError:
                        try:
                            cmds.disconnectAttr(destination, s)
                        except RuntimeError as e:
                            print(e)


def get_all_actors_by_type(actor_type):
    ref_paths = [path for path in cmds.file(query=True, reference=True) if actor_type in path]

    all_actors = []

    for path in ref_paths:
        namespace = cmds.referenceQuery(path, namespace=True)

        root = "%s:GEO" % namespace

        if not cmds.objExists(root):
            print("%s not found" % root)
            continue

        all_actors.append(cmds.ls(root, l=True)[0])

    return all_actors


def export_mcx_cache(objects, cache_file='', start_frame=1, end_frame=100, use_timeline=False,
                     file_per_frame=False, cache_per_geo=False, force_export=True, is_temp=True,
                     messager=None):
    '''
    :return geo: List of geometry to cache
    :rtype geo: list
    :return cache_file: Output file name
    :rtype cache_file: str
    :return start_frame: Start frame for cache output
    :rtype start_frame: int
    :return end_frame: End frame for cache output
    :rtype end_frame: int
    :return use_timeline: Get start and end from from the timeline
    :rtype use_timeline: bool
    :return file_per_frame: Write file per frame or single file
    :rtype file_per_frame: bool
    :return cache_per_peo: Write file per shape or single file
    :rtype cache_per_geo: bool
    :return force_export: Force export even if it overwrites existing files
    :rtype force_export: bool
    '''
    from maya import mel
    import tempfile

    messager = messager if messager is not None else print_message

    geo = cmds.ls(objects, type="mesh", l=True)
    if not geo and objects:
        geo = cmds.listRelatives(objects, parent=True, fullPath=True)

    if is_temp:
        temp_filepath = os.path.join(tempfile.gettempdir(),
                                     "RR",
                                     "mcx",
                                     "from_maya_%s.mcx" % geo[0].split("|")[-1].split(':')[0]
                                     )

        temp_filepath = temp_filepath.replace('\\', '/')

        if not os.path.exists(os.path.dirname(temp_filepath)):
            os.makedirs(os.path.dirname(temp_filepath))

        cache_file = temp_filepath

    # Constant values needed
    # Need to use int for bool instead of True / False, because it will be translated into a string for mel eval
    # version :
    version = 6
    # Refresh while caching
    refresh = 1
    # Use Name as prefix
    use_prefix = 0
    # Cache action ("add", "replace", "merge", "mergeDelete" or "export")
    cache_action = "export"
    # frame rate
    sim_rate = 1

    # Frame range
    if use_timeline:
        start_frame = cmds.playbackOptions(query=True, animationStartTime=True)
        end_frame = cmds.playbackOptions(query=True, animationEndTime=True)

    # Cache file distribution
    if file_per_frame:
        cache_dist = "OneFilePerFrame"
    else:
        cache_dist = "OneFile"

    # Determine destination directory and file
    file_name = os.path.basename(cache_file)
    cache_dir = os.path.dirname(cache_file)
    base_name = file_name.replace('.' + file_name.split('.')[-1], '')

    # Export cache
    cmds.select(geo)

    mel_cmd = 'doCreateGeometryCache %s {"3", "%s", "%s", "%s", "%s", "%s", "%s", "%s", ' \
              '"%s", "%s", "%s", "1", "1", "0", "1", "mcx", "1"' \
              '};' % (
                  version, start_frame, end_frame, cache_dist, refresh, cache_dir,
                  int(cache_per_geo), base_name, use_prefix, cache_action, int(force_export)
              )

    messager("Execute Geo Export: {}".format(mel_cmd))
    mel.eval(mel_cmd)

    return cache_file


def import_mcx_cacheList(geo_list, cache_path, cache_file_list=[]):
    """
    Import and connect geometry cache files from a specified path to the input geometry list
    :return geo: List of geometry to load cache onto
    :rtype geo: list
    :return cache_path: Directory path to load cache files from
    :rtype cache_path: str
    :return cache_file_list: List of cache_files to load. If empty, use geometry shape names (Optional)
    :rtype cache_file_list: list
    """
    import os

    # Check source directory path
    if not os.path.isdir(os.path.dirname(cache_path)):
        raise Exception('Cache path "{0}" does not exist!'.format(cache_path))
    if not cache_path.endswith('/'):
        cache_ext = os.path.splitext(cache_path)[-1]
        cache_path = os.path.splitext(cache_path)[0]

    # Check cacheFile list
    if cache_file_list and not (len(cache_file_list) == len(geo_list)):
        raise Exception('Cache file and geometry list does not match!')

    # For each geometry in list
    for i, geo in enumerate(geo_list):
        # Check geo
        if not cmds.objExists(geo):
            continue
            # raise Exception('Geometry "{0}" does not exist'.format(geo_list[i]))

        # Determine cache file
        if cache_file_list:
            cache_file = '{0}{1}{2}'.format(cache_path, cache_file_list[i], cache_ext)

        else:
            cache_file = '{0}{1}'.format(cache_path, cache_ext)

        # Check file
        if not os.path.isfile(cache_file):
            raise Exception('Cache file "{0}" does not exist!'.format(cache_file))

        # Import cache
        import_mcx_cache(geo, cache_file)


def import_mcx_cache(geo, cache_file):
    '''
    Import and connect geometry cache file to the specified geometry
    :return geo: Geometry to load cache to
    :rtype geo: str
    :return cacheFile: Geometry cache file path to load
    :rtype cacheFile: str
    '''
    import os
    from .rigging_anim import remove_objects_animation_keys

    # Check geo
    if not cmds.objExists(geo):
        raise Exception('Geometry "{0}" does not exist!'.format(geo))

    # Check file
    if not os.path.isfile(cache_file):
        raise Exception('Cache file "{0}" does not exist!'.format(cache_file))

    # Load cache
    mel_cmd = 'doImportCacheFile "%s" "" {"%s"} {};' % (cache_file, geo)
    # remove animations and constraint to use only geo cache as source of
    # animation
    remove_objects_animation_keys([geo])
    remove_objects_incoming_connections([geo])
    try:
        mel.eval(mel_cmd)
    except Exception as e:
        print(e)


def generate_alembic_for_asset(filepath="", root="", start=1, end=100, one_frame=True, is_temp=True):
    from maya import mel
    import tempfile

    # ensure_alembic_loaded()

    if is_temp:
        temp_filepath = os.path.join(tempfile.gettempdir(),
                                     "RR",
                                     "abc",
                                     "from_maya.abc")

        temp_filepath = temp_filepath.replace('\\', '/')

        if not os.path.exists(os.path.dirname(temp_filepath)):
            os.makedirs(os.path.dirname(temp_filepath))

        filepath = temp_filepath

    if one_frame:
        start = end = 1
    mel_cmd = 'AbcExport -j "-frameRange {0} {1} -dataFormat ogawa -root {2} -file {3}";'.format(
        start, end, root, filepath)
    print('CMD : ', mel_cmd)

    mel.eval(mel_cmd)

    return filepath


def assign_lambert(objects_to_assign, shader_name, color=None):
    """
    Assigns a lambert to given objects
    If the shader does not already exist, creates it
    :param objects_to_assign: objects to assign the shader to
    :param shader_name: name of shader
    :param color: color (optional)
    :return: shader
    """
    shader = shader_name
    if not cmds.objExists(shader_name):
        shader = cmds.shadingNode(
            "lambert",
            n=shader_name,
            asShader=True
        )
        if color:
            cmds.setAttr(
                "{}.color".format(shader),
                color[0], color[1], color[2],
                type="double3"
            )
    shader_engine = cmds.listConnections("{}.outColor".format(shader))
    if not shader_engine:
        shader_engine = cmds.sets(
            n="{}SG".format(shader_name),
            em=True, noSurfaceShader=True,
            renderable=True
        )
        cmds.connectAttr(
            "{}.outColor".format(shader),
            "{}.surfaceShader".format(shader_engine),
            force=True
        )
    else:
        shader_engine = shader_engine[0]

    cmds.sets(
        objects_to_assign,
        e=True,
        forceElement=shader_engine
    )

    return shader_name


def fix_broken_shader(messager=None):
    import maya.cmds as cmds

    from smks_core.api.smks_studio import get_shaders_from_objects, assign_shader

    if not messager:
        messager = print_message

    lamberts = cmds.ls('lambert1', materials=True)

    if lamberts:
        material = lamberts[0]
    else:
        messager("Making new lambert")
        material = cmds.shadingNode('lambert', name="default_lambert", asShader=True)

    for my_referenced_object in cmds.ls(type='mesh'):
        shadingGrps = get_shaders_from_objects([my_referenced_object])
        if not shadingGrps:
            messager("Fix %s shader" % my_referenced_object)
            try:
                assign_shader(material, [my_referenced_object])
            except Exception as e:
                messager("\tCannot fix it ! %r" % e)


def clean_renders_nodes():
    cmds.unloadPlugin('mtoa', force=True)
    cmds.unloadPlugin('arnold', force=True)


def repath_all_with_smart_paths():
    """
    Repath all maya path with env variables
    :return:
    """
    from smks_studio.utils.file import make_smart_path
    from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox.maya_functions import get_reference

    for node in cmds.ls(type="AlembicNode"):
        path = cmds.getAttr("%s.abc_File" % node)
        if os.path.exists(path):
            cmds.setAttr("%s.abc_File" % node, make_smart_path(path), type="string")
    for node in cmds.ls(type="audio"):
        path = cmds.getAttr("%s.filename" % node)
        if os.path.exists(path):
            cmds.setAttr("%s.filename" % node, make_smart_path(path), type="string")
    for node in cmds.ls(type='file'):
        path = cmds.getAttr("%s.fileTextureName" % node)
        if os.path.exists(path):
            cmds.setAttr("%s.fileTextureName" % node, make_smart_path(path), type="string")

    for reference in get_reference(selection=False):
        try:
            path = cmds.referenceQuery(reference, filename=True, unresolvedName=True)
        except RuntimeError:
            continue
        if os.path.exists(path):
            change_reference(reference, path)


def get_camera(name, type="camera"):
    return cmds.ls(name, type=type)[0]


def get_cameras(name, type="camera"):
    return cmds.ls(name, type=type)


def get_user_cameras():
    cameras = cmds.ls(cameras=True)
    return [camera for camera in cameras
            if cmds.listRelatives(camera, p=True)[0] not in ('front', 'persp', 'side', 'top')]


def remove_cameras():
    """
    Remove all cameras in the scene apart from base cams
    """
    base_cams = ["persp", "top", "front", "side"]
    for cam in cmds.ls(type="camera"):
        transform = cmds.listRelatives(cam, p=True)
        if transform not in base_cams:
            cmds.delete(transform)


def bake_hair(namespace, first, last, export_path, name, messager):
    messager('Exporting Hair Cache to %r from %s' % (export_path, namespace))

    samples = 3
    exported = []

    try:
        nodes = cmds.namespaceInfo(namespace, lod=True, dp=True, fn=True)
    except RuntimeError as e:
        messager(e)
        return exported
    yeti_nodes = cmds.ls(nodes, type='pgYetiMaya')
    for yeti_node in yeti_nodes:
        messager('  Baking Yeti Node %r' % yeti_node)
        try:
            yeti_node_tr = yeti_node.split('Shape')[0]  # Ugly shit !!!!
            if cmds.getAttr(yeti_node_tr + '.visibility') is not True:
                continue
            short_name = name + '_' + yeti_node.split(':', 1)[-1]
            ppath = os.path.join(export_path, short_name)
            if not os.path.exists(ppath):
                os.makedirs(ppath)
            cache_name = os.path.join(ppath, short_name + '.%04d.fur')
            cache_name = cache_name.replace('\\', '/')
            cmds.setAttr(yeti_node + '.fileMode', 0)
            messager('  Baking to cache: %r' % cache_name)
            cmd = 'pgYetiCommand -writeCache "%s" -range %i %i -samples %i -sampleTimes "-1 0 1" %s ' % (
                cache_name, first, last, samples, yeti_node
            )
            messager('    (%s)' % (cmd,))
            mel.eval(cmd)
        except Exception as err:
            import traceback
            traceback.print_exc()
            error_msg = str(err)
            messager('  !!! WARNING !!! Error baking yeti node %s: %s' % (yeti_node, error_msg))
        else:
            exported.append((cache_name, short_name))

    messager('Hair Cache export done.')
    return exported


def copy_paste_animation(asset_source, asset_target):
    attrList = cmds.listAttr(asset_source, keyable=True)
    shin = cmds.playbackOptions(animationStartTime=True, query=True)
    shout = cmds.playbackOptions(animationEndTime=True, query=True)
    if attrList:
        for attr in attrList:
            try:
                cmds.copyKey(asset_source, time=(shin, shout))
                cmds.pasteKey(asset_target, time=(shin, shout), option='replace')
            except:
                continue


def compare_transformations(transform_1, transform_2, epsilon=0.01):
    """
    :param transform_1: tuple of (translate, rotate, scale)
    :param transform_2: tuple of (translate, rotate, scale)
    :return: True if the two transforms are equal (according to an epsilon diff)
    """
    for i in range(3):
        diff = sum(abs(value_1 - value_2) for (value_1, value_2) in zip(transform_1[i], transform_2[i]))
        if diff > epsilon:
            return False
    return True


def transform_is_identity(similar_transforms):
    for i in range(2):
        for j in range(3):
            if abs(similar_transforms[i][j]) > 0.001:
                return False
    for j in range(3):
        if abs(similar_transforms[2][j] - 1) > 0.001:
            return False
    return True


def uniform_scale(object, scale, freeze=False):
    cmds.setAttr("%s.scaleX" % object, scale)
    cmds.setAttr("%s.scaleY" % object, scale)
    cmds.setAttr("%s.scaleZ" % object, scale)
    if freeze:
        try:
            cmds.makeIdentity(
                object, apply=True,
                translate=False, rotate=False, scale=True,
                normal=True, preserveNormals=True
            )
        except RuntimeError as e:
            logging.getLogger('kabaret.smks_studio.maya').warning("Cannot Freeze %s: %s" % (object, e))


def get_distance_from_camera(namespaces_list, camera, frame_step=10, messager=None):
    import math
    import maya.OpenMaya as om
    import maya.OpenMayaUI as omu

    messager = messager or print_message

    data = {}

    start, end = get_range()

    # disable reference display
    objs = cmds.ls(type=['mesh', 'transform'], l=1)

    for obj in objs:
        try:
            cmds.setAttr(obj + '.overrideDisplayType', 0)
        except:
            pass

    for frame in range(int(start), int(end), frame_step):
        cmds.currentTime(frame)

        for namespace in namespaces_list:
            data[namespace] = {}
            data[namespace]["distance"] = []
            data[namespace]["size"] = []
            data[namespace]["visible"] = True

            max_bb = [0, 0, 0, 0, 0, 0]

            if not cmds.objExists("{}RN".format(namespace)):
                messager('%s : cannot find reference node' % namespace)
                namespaces_list.remove(namespace)
                continue

            # create the asset bbox
            for shape in cmds.ls(cmds.referenceQuery("{}RN".format(namespace), nodes=True), l=True,
                                 et=("mesh", "gpuCache")):
                for transform in cmds.listRelatives(shape, parent=True, type="transform", f=True):

                    for n, coord in enumerate(cmds.xform(transform, q=True, bb=True, ws=True)):
                        if abs(coord) > abs(max_bb[n]):
                            max_bb[n] = coord

            W = abs(max_bb[3] - max_bb[0])
            D = abs(max_bb[4] - max_bb[1])
            H = abs(max_bb[5] - max_bb[2])
            x = max_bb[3] - (W * 0.5)
            y = max_bb[4] - (D * 0.5)
            z = max_bb[5] - (H * 0.5)

            bounding_box = cmds.xform(transform, q=True, bb=True, ws=True)

            x_size = abs(bounding_box[3] - bounding_box[0])
            y_size = abs(bounding_box[4] - bounding_box[1])
            z_size = abs(bounding_box[5] - bounding_box[2])

            size = x_size * y_size * z_size

            cam_x, cam_y, cam_z = get_world_transformations(camera)[0]
            distance = math.sqrt((x - cam_x) ** 2 + (y - cam_y) ** 2 + (z - cam_z) ** 2)
            data[namespace]["distance"].append(distance)
            data[namespace]["size"].append(size)

            # make only geo and gpuCache visible
            active_view = 'modelPanel4'

            cmds.modelEditor(active_view, e=1, alo=0)
            cmds.modelEditor(active_view, e=1, polymeshes=1)
            cmds.modelEditor(active_view, e=1, pluginObjects=('gpuCacheDisplayFilter', 1))

            # get all objects in camera view
            mdag_path = om.MDagPath()
            sel = om.MSelectionList()
            sel.add(camera)
            sel.getDagPath(0, mdag_path)

            # Create frustum object with camera.
            draw_traversal = omu.MDrawTraversal()
            try:
                draw_traversal.setFrustum(mdag_path, cmds.getAttr("defaultResolution.width"),
                                          cmds.getAttr("defaultResolution.height"))  # Use render's resolution.
                draw_traversal.traverse()  # Traverse scene to get all objects in the camera's view.
            except:
                pass

            visible_objs = []

            # Loop through objects within frustum.
            for i in range(draw_traversal.numberOfItems()):
                # It will return shapes at first, so we need to fetch its transform.
                shape_dag_path = om.MDagPath()
                draw_traversal.itemPath(i, shape_dag_path)
                transform_dag_path = om.MDagPath()
                om.MDagPath.getAPathTo(shape_dag_path.transform(), transform_dag_path)

                # Get object's long name and make sure it's a valid transform.
                obj = transform_dag_path.fullPathName()
                if cmds.objExists(obj):
                    visible_objs.append(obj)

            for shape in cmds.ls(cmds.referenceQuery("%sRN" % namespace, nodes=True), l=True, et=("mesh", "gpuCache")):
                for transform in cmds.listRelatives(shape, parent=True, type="transform", f=True):
                    if visible_objs and transform not in visible_objs:
                        data[namespace]["visible"] = False

    for namespace in namespaces_list:
        data[namespace]["distance"] = min(data[namespace]["distance"])
        data[namespace]["size"] = min(data[namespace]["size"])

    return data


def list_objects_in_camera_frustum(cam):
    import maya.OpenMaya as OpenMaya
    import maya.OpenMayaUI as OpenMayaUI

    # Display camera frustum
    cmds.setAttr("{}.displayCameraFrustum".format(cam), True)

    # Add camera to MDagPath.
    mdag_path = OpenMaya.MDagPath()
    sel = OpenMaya.MSelectionList()
    sel.add(cam)
    sel.getDagPath(0, mdag_path)

    # Create frustum object with camera.
    draw_traversal = OpenMayaUI.MDrawTraversal()
    draw_traversal.setFrustum(
        mdag_path,
        int(cmds.getAttr("defaultResolution.width")*1.2),  # Use render's resolution + margin
        int(cmds.getAttr("defaultResolution.height")*1.2)
    )
    draw_traversal.traverse()  # Traverse scene to get all objects in the camera's view.

    frustum_objs = []

    # Loop through objects within frustum.
    for i in range(draw_traversal.numberOfItems()):
        # It will return shapes at first, so we need to fetch its transform.
        shape_dag_path = OpenMaya.MDagPath()
        draw_traversal.itemPath(i, shape_dag_path)
        transform_dag_path = OpenMaya.MDagPath()
        OpenMaya.MDagPath.getAPathTo(shape_dag_path.transform(), transform_dag_path)

        # Get object's long name and make sure it's a valid transform.
        obj = transform_dag_path.fullPathName()
        if cmds.objExists(obj):
            frustum_objs.append(obj)

    return frustum_objs


def switch_eval_mode(mode):
    valid_modes = ["parallel", "dg", "off", "serial", "serialuncached"]

    l_mode = mode.lower()
    if l_mode not in valid_modes:
        return

    if mode == "dg":
        l_mode = "off"
    if mode == "serialuncached":
        l_mode = "serialUncached"

    cmds.evaluationManager(mode=l_mode)
    start_frame = cmds.playbackOptions(q=1, min=1)
    cmds.currentTime(start_frame)


def retarget_attribute_path(maya_object, attribute, new_path,
                            if_exists_behavior=UPDATE_IF_EXISTS, messager=None):
    """
    Get the referenced file/folder from the given maya attribute, copy it in another location and
    change the attribute with the new path
    :param str maya_object: maya object path
    :param str attribute: maya attribute
    :param str new_path: new location
    :param if_exists_behavior: behavior if the new location already exists, see constants like
    smks_studio.utils.file.UPDATE_IF_EXISTS (default value)
    :return: the new path (it can change from the given new_path according to the if_exists_behavior
    parameter
    """

    if not messager:
        messager = print_message

    maya_attribute = "{}.{}".format(maya_object, attribute)

    try:
        current_path = cmds.getAttr(maya_attribute)
    except RuntimeError:
        current_path = ''

    new_path = copy_file(current_path, new_path, if_exists_behavior=if_exists_behavior,
                         logger=messager, ensure_dir_exists=True)

    cmds.setAttr(maya_attribute, new_path, type="string")
    return new_path


def clean_unused_references():
    """
    Remove all unloaded refs and unknown refs
    """
    deleted = []
    for ref in cmds.ls(rf=True):
        try:
            loaded = cmds.referenceQuery(ref, isLoaded=True)
        except RuntimeError:
            loaded = False

        if loaded:
            continue

        try:
            ref_path = cmds.referenceQuery(ref, filename=True)
        except RuntimeError:
            cmds.delete(ref)  # unknown refs
        else:
            cmds.file(ref_path, removeReference=True)
        deleted.append(ref)

    return deleted


def repath_paths(to_replace_path, replacing_path):
    unloaded = []
    ref_paths = cmds.file(query=True, reference=True)
    for path in ref_paths:
        node = cmds.referenceQuery(path, referenceNode=True)
        if cmds.referenceQuery(node, isLoaded=True):
            unload_reference(node)
            unloaded.append(node)

    files = get_all_scene_path_objects()
    if files:
        cmds.filePathEditor(files, replaceField="pathOnly",
                            replaceString=(to_replace_path, replacing_path),
                            replaceAll=True)
    for node in unloaded:
        try:
            load_reference(node)
        except Exception:
            logging.getLogger('kabaret.smks_studio.maya').exception("Cannot reload {}".format(node),
                                                                    exc_info=True)
    return files


def get_all_scene_paths():
    dirs = cmds.filePathEditor(query=True, listDirectories="") or []
    files = []
    for directory in dirs:
        items = cmds.filePathEditor(query=True, listFiles=directory, withAttribute=True)
        for i in range(len(items) - 1):
            files.append((items[i + 1], items[i]))
            i += 1
    return files


def get_all_scene_path_objects():
    dirs = cmds.filePathEditor(query=True, listDirectories="") or []
    files = []
    for directory in dirs:
        files += cmds.filePathEditor(query=True, listFiles=directory, attributeOnly=True)
    return files


def get_available_index(node_array_attr):
    """
    Return the first unconnected index of an array attribute.
    :param str node_array_attr: maya node's array attribute
    :return: first free index
    :rtype: index
    """

    def missing_elements(index_list):
        """
        Output a new list with unconnected indices if array is sparse.
        """
        start, end = index_list[0], index_list[-1]
        for i in range(start, end + 1):
            connections = cmds.listConnections("{}[{}]".format(node_array_attr, i))
            if connections is None:
                return i

    indices = cmds.getAttr(node_array_attr, mi=True)
    if not indices:
        return 0
    missing_index = missing_elements(indices)
    if not missing_index:
        return indices[-1] + 1
    else:
        return missing_index


def unload_useless_plugins():
    """
    Unload all plugins that are not used in the scene,
    potentially making the scene lighter
    """
    import maya.cmds

    print("UNLOAD plugins")
    for plugin in maya.cmds.pluginInfo(listPluginsPath=True, q=True):
        try:
            maya.cmds.pluginInfo(plugin, e=True, autoload=False)
            maya.cmds.unloadPlugin(plugin)
            print("Successfully unloaded {}".format(plugin))
        except RuntimeError:
            print("Cant unload plugin {} as it is still in use".format(plugin))


def clean_maya_covid():
    """
    https://forums.autodesk.com/t5/maya-forum/saving-file-creates-a-warning-in-chinese-characters/td-p/9731549
    We are aware of a script that is attempting to clean out a previous malicious code (virus)
    that was floating around a few months back
    """
    import maya.cmds as cmds
    import os

    script_nodes = cmds.ls("vaccine_gene", type="script")
    if script_nodes:
        print("REMOVE VIRUS %s" % script_nodes)
        cmds.delete(script_nodes)

    script_nodes = cmds.ls("breed_gene", type="script")
    if script_nodes:
        print("REMOVE VIRUS %s" % script_nodes)
        cmds.delete(script_nodes)

    jobs = cmds.scriptJob(lj=True) or []
    for job in jobs:
        if "leukocyte.antivirus()" in job:
            print("REMOVE VIRUS %s" % job)
            id = job.split(":")[0]
            if id.isdigit():
                cmds.scriptJob(k=int(id), f=True)

    user_scripts = os.path.join(cmds.internalVar(userAppDir=True), "scripts")
    for script in os.listdir(user_scripts):
        if 'vaccine' in script:
            script_path = os.path.join(user_scripts, script)
            print("REMOVE VIRUS %s" % script_path)
            os.remove(script_path)
        if script == 'userSetup.py':
            user_script = os.path.join(user_scripts, script)
            user_content = []
            with open(user_script) as fp:
                for line in fp.readlines():
                    if 'vaccine' not in line and 'leukocyte' not in line:
                        user_content.append(line)
                    else:
                        print("REMOVE VIRUS %s:%s" % (script, line))
            with open(user_script, 'w') as fp:
                fp.writelines(user_content)


def take_snapshot(file_path, width=512, height=512):
    frame = int(cmds.currentTime(q=True))

    if "." in os.path.basename(file_path):
        file_path = file_path.rsplit(".", 1)[0]

    padding = 4

    snapshot_path = cmds.playblast(
        format="image",
        filename=file_path,
        clearCache=1,
        startTime=frame,
        endTime=frame,
        viewer=0,
        showOrnaments=0,
        offScreen=True,
        framePadding=padding,
        w=width, h=height,
        percent=100,
        compression="png",
        quality=100
    )

    snapshot_path = snapshot_path.replace('#'*padding, str(frame).zfill(padding))

    if os.path.isfile(snapshot_path):
        return snapshot_path
    raise RuntimeError("Cannot find the created blast {}".format(snapshot_path))


def check_histories(objects=None):
    cleaned = []
    if objects:
        transforms = cmds.ls(objects, type="transform")
    else:
        transforms = cmds.ls(type="transform")
    for transform in transforms:
        if transform.endswith("_guide") or "_crv" in transform:
            continue
        shapes = cmds.listRelatives(transform, shapes=True) or []
        if len(shapes) > 1 and not any(("Orig" in shape or "Deformed" in shape) for shape in shapes):
            if not all("nurbs" in cmds.nodeType(shape) for shape in cmds.ls(shapes, l=True)):
                cleaned.append(transform)
    return cleaned


def clean_histories(objects):
    cleaned = []

    for o in objects:
        try:
            cleaned.append(cmds.ls(cmds.bakePartialHistory(o, prePostDeformers=True), l=True)[0])
        except RuntimeError as e:
            print(e)

    return cleaned


def clean_weird_transforms():
    cleaned = []
    for transform in cmds.ls(type="transform"):
        transform_name = transform.rsplit("|", 1)[-1]
        if transform_name.count("_msh") > 1 or transform_name.count("_grp") > 1:
            cleaned.append(transform)
    if cleaned:
        cmds.delete(sorted(cleaned, key=lambda x:-len(x)))
    return cleaned


def find_homonyms(objects=None):
    homonyms = []
    if not objects:
        objects = cmds.ls(type="transform", sn=True)
    else:
        objects = cmds.ls(objects, sn=True)
    for transform in objects:
        if '|' in transform:
            homonyms.append(transform)
    return homonyms


def show_only(patterns):
    if isinstance(patterns, basestring):
        patterns = [patterns]

    objects = cmds.ls(patterns, long=True)
    connected = cmds.listHistory(objects, allConnections=True) + all_parents(objects)

    cmds.select(cmds.ls(connected + objects, type="transform"), r=True)
    cmds.showHidden()
    cmds.select(cmds.ls(type="transform"), toggle=True)
    cmds.hide()


def dock(widget, width=300, height=650, title=""):
    """
    Creates a workspaceControl based on the given object name, that will make the widget dockable
    The workspaceControl will save it's position and where it's docked automatically.
    :param QtWidgets.QWidget widget: widget to dock
    :param int width: initial width of dock window
    :param int height: initial height of dock window
    :param str title: dock window title
    """

    from qtpy import QtWidgets, QtCore
    import shiboken2
    from maya import OpenMayaUI as omui

    if not title:
        title = widget.windowTitle()

    control_name = title + "WorkspaceControl"

    if cmds.workspaceControl(control_name, q=True, exists=True):
        cmds.workspaceControl(control_name, e=True, close=True)
        cmds.deleteUI(control_name, control=True)

    dock_control = cmds.workspaceControl(
        control_name,
        initialWidth=width,
        initialHeight=height,
        label=title
    )

    control_pointer = omui.MQtUtil.findControl(dock_control)
    control_widget = shiboken2.wrapInstance(int(control_pointer), QtWidgets.QWidget)
    control_widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    widget.setParent(control_widget)

    control_widget.layout().addWidget(widget)

    # Set dock window icon
    dock_window_pointer = omui.MQtUtil.findWindow(control_name)
    if not dock_window_pointer:
        return
    dock_window_widget = shiboken2.wrapInstance(int(dock_window_pointer), QtWidgets.QWidget)
    dock_window_widget.setWindowIcon(widget.windowIcon())
