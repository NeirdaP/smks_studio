# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

try:
    import maya.cmds as cmds
    import maya.mel as mel
except ImportError:
    logging.getLogger("kabaret.smks_studio.maya").warning("Cannot import cmds ! You should use this module in Maya")
    cmds = None
    mel = None


def alembic_progress(percent_progress):
    print(percent_progress)
    
    
_ALEMBIC_PROGRESS = alembic_progress


def get_bksn_name(asset_name):
    return "%s_BKSN" % asset_name


def get_shapes_to_export(objects, messager, selection_set_patterns=[]):
    objects = objects + (cmds.listRelatives(objects, allDescendents=True, path=True, fullPath=True) or [])
    if not selection_set_patterns:
        to_export = cmds.ls(objects, shapes=True, transforms=True, l=True) or []
        messager('  get %r shape(s).' % (len(to_export)))
        return to_export

    all_export = set()

    for selection_set_pattern in selection_set_patterns:
        messager(' pattern %r' % (selection_set_pattern,))
        for selection_set_name in cmds.ls(selection_set_pattern, sets=True):
            cmds.select(objects, replace=True)
            set_objects = cmds.sets(selection_set_name, q=True) or []
            to_export = cmds.listRelatives(set_objects, allDescendents=True, path=True, fullPath=True) or []
            to_export = cmds.ls(to_export, selection=True, shapes=True, transforms=True, l=True) or []
            messager('  set %r: %r shape(s).' % (selection_set_name, len(to_export)))
            all_export.update(to_export)

    return list(all_export)


def bake_sets_to_shape_transforms(set_names, values_to_store, attr_name, messager):
    from .utils import assert_selection_set_exists
    messager('Baking set content to shape transforms: %r' % (set_names,))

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
        geometries = get_shapes_to_export(cmds.sets(set_name, q=True), messager)
        transforms = cmds.listRelatives(geometries, p=True, path=True, f=True)
        for tr in transforms or []:
            try:
                values = tr_to_values[tr]
            except KeyError:
                values = set()
                tr_to_values[tr] = values
            values.add(str(value_to_store))
        to_bake += geometries

    for tr, values in tr_to_values.items():
        if not cmds.attributeQuery(attr_name, node=tr, exists=True):
            cmds.addAttr(tr, ln=attr_name, dt="string")
            cmds.setAttr(tr + '.' + attr_name, e=True, channelBox=True)
        cmds.setAttr(tr + '.' + attr_name, repr(sorted(values)), type="string")
    return to_bake


def get_bake_range(messager, start=-1, end=-1):
    '''
    Returns the start, end, step and nb frames that would be baked.
    '''
    messager('Fetching Bake range from playbackOptions.')

    if end - start < 1:
        start = cmds.playbackOptions(q=True, min=True)
        end = cmds.playbackOptions(q=True, max=True)
    end = max(start + 1, end)
    step = 1
    nb_frames = int(((end - start) + 1) / step)

    messager('  -> %s to %s by %s (%s frames)' % (start, end, step, nb_frames))
    return start, end, step, nb_frames


def bake_progress(start_frame, current_frame, nb_frames):
    print('Bake progress: %.2f%%' % (((current_frame - start_frame) * 100) / nb_frames * 1.0,))


def export_alembic_cache(alembic_path, objects, messager, progress_visitor=None,
                         with_cams=False, start=-1, end=-1, samples=1, selection_set=[]):
    from .utils import _ensure_alembic_loaded

    messager('Baking Scene.')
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
        '-autoSubd'
        '-attr vrayUserAttributes',
        '-attrPrefix smks_',
    ]

    if not objects:
        objects = cmds.ls(selection=True, long=True)

    objects = get_shapes_to_export(objects, messager, selection_set)

    if not objects:
        return RuntimeError("There is no bakable objects")

    cmds.select(objects, replace=True)

    if with_cams:
        cams = [cam for cam in cmds.ls(type='camera')
                if cam.replace('Shape', '') not in ('front', 'persp', 'side', 'top',)]
        cmds.select(cams, add=True)

    try:
        os.makedirs(os.path.dirname(alembic_path))
    except OSError:
        pass

    jobArgs.append('-file %r' % alembic_path)
    args = ' '.join(jobArgs)
    messager("Bake with options: %s" % args)
    messager("Bake of %d objects" % len(cmds.ls(sl=True)))
    cmds.AbcExport(jobArg=args, verbose=False, file=alembic_path)

    messager('Bake done in %s' % (alembic_path,))
    return objects


def export_gpu_cache(alembic_path, objects, messager, start=-1, end=-1, selection_set=[]):
    from .utils import _ensure_gpuCache_loaded

    messager('Baking Scene into GPU Cache.')

    alembic_path = alembic_path.replace('\\', '/')
    alembic_path = alembic_path.replace('//', '/')

    _ensure_gpuCache_loaded(messager)

    start, end, step, nb_frames = get_bake_range(messager, start, end)

    messager('Generating Cache %r' % (alembic_path,))
    messager('In range %i -> %i (step %.2f)' % (start, end, step))

    if not objects:
        objects = cmds.ls(selection=True, long=True)

    objects = get_shapes_to_export(objects, messager, selection_set)

    if not objects:
        return RuntimeError("There is no bakable objects")

    try:
        os.makedirs(os.path.dirname(alembic_path))
    except OSError:
        pass

    if alembic_path.endswith(".abc"):
        alembic_path = alembic_path[:-4]

    cmds.gpuCache(objects, startTime=start, endTime=end, saveMultipleFiles=False, optimize=True, optimizationThreshold=40000,
                  writeUVs=True, writeMaterials=True, dataFormat="ogawa",
                  directory=os.path.dirname(alembic_path),
                  fileName=os.path.basename(alembic_path))


def import_gpu_cache(file_path, namespace, messager):
    from .utils import _ensure_gpuCache_loaded

    _ensure_gpuCache_loaded()
    messager('Loading GPU Cache (%s:)%s' % (namespace, file_path))

    transform = cmds.group(empty=True, n=namespace)
    node = cmds.createNode("gpuCache", n="%s_cache_node" % namespace, p=transform)
    cmds.setAttr("%s.cacheFileName" % node, file_path, type="string")
    return transform
