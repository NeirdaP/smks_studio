"""
Smks Python Utils
"""


def rreload(module, loaded=None):
    """
    Reload recursively the given module
    :param module: module to reload, can be a string or a ModuleType
    :param loaded: set of modules already loaded, prevent reload twice the same module
    """
    import sys
    from importlib import import_module
    from types import ModuleType

    print("/!\\ Reload of %r /!\\" % module)

    if loaded is None:
        loaded = set()

    if type(module) is not ModuleType:
        if module in sys.modules:
            module = sys.modules[module]
        else:
            return

    to_reload = dict()
    """Recursively reload modules."""
    parent_module = module.__name__ + '.'
    for k, sub_module in sys.modules.items():
        if sub_module and sub_module.__name__ not in loaded and k.startswith(parent_module):
            to_reload[sub_module.__name__] = dir(sub_module)
            loaded.add(sub_module.__name__)

    for sub_module in to_reload:
        del sys.modules[sub_module]
    for sub_module, attributes in to_reload.items():
        import_module(sub_module)

    module_name = module.__name__
    del sys.modules[module_name]
    import_module(module_name)
