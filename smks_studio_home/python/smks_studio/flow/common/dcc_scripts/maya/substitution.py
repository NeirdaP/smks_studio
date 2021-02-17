# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging

from . import utils

try:
    import maya.cmds as cmds
    import maya.mel as mel
except ImportError:
    logging.getLogger("kabaret.smks_studio.maya").warning("Cannot import cmds ! You should use this module in Maya")
    cmds = None
    mel = None


def connect_shapes(src, dst, messager, basename=''):
    import maya.cmds as cmds

    dst_shape = cmds.ls(dst, shapes=True) + (cmds.listRelatives(dst, shapes=True, f=True) or [])
    if dst_shape:
        dst_shape = dst_shape[0]
        src_shapes = cmds.ls(src, shapes=True) + (cmds.listRelatives(src, shapes=True, f=True) or [])
        src_shape = ''
        for shape in src_shapes:
            if shape.rsplit(':', 1)[-1] == dst_shape.rsplit(':', 1)[-1]:
                src_shape = shape
                break
        if not src_shape:
            src_shape = src_shapes[0]
    else:
        return

    dst_msh = cmds.ls([dst]+cmds.listRelatives(dst, parent=True), transforms=True, l=True)
    if dst_msh:
        dst_msh = dst_msh[0]
        src_msh = cmds.ls([src]+cmds.listRelatives(src, parent=True), transforms=True, l=True)
        if src_msh:
            src_msh = src_msh[0]
            messager('Connect %r to %r' % (dst.rsplit('|', 1)[-1], src.rsplit('|', 1)[-1]))
            if basename:
                name = "%s_%s" % (basename, src.rsplit(':', 1)[-1])
            else:
                name = src.rsplit(':', 1)[-1]
            blendshapes = []
            try:
                blendshapes = cmds.blendShape(src_shape, dst_shape, name=name,
                                              automatic=True, tc=0, origin='world', en=1)
            except RuntimeError:
                try:
                    cmds.select(src_msh)
                    cmds.select(dst_msh, add=True)
                    blendshapes = cmds.blendShape(name=name, automatic=True, tc=0, origin='world', en=1)
                except RuntimeError:
                    import traceback
                    messager("Cannot Connect %r to %r" % (dst, src))
                    messager("Error: %s" % traceback.format_exc())

            if blendshapes:
                cmds.setAttr(blendshapes[0] + '.weight[0]', 1)
                messager("Shape Connected: %s" % blendshapes[0])


def replace_object(original, new, originals, blend_with_existing, merge_hierarchy,
                   messager, connections_basename=""):
    import maya.cmds  # @UnresolvedImport

    messager("Replace %r by %r" % (original, new))

    if maya.cmds.listRelatives(new, shapes=True):
        if blend_with_existing:
            connect_shapes(original, new, messager, connections_basename)
    else:
        utils.copy_attrs(original, new, messager)

    original_parent = utils.get_shape_parent(original)
    if original_parent:
        new_parent = utils.get_shape_parent(new)
        if new_parent:
            new_basename = new_parent.rsplit(':', 1)[-1].rsplit('|', 1)[-1]
            original_basename = original_parent.rsplit(':', 1)[-1].rsplit('|', 1)[-1]
            if new_basename == original_basename:
                if merge_hierarchy:
                    try:
                        messager("Parenting %r to %r" % (new, original_parent))
                        maya.cmds.parent(new, original_parent)
                    except:
                        replace_object(original_parent, new_parent, originals,
                                       blend_with_existing, merge_hierarchy, messager, connections_basename)
                    else:
                        utils.clean_unsed_transforms([new_parent])
                else:
                    replace_object(original_parent, new_parent, originals,
                                   blend_with_existing, merge_hierarchy, messager, connections_basename)

    originals.add(maya.cmds.ls(original)[0])


def replace_namespace(dag_path, original_namespace, new_namespace):
    if not new_namespace or new_namespace == ':':
        new_namespace = ''
    else:
        new_namespace = new_namespace + ':'

    names = []
    for name in dag_path.split('|'):
        if not name:
            continue
        if ':' in name:
            prefix, name = name.rsplit(':', 1)
        else:
            prefix = ''
        if original_namespace in prefix:
            prefix = new_namespace
        names.append('%s%s' % (prefix, name))
    return '|'.join(names)


