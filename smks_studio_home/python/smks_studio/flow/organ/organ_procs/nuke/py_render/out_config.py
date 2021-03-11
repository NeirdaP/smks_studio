
# This defines what happens when using each file_type value.
# It maps the value of the file_type knob of the SMKS_Out gizmo
# to a config.


class OutConfig(object):
    _REGISTRY = {}
    _DEFAULT_CONFIG = None

    @classmethod
    def register(cls, name, extension, **knob_values):
        config = cls(name, extension, **knob_values)
        if name is None:
            cls._DEFAULT_CONFIG = config
        else:
            cls._REGISTRY[name] = config

    @classmethod
    def get_config(cls, name):
        return cls._REGISTRY.get(name, cls._DEFAULT_CONFIG)

    @classmethod
    def config_names(cls):
        return sorted(cls._REGISTRY.keys())

    def __init__(self, name, extension, **knob_values):
        self.name = name
        self.extension = extension
        self.knob_values = knob_values

    def apply(self, write_node):
        print("Apply configuration %r:" % write_node.name())
        write_node["file_type"].setValue(self.extension)
        for k, v in self.knob_values.items():
            write_node[k].setValue(v)
            print("\t- %s=%r" % (k, v))


# Register the default config (named 'None')
OutConfig.register(None, 'png')

# Register PNG configs:
OutConfig.register('png', 'png', datatype='8 bit')
OutConfig.register('PNG 8bits', 'png', datatype='8 bit')
OutConfig.register('PNG 16bits', 'png', datatype='16 bit')

OutConfig.register('exr', 'exr', datatype='16 bit half')
OutConfig.register('EXR 16bits', 'exr', datatype='16 bit half')
OutConfig.register('EXR 32bits', 'exr', datatype='32 bit float')

# Register TIFF configs:
OutConfig.register(
    'TIFF 8bits, LZW', 'tif', datatype='8 bit', compression='LZW'
)
OutConfig.register(
    'TIFF 16bits, LZW', 'tif', datatype='16 bit', compression='LZW'
)
OutConfig.register(
    'TIFF 8bits, uncompressed', 'tif', datatype='8 bit', compression='none'
)
OutConfig.register(
    'TIFF 16bits, uncompressed', 'tif', datatype='16 bit', compression='none'
)


def get_config_names():
    return OutConfig.config_names()


def get_config_extension(config_name):
    return OutConfig.get_config(config_name).extension
