import contextlib

from smks_studio.flow.common.dcc_scripts.maya.utils import AXES_TRANSFORM_ATTRS, cmds, TRANSFORM_ATTRS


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
