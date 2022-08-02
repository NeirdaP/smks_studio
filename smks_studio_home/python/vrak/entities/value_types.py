from slop.edk import Value

try:
    import vray
except ImportError:
    vray = None
else:
    import vray.acolor
    import vray.color
    import vray.matrix 
    import vray.transform 
    import vray.vector 
    # import vray.pluginoutput


def from_vray_value(value):
    ctx = {
        'AColor': AColor,
        'Color': Color,
        'Matrix': Matrix,
        'Transform': Transform,
        'Vector': Vector,
        'File': File
    }
    in_my_types = eval(repr(value), ctx)
    return in_my_types


class _VrayValueWrapper(Value):

    @classmethod
    def _get_vray_type(cls):
        raise NotImplementedError
    
    def __eq__(self, other):
        return other.__class__ == self.__class__ and other._args == self._args and other._kwargs == self._kwargs
    
    def to_vray(self):
        return self._get_vray_type()(*self._args, **self._kwargs)
    
    def get_editor_type(self):
        return None
    
    def to_edit_value(self):
        raise self.NotEditableError


class File(_VrayValueWrapper):

    def __init__(self, filepath=None):
        filepath = str(filepath) if filepath else ''
        super(File, self).__init__(filepath if filepath is not None else File.default())

    @classmethod
    def default(cls):
        return ''

    @classmethod
    def convert_from(cls, other):
        if isinstance(other, str):
            return cls(str)
        if isinstance(other, cls):
            return cls(other.evaluated())
        raise ValueError

    def evaluated(self):
        return str(self._args[0])

    def to_vray(self):
        return self.evaluated()

    def get_editor_type(self):
        return 'VRAK_FileDialog'

    def to_edit_value(self):
        return self

    def to_string(self):
        return self.evaluated()

    def get(self):
        return self.evaluated()

    def __nonzero__(self):
        return len(self._args[0]) > 0


class Folder(File):

    def get_editor_type(self):
        return 'VRAK_FolderDialog'


class AColor(_VrayValueWrapper): 

    def __init__(self, r, g, b=None, a=None):
        if b is None and a is None:
            color = r
            a = g
            r, g, b = color._args
        super(AColor, self).__init__(r, g, b, a)

    @classmethod
    def default(cls):
        return cls(0, 0, 0, 1)

    @classmethod
    def convert_from(cls, other):
        if isinstance(other, Color):
            args = other._args+(1,)
            return cls(*args)
        raise ValueError
    
    @classmethod
    def _get_vray_type(cls):
        return vray.acolor.AColor

    def get_editor_type(self):
        return 'VRAK_AColor_picker'

    def to_edit_value(self):
        return self

    def to_string(self):
        return '%s(%s)'%(
            self.__class__.__name__,
            ', '.join([ '%.2f'%(i,) for i in self._args ])
        ) 
        
    def to_hex_color(self):
        return '#%02x%02x%02x'%tuple([ int(i*255) for i in self._args[:3] ])


class Color(_VrayValueWrapper):

    def __init__(self, r, g, b):
        super(Color, self).__init__(r, g, b)

    @classmethod
    def default(cls):
        return cls(0, 0, 0)

    @classmethod
    def convert_from(cls, other):
        return cls(*other)
    
    @classmethod
    def _get_vray_type(cls):
        return vray.color.Color

    def get_editor_type(self):
        return 'VRAK_Color_picker'

    def to_edit_value(self):
        return self

    def to_string(self):
        return '%s(%s)'%(
            self.__class__.__name__,
            ', '.join([ '%.2f'%(i,) for i in self._args ])
        ) 
        
    def to_hex_color(self):
        return '#%02x%02x%02x'%tuple([ int(i*255) for i in self._args ])

    def get(self, index):
        return self._args[index]

    def set(self, index, value):
        self._args[index] = value


class _VrayComposedValueWrapper(_VrayValueWrapper):
    '''
    Suitable for vray value wrapper composed of other vray value wrapper.
    '''
    def to_vray(self):
        return self._get_vray_type()(*[
            i.to_vray() for i in self._args
        ])

class Matrix(_VrayComposedValueWrapper):

    def __init__(self, v1, v2, v3):
        super(Matrix, self).__init__(v1, v2, v3)

    @classmethod
    def default(cls):
        return cls(Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1))

    @classmethod
    def _get_vray_type(cls):
        return vray.matrix.Matrix


class Transform(_VrayComposedValueWrapper):

    def __init__(self, matrix, vector):
        super(Transform, self).__init__(matrix, vector)

    @classmethod
    def from_maya_value(cls, m):
        return cls(
            Matrix(
                Vector(m[0], m[1], m[2]),
                Vector(m[4], m[5], m[6]),
                Vector(m[8], m[9], m[10]),
            ),
            Vector(m[12], m[13], m[14]),
        )
        
    @classmethod
    def default(cls):
        return cls(Matrix.default(), Vector.default())

    @classmethod
    def _get_vray_type(cls):
        return vray.transform.Transform


class Vector(_VrayValueWrapper):

    def __init__(self, x, y, z):
        super(Vector, self).__init__(x, y, z)
        
    @classmethod
    def default(cls):
        return cls(0, 0, 0)

    @classmethod
    def _get_vray_type(cls):
        return vray.vector.Vector


def get_value_types():
    return {
        'VRAK.AColor': AColor,
        'VRAK.Color': Color,
        'VRAK.Matrix': Matrix,
        'VRAK.Transform': Transform,
        'VRAK.Vector': Vector,
        'VRAK.File': File
    }
