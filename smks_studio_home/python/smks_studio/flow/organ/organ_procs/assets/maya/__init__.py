"""
This module contains some wrapper of maya cmds function
"""

from __future__ import absolute_import  # this modules name "maya" clashes w/ "maya.cmds" from mayapy...

import contextlib
import os
import logging

from six import text_type as unicode

try:
    import maya.cmds as cmds
    import maya.mel as maya_mel
except ImportError:
    cmds = None
    maya_mel = None


def alembic_progress(percent_progress):
    print(percent_progress)


_ALEMBIC_PROGRESS = alembic_progress


_to_unit = {
    15: 'game', 24: 'film', 25: 'pal',
    30: 'ntsc', 48: 'show', 50: 'palf',
    60: 'ntscf',
}
_to_rate = dict([(value, key) for key, value in _to_unit.items()])


def is_mayapy(messager):
    if not cmds:
        import traceback
        trace_msg = traceback.format_exc()
        messager('This is not mayapy!!! (see the trace below to find out why maya.cmds is not available)')
        messager(trace_msg)
        return False
    return True


def get_maya_time_unit(frame_rate):
    return _to_unit.get(frame_rate, '%sfps' % frame_rate)


def get_maya_frame_rate(time_unit):
    time_unit = time_unit.strip()
    if 'fps' in time_unit:
        return int(time_unit.replace('fps', ''))
    return _to_rate[time_unit]


def apply_maya_settings(settings, messager):
    '''
---------------------
---------------------
FETCHED MAYA SETTINGS
  padding=4
  pixel_aspect_ratio=1.0
  height=1080
  frame_rate=25
  start=-1 # do not set range start
  end=-1 # do not set range end
  width=1920
  maya_project_path=<str>
  user_away_path=<str>
---------------------
---------------------
    '''
    import maya.cmds  # @UnresolvedImport outside maya
    import maya.mel

    frame_rate = settings.get('frame_rate') or 25

    def set_frame_rate(rate):
        units = get_maya_time_unit(rate)
        maya.cmds.currentUnit(time=units)
        maya.cmds.optionVar(stringValue=('workingUnitTimeDefault', units))

    set_frame_rate(frame_rate)

    w = settings.get('width', 10)
    h = settings.get('height', 10)
    if w != -1:
        maya.cmds.setAttr("defaultResolution.width", w)
    if h != -1:
        maya.cmds.setAttr("defaultResolution.height", h)

    padding = settings.get('padding', 4)
    maya.cmds.setAttr("defaultRenderGlobals.extensionPadding", padding)

    calculated_dar = w / (h * 1.0)
    maya.cmds.setAttr("defaultResolution.deviceAspectRatio", calculated_dar)

    par = settings.get('pixel_aspect_ratio', 1.0)
    maya.cmds.setAttr("defaultResolution.pixelAspect", par)

    start = settings.get('start', -1)
    if start >= 0:
        maya.cmds.playbackOptions(min=start)
    end = settings.get('end', -1)
    if end >= 0:
        maya.cmds.playbackOptions(max=end)

    proj_path = settings.get('maya_project_path')
    if proj_path is None:
        messager('   Warning: Maya Project Path not found in settings.')
    else:
        try:
            os.makedirs(proj_path)
        except OSError:
            pass
        maya.mel.eval('setProject("%s")' % proj_path)

    color_config = settings.get("ocio_config_file")
    if color_config and os.path.exists(color_config):
        rendering_space = settings.get("rendering_color_space")
        color_config = color_config.replace("\\", "/")
        messager('Applying color space %r' % rendering_space)
        maya.cmds.colorManagementPrefs(e=True, configFilePath=color_config)
        maya.cmds.colorManagementPrefs(e=True, cmEnabled=True)
        maya.cmds.colorManagementPrefs(e=True, cmConfigFileEnabled=True)
        maya.cmds.colorManagementPrefs(e=True, ocioRulesEnabled=True)

        monitor_space = settings.get("monitor_color_space")
        if not monitor_space.endswith("(ACES)"):
            monitor_space = monitor_space + " (ACES)"
        maya.cmds.colorManagementPrefs(e=True, viewTransformName=monitor_space)
        maya.cmds.colorManagementPrefs(e=True, renderingSpaceName=rendering_space)
        maya.cmds.colorManagementFileRules('Default', edit=True, colorSpace='Utility - sRGB - Texture')

    user_away_path = settings.get('user_away_path')
    if user_away_path is None:
        messager('   Warning: User Away Path not found in settings.')
    else:
        try:
            os.makedirs(proj_path)
        except OSError:
            pass


def apply_vray_settings(settings, messager):
    '''
---------------------
---------------------
FETCHED MAYA SETTINGS
  height=1080
  width=1920
---------------------
---------------------
    '''

    import maya.cmds as cmds

    w = settings.get('width', -1)
    h = settings.get('height', -1)

    if w != -1:
        cmds.setAttr("vraySettings.width", w)
    if h != -1:
        cmds.setAttr("vraySettings.height", h)

    calculated_dar = w / (h * 1.0)
    cmds.setAttr("vraySettings.aspectRatio", calculated_dar)
    cmds.setAttr('vraySettings.imageFormatStr', 'exr', type="string")
    if 'aces' in settings.get('rendering_color_space', '').lower():
        cmds.setAttr("vraySettings.rgbColorSpace", 2)


def open_new_scene(scene_path, maya_settings, messager):
    messager('Opening Empty Scene for %r' % (scene_path,))

    import maya.cmds as cmds  # @UnresolvedImport

    try:
        os.makedirs(os.path.dirname(scene_path))
    except OSError:
        pass

    cmds.file(newFile=True, force=True)
    cmds.file(rename=scene_path)

    apply_maya_settings(maya_settings, messager)


def open_scene(scene_path, maya_settings, messager):
    '''
    Opens the scene and apply settings (unless maya_settings is None)
    '''
    messager('Opening Scene %r' % (scene_path,))

    import maya.cmds  # @UnresolvedImport

    try:
        if os.path.realpath(maya.cmds.file(sn=True, q=True)) != os.path.realpath(scene_path):
            maya.cmds.file(scene_path, open=True, force=True)
            messager('Current Scene: %r' % maya.cmds.file(sn=True, q=True))
        else:
            messager('Current Scene is already %r' % scene_path)
    except Exception:
        import traceback
        messager(traceback.format_exc())
    maya.cmds.file(rename=scene_path)
    if maya_settings is not None:
        apply_maya_settings(maya_settings, messager)


def close_current_scene(messager):
    '''
    Close the current scene and set an empty scene
    '''
    import maya.cmds  # @UnresolvedImport

    scene_path = maya.cmds.file(sn=True, q=True)

    messager('Closing Scene %r' % (scene_path,))

    maya.cmds.file(force=True, new=True)


def rename_current_scene(scene_path, messager):
    messager('Rename scene into %r' % (scene_path,))

    import os
    import maya.cmds  # @UnresolvedImport

    try:
        os.makedirs(os.path.dirname(scene_path))
    except:
        pass
    maya.cmds.file(rename=scene_path)


def save_scene_as(scene_path, messager):
    import maya.cmds  # @UnresolvedImport

    if os.path.abspath(scene_path) != os.path.abspath(maya.cmds.file(q=True, sn=True)):
        maya.cmds.file(rename=scene_path)
    save_scene(messager)


def export_scene_into(scene_path, messager):
    import maya.cmds  # @UnresolvedImport

    maya.cmds.file(rename=scene_path)
    save_scene(messager)


def save_scene(messager):
    import maya.cmds  # @UnresolvedImport

    file_path = maya.cmds.file(q=True, sn=True)
    messager('Saving scene %r' % file_path)

    try:
        if file_path.endswith('.ma'):
            maya.cmds.file(save=True, force=True, type="mayaAscii")
        else:
            maya.cmds.file(save=True, force=True, type="mayaBinary")
    except:
        maya.cmds.file(save=True, force=True)


def export(objects, destination_scene, messager, namespace='', keep_reference=False):
    import maya.cmds as cmds  # @UnresolvedImport

    messager('Export %r to %s' % (objects, destination_scene))

    select(cmds.ls(objects, assemblies=True) + cmds.ls(objects, leaf=True))

    if namespace:
        return cmds.file(destination_scene, force=True, exportSelected=True,
                              relativeNamespace=namespace, shader=True, constraints=False,
                              constructionHistory=False, preserveReferences=keep_reference, type="mayaAscii")
    else:
        return cmds.file(destination_scene, force=True, exportSelected=True,
                              shader=True, constraints=False,
                              constructionHistory=False, preserveReferences=keep_reference, type="mayaAscii")


