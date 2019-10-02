import math

from six import string_types as basestring

import maya.cmds as cmds
from maya.OpenMaya import MTransformationMatrix, MSpace, MVector, MEulerRotation, MScriptUtil

ROTATION_ORDERS = {
    'zyx': MTransformationMatrix.kXYZ,
    'yzx': MTransformationMatrix.kXZY,
    'yxz': MTransformationMatrix.kZXY,
    'xyz': MTransformationMatrix.kZYX,
    'zxy': MTransformationMatrix.kYXZ
}


class Matrix(MTransformationMatrix):

    def __init__(self, *args):
        if len(args) == 3:
            super(Matrix, self).__init__()
            self.scale(args[2])
            self.rotate(args[1], MTransformationMatrix.kZYX)
            self.translate(args[0])
        else:
            super(Matrix, self).__init__(*args)

    def rotate(self, radian_rotation, rotation_order):
        if isinstance(rotation_order, basestring):
            rotation_order = ROTATION_ORDERS[rotation_order]
        self.rotateBy(MEulerRotation(MVector(*radian_rotation), rotation_order), MSpace.kTransform)

    def translate(self, translation):
        self.setTranslation(MVector(*translation), MSpace.kTransform)

    def scale(self, amounts):
        scale_proxy = MScriptUtil()
        scale_proxy.createFromList(amounts, 3)
        scale = scale_proxy.asDoublePtr()
        self.setScale(scale, MSpace.kTransform)

    def as_array(self):
        matrix = self.asMatrix()
        return [MScriptUtil.getDoubleArrayItem(matrix[r], c) for r in range(4) for c in range(4)]


def convert_to_radian(value):
    if isinstance(value, float):
        return math.radians(value)
    return [math.radians(element) for element in value]
