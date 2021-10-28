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

    bksn = "%s_BKSN" % asset_name
    return bksn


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

    if end < 0 and start < 0:
        start = cmds.playbackOptions(q=True, min=True)
        end = cmds.playbackOptions(q=True, max=True)
    end = max(start + 1, end)
    step = 1
    nb_frames = int(((end - start) + 1) / step)

    messager('  -> %s to %s by %s (%s frames)' % (start, end, step, nb_frames))
    return start, end, step, nb_frames


def bake_progress(start_frame, current_frame, nb_frames):
    print('Bake progress: %.2f%%' % (((current_frame - start_frame) * 100) / nb_frames * 1.0,))


def export_alembic_cache(alembic_path, objects=None, set_names=None, progress_visitor=None,
                         with_cams=False, start=-1, end=-1, samples=1, messager=None):
    from . import utils
    global _ALEMBIC_PROGRESS

    messager = messager or utils.print_message

    messager('Baking Scene.')

    alembic_path = str(alembic_path).replace('\\', '/').replace('//', '/')
    utils.ensure_alembic_loaded(messager)

    start, end, step, nb_frames = get_bake_range(messager, start, end)

    messager('Generating Cache %r' % (alembic_path,))
    messager('In range %i -> %i (step %.2f)' % (start, end, step))

    if progress_visitor:
        _ALEMBIC_PROGRESS = progress_visitor
    else:
        _ALEMBIC_PROGRESS = alembic_progress
    cb_script = "%s._ALEMBIC_PROGRESS((#FRAME#-%d)*100/%d*1.0)" % (__name__, start, nb_frames)

    if not objects:
        objects = []
    if set_names:
        bksn_shapes = set()
        for pattern in set_names:
            messager("Search shapes for set pattern %r" % pattern)
            bksn_shapes.update(utils.get_shapes(utils.list_set_content(pattern), messager))
        objects += list(bksn_shapes)

    cmds.select(objects, replace=True)

    if with_cams:
        cams = [cam for cam in cmds.ls(type='camera')
                if cam.replace('Shape', '') not in ('front', 'persp', 'side', 'top',)]
        cmds.select(cams, add=True)

    if not cmds.ls(sl=True):
        cmds.select(utils.get_shapes(cmds.ls("*")))

    try:
        os.makedirs(os.path.dirname(alembic_path))
    except OSError:
        pass

    jobArgs = [
        '-frameRange %i %i -step %f' % (start, end, step)
    ]

    if step != samples:
        jobArgs.append('-frameRelativeSample -%s -frameRelativeSample 0 -frameRelativeSample %s' % (samples, samples))

    jobArgs += [
        '-pythonPerFrameCallback %s' % (cb_script,),
        '-selection',
        '-dataFormat ogawa',
        '-writeVisibility',
        '-uv',
        '-autoSubd',
        '-attr vrayUserAttributes',
        '-attrPrefix smks_',
        '-attrPrefix vray',
    ]
    jobArgs.append('-file %r' % alembic_path)
    args = ' '.join(jobArgs)
    messager("Bake with options: %s" % args)
    messager("Bake of %d objects" % len(cmds.ls(sl=True)))
    cmds.AbcExport(jobArg=args, verbose=False, file=alembic_path)

    messager('Bake done in %s' % (alembic_path,))
    return objects


def export_gpu_cache(alembic_path, objects=None, set_names=None, start=-1, end=-1, messager=None):
    from .utils import _ensure_gpuCache_loaded
    from . import utils
    global _ALEMBIC_PROGRESS

    messager = messager or utils.print_message

    messager('Baking Scene  into GPU Cache.')
    _ensure_gpuCache_loaded(messager)
    alembic_path = str(alembic_path).replace('\\', '/').replace('//', '/')
    utils.ensure_alembic_loaded(messager)

    start, end, step, nb_frames = get_bake_range(messager, start, end)

    messager('Generating Cache %r' % (alembic_path,))
    messager('In range %i -> %i (step %.2f)' % (start, end, step))

    if not objects:
        objects = []

    if set_names:
        bksn_shapes = set()
        for pattern in set_names:
            messager("Search shapes for set pattern %r" % pattern)
            bksn_shapes.update(utils.list_set_content(pattern))
        objects = list(bksn_shapes)

    if not objects:
        messager("Export All")
        objects = cmds.listRelatives(cmds.ls(["*::*", "*"], geometry=True), p=True, fullPath=True) or []
    messager("Export %s objects" % len(objects))
    try:
        os.makedirs(os.path.dirname(alembic_path))
    except OSError:
        pass

    objects += cmds.listRelatives(objects, shapes=True, fullPath=True) or []

    if alembic_path.endswith(".abc"):
        alembic_path = alembic_path[:-4]

    cmds.gpuCache(objects, startTime=start, endTime=end, saveMultipleFiles=False, optimize=True,
                  optimizationThreshold=40000, writeUVs=True, writeMaterials=True, dataFormat="ogawa",
                  directory=os.path.dirname(alembic_path),
                  fileName=os.path.basename(alembic_path))