def find_matching_objects(dag_path, original_namespace, target_namespace, handle_lo_to_hi=False):
    import maya.cmds  # @UnresolvedImport

    targets = []

    try:
        if maya.cmds.listRelatives(dag_path, shapes=True):
            dag_path = dag_path.rsplit('|', 1)[-1]
    except ValueError:
        return
    for prefix in ('', ':', '*:'):
        if handle_lo_to_hi and '_hi_' in dag_path:
            targets.append(prefix + replace_namespace(dag_path.replace('_hi_', '_lo_'), original_namespace,
                                             target_namespace))
        targets.append(prefix + replace_namespace(dag_path, original_namespace, target_namespace))
    _targets = maya.cmds.ls(targets)
    targets = []
    dag_namespace = dag_path.split(':', 1)[0]
    for target in _targets:
        if target.split(':', 1)[0] != dag_namespace:
            targets.append(target)
    return targets


def process_replacement(to_replace_namespace, replacer_namespace,
                        delete_existing, visited, blend_with_existing, merge_hierarchy, messager=None,
                        connections_basename='', handle_lo_to_hi=False):
    messager = messager or utils.print_message

    replacer_list = utils.list_objects_in_namespace(replacer_namespace, messager)
    replacer_list = list(utils.get_shapes(replacer_list, messager))
    replacer_list = replacer_list + (cmds.listRelatives(replacer_list, parent=True, path=True) or [])

    messager("Replacing objets:\n-%s" % '\n-'.join(replacer_list))
    originals = set()
    unmatch = []
    for replacer in replacer_list:
        objects = find_matching_objects(replacer,
                                        replacer_namespace, to_replace_namespace, handle_lo_to_hi)
        to_replace = None
        for object in objects:
            if object not in visited and object != replacer:
                to_replace = object
                break
        if not to_replace:
            unmatch.append((replacer, to_replace_namespace))
            continue
        visited.add(to_replace)
        replace_object(to_replace, replacer, originals, blend_with_existing, merge_hierarchy,
                       messager, connections_basename)
        if delete_existing:
            cmds.delete(to_replace)
        else:
            cmds.hide(to_replace)
    if unmatch:
        messager("Warning: Cannot find corresponding object:\n-%s" %
                 "\n-".join("%r in namespace %r" % (replacer, to_replace_namespace)
                            for (replacer, to_replace_namespace) in unmatch))


def process_replacement_by_attr(to_replace_namespace, replacer_namespace,
                                delete_existing, visited, blend_with_existing, merge_hierarchy,
                                connections_basename='', handle_lo_to_hi=False, messager=None):
    messager = messager or utils.print_message

    replacer_list = utils.list_objects_in_namespace(replacer_namespace, messager)
    shapes = list(utils.get_shapes(replacer_list, messager))
    replacer_list = (cmds.listRelatives(shapes, parent=True, path=True) or [])
    unmatch = list()

    messager("Replacing objets:\n-%s" % '\n-'.join(replacer_list))
    to_remove = []
    for replacer in replacer_list:
        objects = find_matching_objects(replacer, replacer_namespace, '', handle_lo_to_hi)
        if not objects:
            continue

        to_replace = None
        smks_attribute = to_replace_namespace
        if not smks_attribute:
            smks_attribute = utils.get_smks_attribute(replacer)
            if not smks_attribute:
                continue

        for object in objects:
            if object not in visited and object != replacer:
                if utils.check_smks_attribute(object, smks_attribute):
                    to_replace = object
                    break
        if not to_replace:
            unmatch.append((replacer, to_replace_namespace))
            continue
        visited.add(to_replace)
        replace_object(to_replace, replacer, visited, blend_with_existing, merge_hierarchy,
                       messager, connections_basename)
        to_remove.append(to_replace)

    if delete_existing:
        cmds.delete(to_remove)
    else:
        cmds.hide(to_remove)
    if unmatch:
        messager("Warning: Cannot find corresponding object:\n-%s" %
                 "\n-".join("%s in namespace %s" % (replacer, to_replace_namespace)
                            for (replacer, to_replace_namespace) in unmatch))