def assert_selection_set_exists(selection_set_name, messager):
    messager('Ensuring the selection set %r exists' % (selection_set_name,))

    import maya.cmds  # @UnresolvedImport

    try:
        maya.cmds.select(selection_set_name)
        selection = maya.cmds.sets(selection_set_name, q=True)
        if not selection:
            raise Exception('There is no element in %r' % selection_set_name)
    except ValueError:
        raise Exception('Could not select the %r selection set.' % (selection_set_name,))


def get_selection_set_shapes(selection_set_patterns, skip_layout, messager):
    messager('Getting Selection Sets content: %r' % (selection_set_patterns,))

    import maya.cmds  # @UnresolvedImport
    from . import roots

    allowed = lambda l: l
    if skip_layout:
        is_layout = lambda path: maya.cmds.ls(path, long=True)[0].startswith(roots.LAYOUT)
        allowed = lambda l: [i for i in l if not is_layout(i)]

    all_export = set()
    for selection_set_pattern in selection_set_patterns:
        messager(' pattern %r' % (selection_set_pattern,))
        for selection_set_name in maya.cmds.ls(selection_set_pattern, sets=True):
            objects = maya.cmds.sets(selection_set_name, q=True) or []
            to_export = maya.cmds.listRelatives(objects, allDescendents=True, path=True) or []
            to_export = maya.cmds.ls(objects + to_export, shapes=True, transforms=True) or []
            to_export = allowed(to_export)
            messager('  set %r: %r shape(s).' % (selection_set_name, len(to_export)))
            all_export.update(to_export)

    return list(all_export)


def get_selection_shapes(messager=None):
    import maya.cmds

    objects = maya.cmds.ls(selection=True)
    objects = objects + (maya.cmds.listRelatives(objects, allDescendents=True, path=True) or [])
    to_export = maya.cmds.ls(selection=True, transforms=True, shapes=True) + (maya.cmds.ls(objects, shapes=True) or [])
    if messager:
        messager('  get %r shape(s).' % (len(to_export)))
    return to_export


def get_shapes(objects, messager=None):
    import maya.cmds  # @UnresolvedImport
    from . import roots

    objects = objects + (maya.cmds.listRelatives(objects, allDescendents=True, path=True) or [])
    to_export = set(maya.cmds.ls(objects, shapes=True, geometry=True) or [])
    if messager:
        messager('  get %r shape(s).' % (len(to_export)))
    return to_export


def get_shapes_to_export(objects, messager, selection_set_patterns=[]):
    import maya.cmds  # @UnresolvedImport
    from . import roots

    objects = objects + (maya.cmds.listRelatives(objects, allDescendents=True, path=True) or [])
    if not selection_set_patterns:
        to_export = maya.cmds.ls(objects, shapes=True, transforms=True) or []
        messager('  get %r shape(s).' % (len(to_export)))
        return to_export

    all_export = set()

    for selection_set_pattern in selection_set_patterns:
        messager(' pattern %r' % (selection_set_pattern,))
        for selection_set_name in maya.cmds.ls(selection_set_pattern, sets=True):
            maya.cmds.select(objects, replace=True)
            set_objects = maya.cmds.sets(selection_set_name, q=True) or []
            to_export = maya.cmds.listRelatives(set_objects, allDescendents=True, path=True) or []
            to_export = maya.cmds.ls(to_export, selection=True, shapes=True, transforms=True) or []
            messager('  set %r: %r shape(s).' % (selection_set_name, len(to_export)))
            all_export.update(to_export)

    return list(all_export)


def list_set_content(set_name):
    import maya.cmds  # @UnresolvedImport

    sets = maya.cmds.ls(set_name, sets=True)
    if not sets:
        return []
    try:
        content = maya.cmds.sets(sets, q=True)
    except ValueError:
        return []
    if content:
        return content + (maya.cmds.listRelatives(content, allDescendents=True, f=True) or [])
    return []


def ensure_group_exists(group_path, messager):
    messager('Ensuring Group exists: %r' % group_path)

    import maya.cmds  # @UnresolvedImport
    from . import ent
    from . import namespace

    group = ent.Ent(group_path)

    if not group.exists():
        root = group[1]  # first one is '' (the world)
        if not root.exists():
            maya.cmds.group(name=root, world=True, empty=True)
        parent = root
        path = parent
        for name in group[2:]:
            path = parent | name
            if not path.exists():
                maya.cmds.group(name=path[-1], parent=parent, empty=True)
            parent = path
        while path:
            for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz'):
                maya.cmds.setAttr(path + '.' + attr, lock=True)
            path = path.parent()


def get_range(messager):
    messager('Gettings Playback and Animation Range')

    import maya.cmds  # @UnresolvedImport

    first = maya.cmds.playbackOptions(q=True, min=True)
    last = maya.cmds.playbackOptions(q=True, max=True)

    return first, last


def set_range(first, last, messager):
    messager('Updating Playback and Animation Range to %s->%s' % (first, last))

    import maya.cmds  # @UnresolvedImport

    maya.cmds.playbackOptions(min=first, ast=first, max=last, aet=last)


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


def show(objects):
    import maya.cmds  # @UnresolvedImport

    maya.cmds.showHidden(objects)


def create_additional_bksn(messager):
    messager('Ensuring the ADDITIONAL_BKSN set exists.')

    try:
        assert_selection_set_exists('ADDITIONAL_BKSN', messager)
    except:

        import maya.cmds  # @UnresolvedImport
        maya.cmds.sets(name='ADDITIONAL_BKSN')


def create_set(name, messager):
    messager('Ensuring the %r set exists.' % name)
    try:
        assert_selection_set_exists(name, messager)
    except:
        import maya.cmds  # @UnresolvedImport
        maya.cmds.sets(name=name)


def add_objects_to_set(objects, set_name, messager):
    import maya.cmds  # @UnresolvedImport
    maya.cmds.select(objects)
    add_selection_to_set(set_name, messager)


def add_selection_to_set(name, messager):
    import maya.cmds  # @UnresolvedImport

    selected = maya.cmds.ls(sl=True) or []
    messager('Populate %r set with %r.' % (name, selected))
    try:
        assert_selection_set_exists(name, messager)
        maya.cmds.sets(selected, addElement=name)
    except:
        maya.cmds.sets(name=name)


def remove_selection_from_set(name, messager):
    import maya.cmds  # @UnresolvedImport

    messager('Ensuring the %r set exists.' % name)
    try:
        selected = maya.cmds.ls(sl=True) or []
        assert_selection_set_exists(name, messager)
        maya.cmds.sets(selected, remove=name)
    except:
        maya.cmds.sets(name=name)


def add_reference(scene_path, namespace, messager):
    messager('Adding Reference to (%s:)%s' % (namespace, scene_path,))

    import maya.cmds  # @UnresolvedImport

    file_type = "mayaAscii"
    if scene_path.endswith('.abc'):
        file_type = "Alembic"

    new_nodes = maya.cmds.file(
        scene_path,
        reference=True,
        type=file_type,
        namespace=namespace,
        returnNewNodes=True,
    )
    return new_nodes


def unload_reference(ref, messager):
    import maya.cmds  # @UnresolvedImport

    messager('Unloading Reference %s' % ref)
    if os.path.dirname(ref):  # is path
        node = maya.cmds.referenceQuery(ref, referenceNode=True)
        ref_scene_path = ref
    else:  # is namespace
        node = ref
        if not node.endswith('RN'):
            node += 'RN'
        try:
            ref_scene_path = maya.cmds.referenceQuery(node, filename=True)
        except Exception as e:
            messager("ERROR when unloading %r: %r" % (node, e))
            return
    maya.cmds.file(ref_scene_path, unloadReference=node)


def ensure_reference(ref_scene_path, namespace, messager):
    messager('Ensuring Reference to (%s:)%s' % (namespace, ref_scene_path,))

    import maya.cmds  # @UnresolvedImport
    try:
        maya.cmds.file(ref_scene_path, selectAll=True)
    except RuntimeError:
        return add_reference(ref_scene_path, namespace, messager)
    else:
        nodes = maya.cmds.ls(sl=True)
        node = maya.cmds.referenceQuery(ref_scene_path, referenceNode=True)
        maya.cmds.file(ref_scene_path, loadReference=node)
        return nodes