def import_alembic_cache(cache_path, cache_namespace, root_path, messager=None):
    cache_path = cache_path.replace('//', '/')
    if messager:
        messager('Importing Alembic Cache: %s' % (cache_path,))
        messager('Using namespace %r' % (cache_namespace,))

    from .utils import ensure_alembic_loaded
    from . import namespace

    ensure_alembic_loaded(messager)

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
            root_path = cmds.group(n=os.path.basename(cache_path).split('.', 1)[0], em=True)
            cmds.AbcImport(cache_path, fitTimeRange=True, setToStartFrame=True, mode='import',
                                reparent=root_path)
        else:
            alembic_node = cmds.AbcImport(cache_path, fitTimeRange=True, setToStartFrame=True, mode='import')
            root_path = '|' + cmds.ls(cmds.listConnections(alembic_node), transforms=True,
                                           l=True)[0][1:].split('|', 1)[0]
    cmds.createDisplayLayer(
        name=display_layer_name, makeCurrent=False
    )
    cmds.editDisplayLayerMembers(
        display_layer_name, root_path, noRecurse=False
    )
    if messager:
        messager("Archive loaded.")
    return root_path


def import_gpu_cache(file_path, namespace, parent=None, messager=None):
    from .utils import _ensure_gpuCache_loaded, print_message
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

    if not messager:
        messager = print_message

    _ensure_gpuCache_loaded()
    messager('Loading GPU Cache (%s:)%s' % (namespace, file_path))

    if parent:
        maya_utils.make_transforms(parent)
        node = cmds.createNode("gpuCache", n="%s_cache_node" % namespace, p=parent)
        cmds.setAttr("%s.cacheFileName" % node, file_path, type="string")
        messager(parent)
        return parent
    else:
        transform = cmds.group(empty=True, n=namespace)
        node = cmds.createNode("gpuCache", n="%s_cache_node" % namespace, p=transform)
        cmds.setAttr("%s.cacheFileName" % node, file_path, type="string")
        messager(transform)
        return transform


def bake_static_cache(bksn_static_set_name, bksn_set_name, static_cache, messager):
    '''
    This bakes the static part of an asset to lighten up the shot bake.
    /!\ Returns True if there some shapes were found to bake.
    '''
    from .utils import ensure_alembic_loaded, get_shapes, list_set_content

    ensure_alembic_loaded(messager)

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
        '-autoSubd',
        '-uv',
        '-attr vrayUserAttributes',
        '-attrPrefix smks_',
    ]

    cmds.select(shapes, replace=True)

    cmds.AbcExport(jobArg=' '.join(jobArgs), verbose=False, file=static_cache)

    messager('Static Bake done in %s' % (static_cache,))

def bake_all_bksn(bksn_static_set_name, bksn_set_name, cache_path, messager):
    """ Bake all stuff that are in BKSN and BKSN STATIC
    :param bksn_static_set_name:
    :param bksn_set_name:
    :param static_cache:
    :param messager:
    :return:
    """
    from .utils import ensure_alembic_loaded, get_shapes, list_set_content

    ensure_alembic_loaded(messager)

    start, end, step = 1, 1, 1

    static_shapes = get_shapes(list_set_content(bksn_static_set_name), messager)
    bake_shapes = get_shapes(list_set_content(bksn_set_name), messager)

    shapes = list(static_shapes | bake_shapes)  # Set union between static and normal bksn shapes

    if shapes:
        messager('Using %i shapes' % len(shapes))
    else:
        raise RuntimeError('No shape candidat for static bake. Cancel...')

    messager('Generating Static Cache %r (@ Frame 1)' % (cache_path,))
    jobArgs = [
        '-file %s' % cache_path,
        '-frameRange %i %i -step %f' % (start, end, step),
        '-selection',
        '-writeVisibility',
        '-autoSubd',
        '-uv',
        '-attr vrayUserAttributes',
        '-attrPrefix smks_',
    ]

    cmds.select(shapes, replace=True)

    cmds.AbcExport(jobArg=' '.join(jobArgs), verbose=False, file=cache_path)

    messager('Static Bake done in %s' % (cache_path,))