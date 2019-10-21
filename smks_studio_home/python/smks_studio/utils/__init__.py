
def rreload(module, level=-1, loaded=None):
    import sys
    from types import ModuleType
    from six.moves import reload_module
    import os
    import socket
    python_dir = os.path.dirname(os.path.dirname(socket.__file__))

    if level == 0:
        return

    if loaded is None:
        loaded = set()

    """Recursively reload modules."""
    for attribute_name in dir(module):
        attribute = getattr(module, attribute_name)

        try:
            if attribute.__name__ in loaded:
                continue
        except AttributeError:
            return

        if type(attribute) is ModuleType:
            if hasattr(attribute, '__file__'):
                attr_file = attribute.__file__
                if attr_file.startswith(python_dir):
                    continue
            if attribute.__name__ in sys.modules:
                del sys.modules[attribute.__name__]
        loaded.add(attribute.__name__)

    if module.__name__ in sys.modules:
        del sys.modules[module.__name__]