def reload_reference(ref_scene_path, namespace, messager):
    messager('Reloading Reference to (%s:)%s' % (namespace, ref_scene_path))

    import maya.cmds  # @UnresolvedImport
    try:
        maya.cmds.file(ref_scene_path, selectAll=True)
    except RuntimeError:
        messager("Cannot find %s, going to add it !" % ref_scene_path)
        return add_reference(ref_scene_path, namespace, messager)
    else:
        node = maya.cmds.referenceQuery(ref_scene_path, referenceNode=True)
        maya.cmds.file(ref_scene_path, unloadReference=node)
        maya.cmds.file(ref_scene_path, loadReference=node)
        return maya.cmds.file(ref_scene_path, selectAll=True)


def reference_path(ref):
    import maya.cmds
    node = ref
    if not node.endswith('RN'):
        node += 'RN'
    return maya.cmds.referenceQuery(node, filename=True)


def import_file(scene_path, namespace, messager, preserve_references=False):
    import maya.cmds  # @UnresolvedImport

    file_type = "mayaAscii"
    if scene_path.endswith('.abc'):
        file_type = "Alembic"

    messager('Importing File (%s:)%s as %s' % (namespace, scene_path, file_type))
    if not os.path.isfile(scene_path):
        raise RuntimeError("%s (%s) is not a valid file to import" % (scene_path, file_type))

    if namespace:
        new_nodes = maya.cmds.file(
            scene_path,
            i=True,
            type=file_type,
            namespace=namespace,
            returnNewNodes=True,
            preserveReferences=preserve_references
        )
    else:
        new_nodes = maya.cmds.file(
            scene_path,
            i=True,
            type=file_type,
            returnNewNodes=True,
            preserveReferences=preserve_references
        )
    return new_nodes


def filter_scene(to_keep, messager):
    import maya.cmds  # @UnresolvedImport

    maya_object_to_keep = set()
    for object in to_keep:
        try:
            matching_objects = maya.cmds.ls('::' + object.rsplit(':', 1)[-1])
        except:
            pass
        else:
            if not matching_objects:
                continue
            for match in maya.cmds.ls(matching_objects, long=True):
                object_path = ''
                for path_part in match.split('|')[1:]:  # getting all parents
                    object_path += '|' + path_part
                    maya_object_to_keep.add(object_path)

    messager("To keep: %r" % maya_object_to_keep)
    for object in maya.cmds.ls(transforms=True, geometry=True, long=True):
        if object not in maya_object_to_keep:
            try:
                # maya.cmds.hide(object)
                messager("Delete %r" % object)
                maya.cmds.delete(object)
            except ValueError:
                pass  # Already deleted


def add_alembic_reference(ref_scene_path, namespace, messager):
    messager('Adding Reference to Alembic (%s:)%s' % (namespace, ref_scene_path,))

    import maya.cmds  # @UnresolvedImport

    new_nodes = maya.cmds.file(
        ref_scene_path,
        reference=True,
        type="Alembic",
        namespace=namespace,
        returnNewNodes=True,
    )
    return new_nodes


def reap_references(messager):
    messager('Reaping scene')

    import maya.cmds  # @UnresolvedImport

    messager('Importing all references.')
    ref_paths = maya.cmds.file(query=True, reference=True)
    visited = set()
    while ref_paths:
        for path in ref_paths:
            messager("Import file %s" % path)
            visited.add(path)
            try:
                namespace = maya.cmds.referenceQuery(path, namespace=True)
            except RuntimeError:
                pass
            else:
                maya.cmds.file(path, importReference=True)
                if namespace:
                    maya.cmds.namespace(mergeNamespaceWithRoot=True, removeNamespace=namespace[1:])

        paths = maya.cmds.file(query=True, reference=True)
        if paths:
            ref_paths = [path for path in paths if path not in visited]
        else:
            break

    messager('Reaping for Anim Done.')


def unlock_all(messager):
    import maya.cmds  # @UnresolvedImport

    messager("Unlock all nodes")
    maya.cmds.lockNode(maya.cmds.ls('*'), lock=False)


def bake_static_cache(bksn_static_set_name, bksn_set_name, static_cache, messager):
    '''
    This bakes the static part of an asset to lighten up the shot bake.
    /!\ Returns True if there some shapes were found to bake.
    '''
    import maya.cmds  # @UnresolvedImport

    _ensure_alembic_loaded(messager)

    start, end, step = 1, 1, 1

    static_shapes = get_shapes(list_set_content(bksn_static_set_name), messager)
    bake_shapes = get_shapes(list_set_content(bksn_set_name), messager)

    shapes = list(static_shapes - bake_shapes)

    if shapes:
        messager('Using %i shapes' % len(shapes))
    else:
        raise RuntimeError('No shape candidat for static bake. Cancel...')

    messager('Generating Static Cache %r (@ Frame 1)' % (static_cache,))
    jobArgs = [
        '-file %s' % static_cache,
        '-frameRange %i %i -step %f' % (start, end, step),
        '-selection',
        '-writeVisibility',
        '-uv',
        '-attr vrayUserAttributes',
        '-attrPrefix smks_',
    ]

    maya.cmds.select(shapes, replace=True)

    maya.cmds.AbcExport(jobArg=' '.join(jobArgs), verbose=False, file=static_cache)

    messager('Static Bake done in %s' % (static_cache,))


def set_smks_attribute(nodes, ref_namespace, messager):
    import maya.cmds  # @UnresolvedImport
    messager("Set attribute smks_asset_namespace: %r on %d nodes" % (ref_namespace, len(nodes)))

    for node in (maya.cmds.ls(nodes, transforms=True, geometry=True)):
        if not maya.cmds.attributeQuery('smks_asset_namespace', node=node, exists=True):
            maya.cmds.addAttr(node, ln='smks_asset_namespace', dt="string")
            maya.cmds.setAttr(node + '.smks_asset_namespace', e=True, channelBox=True)
        maya.cmds.setAttr(node + '.smks_asset_namespace', ref_namespace, type="string")


def _add_asset_to_anim(
        bank, asset_type, asset_name, ref_index, ref_namespace, for_anim_scene,
        skip_if_namespace_exists, messager, namespaced_group=False
):
    messager('Adding asset for anim: %r' % (for_anim_scene,))
    messager('Bank: %r' % (bank,))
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
    group = ROOT | bank | asset_type | asset_name | 'id' + str(ref_index)
    if namespaced_group:
        namespaced_group = ref_namespace
    else:
        namespaced_group = ''

    if not os.path.exists(for_anim_scene):
        raise ValueError("The For Anim scene does not exist on disk: %s" % (for_anim_scene,))

    if namespace.exists(ref_namespace):
        messager('=> Skipped, (namespace %r already exists)' % (ref_namespace,))
        new_nodes = list_objects_in_namespace(ref_namespace, messager)
    else:
        with namespace.context(':'):
            new_nodes = maya.cmds.file(
                for_anim_scene,
                reference=True,
                type="mayaAscii",
                namespace=ref_namespace,
                returnNewNodes=True,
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


def ensure_is_casted(bank, asset_type, asset_name, ref_index,
                     ref_namespace, for_anim_scene, messager, namespaced_group=False):
    '''
    ref_index must be an integer
    ref_namespace must be the complete namespace "<asset_name>_id<ref_index>"
    '''
    return _add_asset_to_anim(
        bank, asset_type, asset_name, ref_index,
        ref_namespace, for_anim_scene,
        skip_if_namespace_exists=True,
        messager=messager, namespaced_group=namespaced_group
    )


def create_cfx_export_sets(asset_namespaces, messager):
    '''
    Creates a set CFX_EXPORT_* for each given namespace (<asset>_id<i>)
    if it does not exists yet in the current scene.
    Fills it with the group named like the namespace.
    
    (those sets will later be bake in shape attributes in order for the CFX cook to remove all
    shape not used by this (asset namespaced) cook.
    '''
    messager('Fetching Bake range from playbackOptions.')

    import maya.cmds  # @UnresolvedImport

    for namespace in asset_namespaces:
        set_name = 'CFX_EXPORT_' + namespace
        try:
            assert_selection_set_exists(set_name, messager)
        except:
            object = maya.cmds.referenceQuery("%sRN" % namespace, nodes=True)[0]
            messager('Creating set %r for %s' % (set_name, object))
            maya.cmds.select(maya.cmds.ls(object, transforms=True), add=True)
            maya.cmds.sets(name=set_name)
        else:
            messager('Set %r already exists, skipping...' % (set_name,))


def store_smks_attributes(attributes_per_namespace, messager):
    import maya.cmds

    messager('Register Namespaces:')
    namespaces = maya.cmds.namespaceInfo(listOnlyNamespaces=True)
    for namespace in namespaces:
        objects = list_objects_in_namespace(namespace, messager)
        messager(" - Namespace %s: %d objects" % (namespace, len(objects)))
        if objects:
            attributes = attributes_per_namespace.get(namespace) or dict()
            asset_name = attributes.get("ASSETNAME", namespace.rsplit('_id', 1)[0])
            set_smks_attribute(objects, asset_name, messager)
            set_vray_selection_attributes(objects, asset_name, attributes, messager)


def bake_sets_to_shape_transforms(set_names, values_to_store, attr_name, messager):
    messager('Baking set content to shape transforms: %r' % (set_names,))

    import maya.cmds  # @UnresolvedImport

    POLYGON = 12
    tr_to_values = {}
    to_bake = []
    for set_name, value_to_store in zip(set_names, values_to_store):
        messager(' -> %s' % (set_name,))
        try:
            assert_selection_set_exists(set_name, messager)
        except:
            messager('  !!! Set %r not found, skipped !!!' % (set_name,))
            continue
        geometries = get_shapes_to_export(maya.cmds.sets(set_name, q=True), messager)
        transforms = maya.cmds.listRelatives(geometries, p=True, path=True, f=True)
        for tr in transforms or []:
            try:
                values = tr_to_values[tr]
            except KeyError:
                values = set()
                tr_to_values[tr] = values
            values.add(str(value_to_store))
        to_bake += geometries

    for tr, values in tr_to_values.items():
        if not maya.cmds.attributeQuery(attr_name, node=tr, exists=True):
            maya.cmds.addAttr(tr, ln=attr_name, dt="string")
            maya.cmds.setAttr(tr + '.' + attr_name, e=True, channelBox=True)
        maya.cmds.setAttr(tr + '.' + attr_name, repr(sorted(values)), type="string")
    return to_bake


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


def bake_progress(start_frame, current_frame, nb_frames):
    print('Bake progress: %.2f%%' % (((current_frame - start_frame) * 100) / nb_frames * 1.0,))


def _ensure_alembic_loaded(messager):
    messager('Ensuring Alembic plugins are loaded.')

    import maya.cmds  # @UnresolvedImport

    if (
            not maya.cmds.pluginInfo('AbcExport', loaded=True, q=True)
            or
            not maya.cmds.pluginInfo('AbcImport', loaded=True, q=True)
    ):
        messager('  -> Loading them...')
        maya.cmds.loadPlugin('AbcExport')
        maya.cmds.loadPlugin('AbcImport')
    else:
        messager('  -> Already loaded.')
        return


def _ensure_vray_loaded(messager):
    messager('Ensuring VRAY plugins is loaded.')

    import maya.cmds  # @UnresolvedImport

    if not maya.cmds.pluginInfo('vrayformaya', loaded=True, q=True):
        messager('  -> Loading VRAY...')
        maya.cmds.loadPlugin('vrayformaya')
    else:
        messager('  -> Already loaded.')


def ensure_yeti_loaded(messager):
    messager('Ensuring Yeti plugins is loaded.')

    import maya.cmds  # @UnresolvedImport

    if not maya.cmds.pluginInfo('pgYetiMaya', loaded=True, q=True):
        messager('  -> Loading Yeti...')
        maya.cmds.loadPlugin('pgYetiMaya')
        maya.cmds.pluginInfo("pgYetiMaya", edit=True, autoload=True)
    else:
        messager('  -> Already loaded.')


def bake(alembic_path, to_bake_set_patterns, start, end, with_cams, messager, samples=1, progress_visitor=None):
    messager('Baking Scene.')

    import maya.cmds  # @UnresolvedImport

    alembic_path = alembic_path.replace('//', '/')
    if (end-start) <= 0:
        start, end, step, nb_frames = get_bake_range(messager)
    shapes = get_selection_set_shapes(to_bake_set_patterns, skip_layout=True, messager=messager)
    if not shapes:
        raise RuntimeError("There is nothing to export ! Please populate %r" % to_bake_set_patterns)
    export_alembic_cache(alembic_path, shapes, messager, progress_visitor=progress_visitor,
                         with_cams=with_cams, start=start, end=end, samples=samples)


def set_vray_selection_attributes(nodes, asset_name, attributes, messager):

    import maya.cmds  # @UnresolvedImport
    nodes = maya.cmds.ls(nodes, transforms=True)
    messager('Setting Vray Selection Attributes %r' % asset_name)
    setted = 0

    attributes = ';'.join("%s=%s" % (key, value) for key, value in attributes.items())
    for node in nodes:
        if not maya.cmds.listRelatives(node, parent=True):
            continue
        if len(maya.cmds.listRelatives(node, children=True) or []) == 1:
            continue  # set on container

        if not maya.cmds.attributeQuery('vrayUserAttributes', node=node, exists=True):
            try:
                maya.cmds.vray('addAttributesFromGroup', node, "vray_user_attributes", 1)
            except AttributeError:
                maya.cmds.addAttr(node, ln='vrayUserAttributes', dt="string")
            # messager("Set vray attribute on %s: %s" % (node, namespace))
            maya.cmds.setAttr(node + '.vrayUserAttributes',
                              ("%s=sel;" % asset_name) + attributes,
                              type='string')
            setted = setted + 1
    messager('\t%d nodes set' % setted)


def export_alembic_cache(alembic_path, objects, messager, progress_visitor=None,
                         with_cams=False, start=-1, end=-1, samples=1, selection_set=[]):
    messager('Baking Scene.')

    import maya.cmds  # @UnresolvedImport
    global _ALEMBIC_PROGRESS

    alembic_path = alembic_path.replace('\\', '/')
    alembic_path = alembic_path.replace('//', '/')

    _ensure_alembic_loaded(messager)

    start, end, step, nb_frames = get_bake_range(messager, start, end)

    messager('Generating Cache %r' % (alembic_path,))
    messager('In range %i -> %i (step %.2f)' % (start, end, step))

    if progress_visitor:
        _ALEMBIC_PROGRESS = progress_visitor
    else:
        _ALEMBIC_PROGRESS = alembic_progress
    cb_script = "%s._ALEMBIC_PROGRESS((#FRAME#-%d)*100/%d*1.0)" % (__name__,
                                                                        start, nb_frames)
    jobArgs = [
        '-frameRange %i %i -step %f' % (start, end, step)
    ]

    if step != samples:
        jobArgs.append('-frameRelativeSample -%s -frameRelativeSample 0 -frameRelativeSample %s' % (samples, samples))

    jobArgs += [
        '-pythonPerFrameCallback %s' % (cb_script,),
        '-selection',
        '-writeVisibility',
        '-uv',
        '-attr vrayUserAttributes',
        '-attrPrefix smks_',
    ]

    if not objects:
        objects = maya.cmds.ls(selection=True, long=True)

    objects = get_shapes_to_export(objects, messager, selection_set)

    if not objects:
        return RuntimeError("There is no bakable objects")

    maya.cmds.select(objects, replace=True)

    if with_cams:
        cams = [cam for cam in maya.cmds.ls(type='camera')
                if cam.replace('Shape', '') not in ('front', 'persp', 'side', 'top',)]
        maya.cmds.select(cams, add=True)

    try:
        os.makedirs(os.path.dirname(alembic_path))
    except OSError:
        pass

    jobArgs.append('-file %r' % alembic_path)
    args = ' '.join(jobArgs)
    messager("Bake with options: %s" % args)
    messager("Bake of %d objects" % len(maya.cmds.ls(sl=True)))
    maya.cmds.AbcExport(jobArg=args, verbose=False, file=alembic_path)

    messager('Bake done in %s' % (alembic_path,))
    return objects


def import_alembic_cache(cache_path, cache_namespace, root_path, messager):
    cache_path = cache_path.replace('//', '/')
    messager('Importing Alembic Cache: %s' % (cache_path,))
    messager('Using namespace %r' % (cache_namespace,))

    import maya.cmds  # @UnresolvedImport
    from . import ent
    from . import namespace

    _ensure_alembic_loaded(messager)

    if cache_namespace is None:
        display_layer_name = 'Alembic_Cache'

        class NoContext(object):
            def __init__(self, *args, **kwargs):
                super(NoContext, self).__init__()

            def __enter__(self, *args, **kwargs):
                pass

            def __exit__(self, *args, **kwargs):
                pass

        context_generator = NoContext
    else:
        display_layer_name = cache_namespace + '_layer'  # YOU CAN HAVE A LAYER W/ SAME NAME AS A NAMESPACE :/ we need a suffix :'(
        context_generator = namespace.context
        root_path = cache_namespace + (':%s' if root_path else '')

    with context_generator(cache_namespace):
        if not root_path:
            root_path = maya.cmds.group(n=os.path.basename(cache_path).split('.', 1)[0], em=True)
            maya.cmds.AbcImport(cache_path, fitTimeRange=True, setToStartFrame=True, mode='import',
                                reparent=root_path)
        else:
            alembic_node = maya.cmds.AbcImport(cache_path, fitTimeRange=True, setToStartFrame=True, mode='import')
            root_path = '|' + maya.cmds.ls(maya.cmds.listConnections(alembic_node), transforms=True,
                                           l=True)[0][1:].split('|', 1)[0]
    maya.cmds.createDisplayLayer(
        name=display_layer_name, makeCurrent=False
    )
    maya.cmds.editDisplayLayerMembers(
        display_layer_name, root_path, noRecurse=False
    )
    messager("Archive loaded.")
    return root_path


def list_shapes_in_namespace(namespace, messager):
    import maya.cmds  # @UnresolvedImport

    if namespace and namespace != ':':
        # Check the namespace exists:
        namespace_check = maya.cmds.namespaceInfo(namespace, fn=True)
        if not namespace_check:
            # namespace does not exists, no shape in it...
            messager('!!!- WARNING -!!! Could not find namespace %r, no shape listed...' % (namespace,))
            return []

    return maya.cmds.ls(
        maya.cmds.namespaceInfo(namespace, lod=True, dp=True, fn=True),
        type='mesh', l=True
    )


def list_objects_in_namespace(namespace, messager):
    import maya.cmds  # @UnresolvedImport
    try:
        return maya.cmds.ls(
            maya.cmds.namespaceInfo(namespace, lod=True, r=True, dp=True),
            dagObjects=True
        )
    except RuntimeError:
        messager("WARNING: Cannot find %r namespace" % namespace)
    return []


def change_namespace(dag_path, new_namespace):
    if not new_namespace or new_namespace == ':':
        preffix = ''
    else:
        preffix = new_namespace + ':'

    names = [
        preffix + name.split(':', 1)[-1]
        for name in dag_path.split('|')
    ]
    return '|'.join(names)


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


def find_matching_shape(shape_path, namespace, messager):
    namespace = namespace or ':'
    shapes = list_shapes_in_namespace(namespace, messager)
    matching_shape_path = change_namespace(shape_path, namespace).split('|', 2)[-1]
    if matching_shape_path.endswith('Deformed'):
        matching_shape_deformed = matching_shape_path
        matching_shape_path = matching_shape_path[:-8]
    else:
        matching_shape_deformed = matching_shape_path + 'Deformed'

    matches = (matching_shape_path, matching_shape_deformed)
    for shape in shapes:
        shape = shape.split('|', 2)[-1]
        if shape in matches:
            return shape

    return None


def copy_missing_attrs(src, dst, messager):
    messager('Copying missing attributes from %r to %r' % (src, dst))
    messager('Except Maya sucks and cant do that on shape so fuck it...')
    """
    import maya.cmds  # @UnresolvedImport

    src_attrs = set(maya.cmds.listAttr(src))
    dst_attrs = set(maya.cmds.listAttr(dst))
    if src_attrs == dst_attrs:
        return

    missing = src_attrs.difference(dst_attrs)
    maya.cmds.copyAttr(src, dst, values=True, attribute=sorted(missing))
    """
    return


def copy_attrs(src, dst, messager, to_skip=None):
    messager('Copying attributes from %r to %r' % (src.rsplit('|', 1)[-1], dst.rsplit('|', 1)[-1]))

    import maya.cmds  # @UnresolvedImport

    if not to_skip:
        to_skip = {'visibility'}

    src_attrs = [attr for attr in maya.cmds.listAttr(src, write=True) if attr not in to_skip]
    try:
        maya.cmds.copyAttr(src, dst, values=True, attribute=sorted(src_attrs))
    except RuntimeError as e:
        messager(str(e))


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


def add_vray_user_attrs(dag, messager, *attrs_values):
    import maya.cmds  # @UnresolvedImport

    _ensure_vray_loaded(messager)

    if 'vrayUserAttributes' in maya.cmds.listAttr(dag):
        to_set = ';'.join((maya.cmds.getAttr(dag + '.vrayUserAttributes'),) + attrs_values)
    else:
        maya.cmds.vray("addAttributesFromGroup", dag, "vray_user_attributes", 1)
        to_set = ';'.join(attrs_values)
    maya.cmds.setAttr(dag + ".vrayUserAttributes", to_set, type="string")


def get_shape_parent(shape):
    import maya.cmds  # @UnresolvedImport
    result = maya.cmds.listRelatives(shape, parent=True, fullPath=True)
    if result:
        return result[0]
    return ''


def reparent_under_group(parent, group_name, to_move):
    import maya.cmds  # @UnresolvedImport

    group = maya.cmds.group(em=True, n=group_name, p=parent)
    maya.cmds.parent(to_move, group)


def reparent(to_move, parent):
    import maya.cmds  # @UnresolvedImport

    maya.cmds.parent(to_move, parent)


def replace_shapes_with_override_cache(override_cache, namespace, hide_only, root_namespace, messager):
    '''
    Replace shapes in the scene with those coming from the given alembic.
    (delete the ones in namespace ":" and keep those from alembic)
    
    The scene shape attributes are copied to shapes from the override cache.
    
    If hide_only is True, shape are hidden instead of deleted.  
    '''
    messager('Applying %r Override Cache: %r' % (namespace, override_cache))

    import maya.cmds  # @UnresolvedImport

    import_alembic_cache(override_cache, namespace, root_namespace, messager)

    shapes = list_shapes_in_namespace(namespace, messager)
    for override_shape in shapes:
        anim_shape = find_matching_shape(override_shape, None, messager)
        if anim_shape is None:
            messager('!! WARNING !! Could not find shape to override with %r' % (override_shape,))
            continue
        copy_missing_attrs(anim_shape, override_shape, messager)
        add_vray_user_attrs(override_shape, messager, namespace)
        parent = get_shape_parent(anim_shape)
        reparent_under_group(parent, namespace, get_shape_parent(override_shape))
        if hide_only:
            maya.cmds.hide(anim_shape)
        else:
            maya.cmds.delete(anim_shape)


def clean_unsed_transforms(dag_object):
    import maya.cmds  # @UnresolvedImport

    parent = dag_object
    while parent:
        try:
            if maya.cmds.listRelatives(parent, allDescendents=True):
                break
        except ValueError:
            break
        to_delete = parent
        parent = get_shape_parent(parent)
        maya.cmds.delete(to_delete)


def replace_object(original, new, originals, blend_with_existing, merge_hierarchy,
                   messager, connections_basename=""):
    import maya.cmds  # @UnresolvedImport

    messager("Replace %r by %r" % (original, new))

    if maya.cmds.listRelatives(new, shapes=True):
        if blend_with_existing:
            connect_shapes(original, new, messager, connections_basename)
    else:
        copy_attrs(original, new, messager)

    original_parent = get_shape_parent(original)
    if original_parent:
        new_parent = get_shape_parent(new)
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
                        clean_unsed_transforms(new_parent)
                else:
                    replace_object(original_parent, new_parent, originals,
                                   blend_with_existing, merge_hierarchy, messager, connections_basename)

    originals.add(maya.cmds.ls(original)[0])


def process_replacement(to_replace_namespace, replacer_namespace,
                        delete_existing, visited, blend_with_existing, merge_hierarchy, messager,
                        connections_basename='', handle_lo_to_hi=False):
    import maya.cmds as cmds  # @UnresolvedImport

    replacer_list = list_objects_in_namespace(replacer_namespace, messager)
    replacer_list = list(get_shapes(replacer_list, messager))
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


def get_smks_attribute(object, max_level=3):
    import maya.cmds as cmds  # @UnresolvedImport

    i = 0
    parent = object
    smks_namespace = None
    while cmds.ls(parent) and i < max_level:
        try:
            smks_namespace = cmds.getAttr(parent + '.smks_asset_namespace')
        except:
            smks_namespace = None
            parent = cmds.listRelatives(parent, p=True, fullPath=True)
            if parent:
                parent = parent[0]
        else:
            break
        i = i + 1
    return smks_namespace


def check_smks_attribute(object, value):
    return get_smks_attribute(object) == value


def smks_attribute_match(object1, object2):
    return get_smks_attribute(object1) == get_smks_attribute(object2)


def process_replacement_by_attr(to_replace_namespace, replacer_namespace,
                                delete_existing, visited, blend_with_existing, merge_hierarchy, messager,
                                connections_basename='', handle_lo_to_hi=False):
    import maya.cmds as cmds  # @UnresolvedImport

    replacer_list = list_objects_in_namespace(replacer_namespace, messager)
    shapes = list(get_shapes(replacer_list, messager))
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
            smks_attribute = get_smks_attribute(replacer)
            if not smks_attribute:
                continue

        for object in objects:
            if object not in visited and object != replacer:
                if check_smks_attribute(object, smks_attribute):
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


def init_nucleus_initial_states(start, messager):
    import maya.cmds  # @UnresolvedImport

    messager("Init initial nucleus states")
    nucleus = maya.cmds.ls(type='nucleus')
    for n in nucleus:
        maya.cmds.setAttr('%s.startFrame' % (n,), start)


def filter_shape_by_attr(filter_attr_name, filter_attr_values, delete_others, messager):
    action = delete_others and 'Keeping only' or 'Looking for'
    messager('%s shape tranform if attr %s has one of %s)' % (action, filter_attr_name, filter_attr_values,))

    import maya.cmds  # @UnresolvedImport

    matches = []
    unmatches = []
    geometries = maya.cmds.ls(geometry=True)
    transforms = maya.cmds.listRelatives(geometries, p=True, path=True, f=True)
    for transform in transforms:
        tr = transform
        while not maya.cmds.attributeQuery(filter_attr_name, node=tr, exists=True):
            tr = maya.cmds.listRelatives(tr, p=True, f=True)
            if tr:
                tr = tr[0]
            else:
                break
        if not tr:
            unmatches.append(transform)
            continue
        v = maya.cmds.getAttr(tr + '.' + filter_attr_name)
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

        parents = set(maya.cmds.listRelatives(unmatches, parent=True, f=True) or [])
        maya.cmds.delete(unmatches)
        for parent in parents:
            clean_unsed_transforms(parent)

    return matches


def cook_hair(asset_name, asset_id, anim_ns, asset_hair_ns, scalp_set_name, messager):
    USE_WRAP = False
    USE_BLENDSHAPE = True

    messager('Cooking Hair for %s|%s from scalp set (%s:)%s' % (asset_name, asset_id, asset_hair_ns, scalp_set_name,))

    import maya.cmds  # @UnresolvedImport
    import maya.mel

    scalps = maya.cmds.sets(asset_hair_ns + ':' + scalp_set_name, q=True)
    messager('# --- Blendshaping %i scalp(s) on Anim' % (len(scalps),))

    errors = []
    success = []
    asset_parent = '%(anim_ns)s:%(asset_name)s|%(anim_ns)s:id%(asset_id)i' % \
                   dict(anim_ns=anim_ns, asset_name=asset_name, asset_id=asset_id)

    for scalp in scalps:
        messager('\tScalp: %r' % (scalp,))
        if ':' in scalp:
            namespace = scalp.split(':', 1)[0]
            scalp_name = scalp.replace(namespace, anim_ns)
        else:
            namespace = ''
            scalp_name = scalp
        messager('\tLooking for anim source %s' % (scalp_name,))
        candidates = maya.cmds.ls('*' + scalp_name, l=True)
        messager('\t\tfound %i stuff named' % len(candidates))
        candidates = [i for i in candidates if asset_parent in i]
        if not candidates:
            errors.append((scalp, "Could not find hair scalp %s in anim asset %s" % (scalp_name, asset_parent)))
        else:
            anim_source = candidates[0]
            source_short_name = maya.cmds.ls(anim_source)[0]
            messager('\t\t -> using anim source shape: %s' % anim_source)
            if USE_WRAP:
                success.append((scalp, 'Wrapping %s to %s' % (source_short_name, scalp)))
                maya.cmds.select(scalp, anim_source, r=True)
                maya.mel.eval("CreateWrap;")
            elif USE_BLENDSHAPE:
                success.append((scalp, '\tBlendshaping %s to %s' % (source_short_name, scalp)))
                blendshape = maya.cmds.blendShape(anim_source, scalp, en=1)
                maya.cmds.setAttr(blendshape[0] + '.weight[0]', 1)
            else:
                success.append((scalp, '\tConnecting %s.outMesh to %s.inMesh' % (source_short_name, scalp)))
                maya.cmds.connectAttr(anim_source + '.outMesh', scalp + '.inMesh', f=True)

    if errors:
        messager("Following error occurred:")
    for scalp, error in errors:
        messager("\t- %s: %s" % (scalp, error))
    if not success:
        raise RuntimeError("Cannot Find any connection between Hair %s and Anim %s"
                           % (asset_hair_ns + ':' + scalp_set_name, anim_ns))
    messager("Connections done:")
    for scalp, message in success:
        messager("\t- %s Connection succeed: %s" % (scalp, message))


def bake_hair(namespace, first, last, export_path, name, messager):
    import maya.mel  # @UnresolvedImport
    import maya.cmds  # @UnresolvedImport
    messager('Exporting Hair Cache to %r' % (export_path,))

    samples = 3
    exported = []

    try:
        nodes = maya.cmds.namespaceInfo(namespace, lod=True, dp=True, fn=True)
    except RuntimeError:
        return exported
    yeti_nodes = maya.cmds.ls(nodes, type='pgYetiMaya')
    for yeti_node in yeti_nodes:
        messager('  Baking Yeti Node %r' % yeti_node)
        try:
            yeti_node_tr = yeti_node.split('Shape')[0]  # Ugly shit !!!!
            if maya.cmds.getAttr(yeti_node_tr + '.visibility') is not True:
                continue
            short_name = name + '_' + yeti_node.split(':', 1)[-1]
            ppath = os.path.join(export_path, short_name)
            if not os.path.exists(ppath):
                os.makedirs(ppath)
            cache_name = os.path.join(ppath, short_name + '.%04d.fur')
            cache_name = cache_name.replace('\\', '/')
            maya.cmds.setAttr(yeti_node + '.fileMode', 0)
            messager('  Baking to cache: %r' % cache_name)
            cmd = 'pgYetiCommand -writeCache "%s" -range %i %i -samples %i -sampleTimes "-1 0 1" %s ' % (
                cache_name, first, last, samples, yeti_node
            )
            messager('    (%s)' % (cmd,))
            maya.mel.eval(cmd)
        except Exception as err:
            import traceback
            traceback.print_exc()
            try:
                error_msg = unicode(err.message, 'latin-1')
            except AttributeError:
                error_msg = unicode(err)
            messager(u'  !!! WARNING !!! Error baking yeti node %s: %s' %
                     (yeti_node, error_msg))
        else:
            exported.append((cache_name, short_name))

    messager('Hair Cache export done.')
    return exported


def create_global_render_layer(layer_name, messager):
    import maya.cmds  # @UnresolvedImport

    messager('Creating Global Render Layer %r' % layer_name)

    if int(maya.cmds.about(version=True)) > 2015:
        import maya.app.renderSetup.model.renderSetup as renderSetup
        import maya.app.renderSetup.model.selector as selector

        rs = renderSetup.instance()

        rl = rs.createRenderLayer(layer_name)

        c = rl.createCollection("All")

        c.getSelector().setPattern('*')
        c.getSelector().setFilterType(selector.Filters.kAll)  # ("All")

        rs.switchToLayer(rl)
    else:
        maya.cmds.createRenderLayer(g=True, name=layer_name, makeCurrent=True)
        maya.cmds.editRenderLayerAdjustment('defaultRenderGlobals.currentRenderer', layer=layer_name)


def activate_vray(messager):
    import maya.cmds  # @UnresolvedImport
    import maya.mel  # @UnresolvedImport

    messager('loading VRay')
    try:
        maya.cmds.loadPlugin('vrayformaya.mll', quiet=True)
        maya.cmds.setAttr('defaultRenderGlobals.currentRenderer', "vray", type="string")
        maya.mel.eval('vrayCreateVRaySettingsNode();')
        messager('VRay loaded')
    except Exception as err:
        import traceback
        traceback.print_exc()
        messager('Error Loading VRay: %s' % (err,))


@contextlib.contextmanager
def tempory_context():
    import maya.cmds
    maya.cmds.undoInfo(openChunk=True)
    try:
        yield
    except Exception:
        import traceback
        traceback.print_exc()
    finally:
        maya.cmds.undoInfo(closeChunk=True)
        try:
            maya.cmds.undo()
        except RuntimeError:  # There are no more commands to undo.
            pass


@contextlib.contextmanager
def solo_renderable(name, type):
    import maya.cmds  # @UnresolvedImport

    # Disable all cameras as renderable
    # and store the original states
    cams = maya.cmds.ls(type=type)
    states = {}
    for cam in cams:
        states[cam] = maya.cmds.getAttr(cam + '.rnd')
        maya.cmds.setAttr(cam + '.rnd', 0)

    # Change the solo cam to renderable
    maya.cmds.setAttr(name + '.rnd', 1)

    try:
        yield
    finally:
        # Revert to original state
        for cam, state in states.items():
            maya.cmds.setAttr(cam + '.rnd', state)


def render_blast(output_path, camera_name, width=1920, height=1080, compression="PNG", messager=None):
    import maya.cmds

    if messager is None:
        messager = logging.getLogger('kabaret.organ.maya').debug

    with solo_renderable(camera_name, 'camera'):
        messager('Rendering Playblast...')
        maya.cmds.playblast(format='image', filename=output_path, sequenceTime=0, clearCache=1, viewer=0,
                            showOrnaments=0, offScreen=True, fo=True, fp=4, percent=100, compression=compression,
                            quality=100,
                            widthHeight=[width, height])
        messager('Rendered!')


def get_shaders_from_objects(maya_objects):
    import maya.cmds as cmds
    if not maya_objects:
        maya_objects = cmds.ls(selection=True)

    shaders = set(cmds.ls(maya_objects, materials=True) or [])
    objects = set(maya_objects + (cmds.listRelatives(maya_objects, allDescendents=True, path=True) or []))

    shadings = set()
    for shape in objects:
        shading = cmds.listConnections(shape, type='shadingEngine')
        if shading:
            shadings.update(shading)

    for shading in shadings:
        connections = cmds.ls(cmds.listConnections(shading, d=False, s=True), materials=True)
        if connections:
            shaders.update(connections)
    shaders.update(dependencies_of(shaders, 2))
    return list(shaders)


def get_assignations(maya_objects):
    import maya.cmds as cmds
    if not maya_objects:
        maya_objects = cmds.ls(selection=True)

    shaders = set(cmds.ls(maya_objects, materials=True) or [])
    result = dict()
    objects = maya_objects + (cmds.listRelatives(maya_objects, allDescendents=True, path=True) or [])
    for shape in objects:
        shading = cmds.listConnections(shape, type='shadingEngine')
        if shading:
            connections = cmds.ls(cmds.listConnections(shading, d=False, s=True), materials=True)
            if connections:
                shaders.update(connections)
    for shader in shaders:
        if shader not in result:
            result[shader] = get_assigned_to_shader(shader)
    return result, dependencies_of(shaders)


def get_assigned_to_shader(shader):
    import maya.cmds as cmds

    cmds.hyperShade(objects=shader)
    objects = cmds.ls(selection=True, long=True)
    return objects or []


def bake_assignations(shaders):
    import maya.cmds as cmds
    for shader in cmds.ls(shaders, materials=True):
        try:
            cmds.addAttr(shader, ln="_k_assignations", dt="string")
        except RuntimeError:
            pass
        assigned = get_assigned_to_shader(shader)
        cmds.setAttr(shader + '._k_assignations', ';'.join((a[1:] for a in assigned)), type="string")


def assign_shader(shader, objects, messager):
    import maya.cmds as cmds

    for object in objects:
        messager("Assign %r to %r" % (object, shader))
        object_shd_group = cmds.listConnections(object, type='shadingEngine')
        if not object_shd_group:
            object_shd_group = cmds.sets(name='%sSG' % shader, empty=True, renderable=True,
                                         noSurfaceShader=True)
        try:
            shapes = cmds.listRelatives(object, shapes=True, fullPath=True)
            if shapes:
                for shape in shapes:
                    cmds.sets(shape, e=True, forceElement=object_shd_group)
            cmds.sets(object, e=True, forceElement=object_shd_group)
        except ValueError as e:
            messager("Error when assign matertials: %r" % str(e))
        cmds.connectAttr('%s.outColor' % shader, '%s.surfaceShader' % object_shd_group)
        try:
            cmds.connectAttr('%s.displacement' % shader, '%s.displacementShader' % object_shd_group)
        except RuntimeError:
            pass


def assign_from_baked_assignations(shaders, messager):
    import maya.cmds as cmds
    if not shaders:
        shaders = cmds.ls(materials=True)
    else:
        shaders = cmds.ls(shaders, materials=True)
    for shader in shaders:
        try:
            objects = cmds.getAttr(shader + '._k_assignations')
        except ValueError:
            continue
        if objects:
            assign_shader(shader, objects.split(';'), messager)


def dependencies_of(objects, depth=-1):
    import maya.cmds as cmds

    dependencies = []
    for obj in objects:
        stack = [obj]
        level = int(depth)
        while stack and level != 0:
            current = stack.pop(0)
            connections = cmds.listConnections(current, d=False, s=True)
            if connections:
                dependencies += connections
                stack += connections
            level = level - 1
    return dependencies


def depending_on(objects, depth=-1):
    import maya.cmds as cmds

    dependencies = set()
    for obj in objects:
        stack = [obj]
        level = int(depth)
        while stack and level != 0:
            current = stack.pop(0)
            connections = (cmds.listConnections(current, d=True, s=False) or [])
            for connection in connections:
                if connection not in dependencies:
                    dependencies.add(connection)
                    stack.append(connection)
            level = level - 1
    return dependencies


def ls(filter, showNamespace=False, **kwargs):
    import maya.cmds as cmds

    objects = cmds.ls(filter, showNamespace=showNamespace, **kwargs)

    result = []
    relativeNamespace = ''
    if objects:
        if showNamespace:
            relativeNamespace = objects[1]
            for i in range(0, len(objects), 2):
                result.append(objects[i])
                if objects[i + 1] in relativeNamespace:
                    relativeNamespace = objects[i + 1]
                else:
                    relativeNamespace = ''
        else:
            result = objects
    if showNamespace:
        return result, relativeNamespace
    else:
        return result


def select_all():
    import maya.cmds as cmds
    cmds.select(cmds.ls('*'))


def select(objects):
    import maya.cmds as cmds
    cmds.select(objects, replace=True, ne=True)


def select_roots(messager):
    import maya.cmds as cmds
    objects = cmds.ls('*', geometry=True, l=True)
    roots = set()
    for object in objects:
        if '|' in object:
            roots.add('|' + object.split('|', 2)[1])

    messager("Select %r" % roots)
    cmds.select(list(roots))


def repath_broken_path(new_folder_path, messager):
    import maya.cmds as cmds

    file_nodes = cmds.ls(type='file')
    textures = dict()

    for root, folders, files in os.walk(new_folder_path):
        for file in files:
            textures[file] = os.path.join(root, file).replace('\\', '/')

    for node in file_nodes:
        old_path = cmds.getAttr(node + '.fileTextureName')
        if not os.path.isfile(old_path):
            basename = os.path.basename(old_path)
            new_path = textures.get(basename)
            if new_path:
                cmds.setAttr(node + '.fileTextureName', new_path, type='string')


def repath_path(new_folder_path, messager):
    import maya.cmds as cmds

    file_nodes = cmds.ls(type='file')
    textures = dict()

    for root, folders, files in os.walk(new_folder_path):
        for file in files:
            textures[file] = os.path.join(root, file).replace('\\', '/')

    for node in file_nodes:
        old_path = cmds.getAttr(node + '.fileTextureName')
        basename = os.path.basename(old_path)
        new_path = textures.get(basename)
        if new_path:
            messager("Repath from %s to %s" % (old_path, new_path))
            cmds.setAttr(node + '.fileTextureName', new_path, type='string')


def create_transform(name, parent=''):
    import maya.cmds as cmds
    return cmds.createNode("transform", n=name, p=parent)


def create_template_sky():
    import maya.cmds as cmds

    dome_light = cmds.shadingNode('VRayLightDomeShape', asLight=True)
    cmds.setAttr(dome_light + '.invisible', 0)
    cmds.setAttr(dome_light + '.domeSpherical', 1)
    cmds.setAttr(dome_light + '.intensityMult', 1.5)
    cmds.setAttr(dome_light + '.locatorScale', 3)
    cmds.setAttr(dome_light + ".texResolution", 1024)

    dome_file = cmds.shadingNode('file', name=dome_light + '_file', asTexture=True)
    dome_texture = cmds.shadingNode('VRayPlaceEnvTex', name='vrayPlaceEnvTex', asUtility=True)

    # connect the selected image to the file node. Set filter type.
    cmds.setAttr(dome_file + '.fileTextureName',
                 r"L:\IMAGESBANK\ENV_HDRI\sIBL_collection\Sierra_Madre_B\Sierra_Madre_B_HiRes_TMap.jpg", type='string')
    cmds.setAttr(dome_file + '.filterType', 0)

    # set environment texture to sphereical
    cmds.setAttr(dome_texture + '.mappingType', 2)

    # connect VRayPlaceEnvTex node
    cmds.connectAttr(dome_texture + '.outUV', dome_file + '.uvCoord')
    cmds.connectAttr(dome_light + '.worldMatrix[0]', dome_texture + '.transform')

    # Turn on rect tex
    cmds.setAttr(dome_light + '.useDomeTex', 1)

    # Get Light Shape Node
    shapes = cmds.listRelatives(dome_light, shapes=True)

    # connect file to light
    cmds.connectAttr(dome_file + '.outColor', shapes[0] + '.domeTex')

    return [dome_light, dome_file, dome_texture]


def create_render_template_scene(shader):
    import maya.cmds as cmds

    _ensure_vray_loaded(lambda message: None)

    sphere = cmds.polySphere(sx=30, sy=30, r=5)[0]
    cmds.setAttr(sphere + ".translateY", 10)
    sphere_shape = cmds.listRelatives(sphere, shapes=True)[0]
    shdSG = cmds.sets(name='%sSG' % sphere_shape, empty=True, renderable=True, noSurfaceShader=True)
    cmds.connectAttr('%s.outColor' % shader, '%s.surfaceShader' % shdSG)
    cmds.sets(sphere_shape, e=True, forceElement=shdSG)

    plane = cmds.polyPlane(width=60, height=60, sx=15, sy=15)[0]
    plane_shape = cmds.listRelatives(plane, shapes=True)[0]
    plane_shd_group = cmds.sets(name='%sSG' % plane_shape, empty=True, renderable=True, noSurfaceShader=True)

    plane_file = cmds.shadingNode('file', name=plane + '_file', asTexture=True)
    pattern_shader = cmds.createNode('VRayMtl')

    cmds.setAttr(plane_file + '.fileTextureName', r"L:\IMAGESBANK\Mire\hv10_mire.jpg", type='string')
    cmds.setAttr(plane_file + '.filterType', 0)

    cmds.connectAttr(plane_file + '.outColor', pattern_shader + '.color')
    cmds.connectAttr('%s.outColor' % pattern_shader, '%s.surfaceShader' % plane_shd_group)

    # cmds.setAttr(pattern_shader + ".illumColor", 0.1, 0.1, 0.1, type="double3")

    cmds.sets(plane_shape, e=True, forceElement=plane_shd_group)

    light = cmds.directionalLight(rotation=(-90, 15, 50), intensity=1.2, decayRate=1)

    sky_lights = create_template_sky()
    return [sphere, plane, shdSG, plane_shd_group, pattern_shader, light] + sky_lights


def render_vray(output, width, height, format='png'):
    import maya.cmds as cmds
    vray = cmds.ls('vraySettings')[0]
    cmds.undoInfo(openChunk=True)

    cmds.setAttr('%s.fileNamePrefix' % vray, output, type="string")
    cmds.setAttr('%s.imageFormatStr' % vray, format, type="string")
    name = cmds.createNode('VRaySettingsNode', name='vraySettings')
    cmds.setAttr("defaultRenderGlobals.ren", 'vray', type='string')
    cmds.setAttr(name + ".height", width)
    cmds.setAttr(name + ".width", height)
    cmds.setAttr(name + ".globopt_geom_displacement", 1)
    cmds.setAttr(name + ".globopt_render_viewport_subdivision", 1)
    cmds.setAttr(name + ".ddisplac_maxSubdivs", 64)
    cmds.undoInfo(closeChunk=True)
    try:
        cmds.vrend()
    except Exception:
        pass
    cmds.undo()


def create_template_camera(targets):
    """
    Make a camera which look at the targets
    :param targets: list of maya objects
    :return: camera_transform, camera_shape
    """
    import maya.cmds as cmds

    cameras = cmds.camera()
    camera = cameras[0]
    box = cmds.exactWorldBoundingBox(targets)
    if not box:
        raise RuntimeError("Cannot find any object in the scene !")
    cmds.setAttr("%s.translateX" % camera, box[0] * 0.75)
    cmds.setAttr("%s.translateY" % camera, box[4] * 1.5)
    cmds.setAttr("%s.translateZ" % camera, box[2] * 0.75)
    cmds.viewLookAt(camera, pos=((box[0] + box[3]) * 0.5, 1 + (box[1] + box[4]) * 0.5, (box[2] + box[5]) * 0.5))
    panels = cmds.getPanel(visiblePanels=True)
    for model_panel in cmds.getPanel(type='modelPanel'):
        if model_panel in panels:
            panel = model_panel
            break
    cmds.modelPanel(panel, edit=True, camera=camera)
    return cameras


def create_rigged_camera(name):
    """
    Make a camera which look at the targets
    :param name: name of the camera to create
    :return: camera_transform, camera_shape
    """
    import maya.cmds as cmds

    ratio = cmds.getAttr("defaultResolution.deviceAspectRatio")

    cameras = cmds.camera(aspectRatio=ratio, focalLength=50,
                          nearClipPlane=0.001, farClipPlane=10000, farFocusDistance=30.2354,
                          orthographicWidth=30, displayResolution=True, centerOfInterest=47.41)
    camera = cameras[0]
    cmds.setAttr("%s.translateX" % camera, -7)
    cmds.setAttr("%s.translateY" % camera, 10)
    cmds.setAttr("%s.translateZ" % camera, 7)
    cmds.viewLookAt(camera, pos=(0, 5, 0))
    cameras[0] = cmds.rename(cameras[0], name)  # rename here because camera() add an id at the end of the name
    return cameras


TEST_CUBES_NAMES = ["TEST_CUBEBOTTOM", "TEST_CUBEMIDDLE", "TEST_CUBETOP"]
TEST_JOINT_NAMES = ["c_leg_TEST", "c_body_TEST", "c_arm_TEST"]
TEST_POSITIONS = [(0 + i % 2, 0.5 + i * 2, 0) for i in range(len(TEST_CUBES_NAMES))]


def make_mod_test_scene():
    import maya.cmds as cmds
    cubes = []

    for i in range(len(TEST_CUBES_NAMES)):
        cube = cmds.polyCube(name=TEST_CUBES_NAMES[i], w=1, h=1, d=1, sx=1, sz=1, ax=[0, 1, 0], cuv=4, ch=1)
        cmds.select(cube[0], r=True)
        cmds.move(*TEST_POSITIONS[i])
        cubes += cube

    cmds.select(cubes)


def make_setup_test_scene():
    import maya.cmds as cmds
    joints = []

    joints.append(cmds.joint(name=TEST_JOINT_NAMES[0], p=TEST_POSITIONS[0]))
    for i in range(1, len(TEST_JOINT_NAMES)):
        joints.append(cmds.joint(name=TEST_JOINT_NAMES[i], p=TEST_POSITIONS[i]))
        cmds.joint(TEST_JOINT_NAMES[i - 1], e=True, sao="yup", zso=True, oj='xyz')

    for i in range(0, len(TEST_CUBES_NAMES)):
        cmds.select(cmds.ls([TEST_CUBES_NAMES[i], TEST_JOINT_NAMES[i]]), r=True)
        cmds.parent()

    for i in range(0, len(TEST_CUBES_NAMES) - 1, 2):
        cmds.select(cmds.ls([TEST_JOINT_NAMES[i + 2], TEST_JOINT_NAMES[i]]), r=True)
        cmds.ikHandle()

    cmds.select(joints)


def make_lighting_test_scene():
    import maya.cmds as cmds

    _ensure_vray_loaded(lambda message: None)

    plane = cmds.polyPlane(width=60, height=60, sx=15, sy=15)[0]
    plane_shape = cmds.listRelatives(plane, shapes=True)[0]
    plane_shd_group = cmds.sets(name='%sSG' % plane_shape, empty=True, renderable=True, noSurfaceShader=True)

    plane_file = cmds.shadingNode('file', name=plane + '_file', asTexture=True)
    pattern_shader = cmds.createNode('VRayMtl')

    cmds.setAttr(plane_file + '.fileTextureName', r"L:\IMAGESBANK\Mire\hv10_mire.jpg", type='string')
    cmds.setAttr(plane_file + '.filterType', 0)

    cmds.connectAttr(plane_file + '.outColor', pattern_shader + '.color')
    cmds.connectAttr('%s.outColor' % pattern_shader, '%s.surfaceShader' % plane_shd_group)

    # cmds.setAttr(pattern_shader + ".illumColor", 0.1, 0.1, 0.1, type="double3")

    cmds.sets(plane_shape, e=True, forceElement=plane_shd_group)

    light = cmds.directionalLight(rotation=(-90, 15, 50), intensity=1.2, decayRate=1)

    sky_lights = create_template_sky()
