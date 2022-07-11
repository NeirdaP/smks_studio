import inspect
import contextlib
import inspect
import contextlib
import sys
from types import ModuleType
import importlib

try:
    reload = importlib.reload
except (ImportError, AttributeError):  # not python 3
    pass


def _rreload_module(root, module, visited):
    module_name = module.__name__

    if module_name in visited:
        return

    visited[module_name] = module
    for module_item_name in dir(module):
        module_item = getattr(module, module_item_name)
        imported_class = None

        if inspect.isclass(module_item):
            # get imported class to
            # reset them because reload() does not do that
            # and get its module to reload it too
            if module_item.__module__ == module_name:
                continue
            imported_class = module_item.__name__
            module_item_name = module_item.__module__
            module_item = sys.modules[module_item_name]

        if isinstance(module_item, ModuleType):
            if module_item_name.startswith(root.__name__):
                _rreload_module(root, module_item, visited)
            if imported_class:
                # reset imported class because reload() does not do that
                imported_class = getattr(sys.modules[module_item.__name__], imported_class)
                setattr(module, imported_class.__name__, imported_class)

    reload(module)


def rreload(module):
    """
    Reload recursively the given module
    :param module: module to reload, can be a string or a ModuleType
    """
    import sys

    if module in sys.modules:
        module = sys.modules[module]
    if not module:
        return
    print("/!\\ Reload of %r /!\\" % module)

    to_reload = set()

    # List modules to reload
    parent_module = module.__name__ + '.'
    for k, sub_module in sys.modules.items():
        if sub_module and sub_module.__name__ not in to_reload and k.startswith(parent_module):
            to_reload.add(sub_module.__name__)

    visited = dict()
    for sub_module in to_reload:
        _rreload_module(module, sys.modules[sub_module], visited)


def is_valid_identifier(name):
    test = name + ' = None'
    try:
        exec(test)
    except Exception:
        return False
    return True


def get_call_script(callable, imports=[], litteral_args=None, litteral_kwargs=None, *args,
                    **kwargs):
    '''
    Returns the text of a python script that calls the given callable
    with the given arguments.

    The litteral_args and litteral_kwargs must be None or a litteral string representation
    of some arguments and keyword arguments respectively.

    Each value in args and kwargs must be of a basic type (number, str, list, dict...).

    The callable arguments should contain a top level function.

    The optional imports arguments must contain a list of module to
    import at the beginning of the script.
    '''
    def_script = get_function_script(callable, imports)

    args_script = (litteral_args and [litteral_args] or []) + [repr(i) for i in args]
    kwargs_script = (litteral_kwargs and [litteral_kwargs] or []) + ['%s=%r' % (k, v) for k, v in
                                                                     kwargs.items()]
    arguments_scripts = ',\n\t'.join(args_script + kwargs_script)

    call_script = callable.__name__ + '(\n\t' + arguments_scripts + '\n)'

    return def_script, call_script


def get_function_script(callable, imports=[]):
    '''
    Same as get_call_script, but without the call to the function.
    '''
    import_script = '\n'.join(['import %s' % (module.__name__,) for module in imports]) + '\n'

    definition_script = inspect.getsource(callable)

    return import_script + definition_script


def load_source_as_module(source, module_name, import_it=True):
    import sys
    import os

    if module_name in sys.modules:
        return sys.modules[module_name]
    path = os.path.dirname(source)
    if path not in sys.path:
        sys.path.append(path)

    try:
        import importlib.util as imp
        import importlib.machinery
        spec = imp.spec_from_file_location(module_name, source)
        module = imp.module_from_spec(spec)
        spec.loader.exec_module(module)
    except AttributeError:
        from importlib.machinery import SourceFileLoader
        module = SourceFileLoader(module_name, source).load_module()
    except ImportError:
        import imp
        module = os.path.splitext(os.path.basename(source))[0]
        if module == "__init__":
            module = os.path.basename(os.path.dirname(source))
            sys.path.append(os.path.dirname(path))
        try:
            module = imp.load_source(module_name, source)
        except:
            module = __import__(module, locals={"__path__": source})

    sys.modules[module_name] = module

    sys.path.remove(path)
    return module


@contextlib.contextmanager
def profiling(profile_file=None):
    import cProfile
    import getpass
    import time
    import os
    import pstats

    try:
        import StringIO as io
    except ImportError:
        import io

    if not profile_file:
        profile_file = os.path.join("./.profiling",
                                    "%s_%s_.log" % (getpass.getuser(), int(time.time())))

    profile_file = os.path.abspath(profile_file)
    try:
        os.makedirs(os.path.dirname(profile_file))
    except OSError:
        pass

    pr = cProfile.Profile()
    print("START Profiling")
    pr.enable()

    error = None
    try:
        yield
    except Exception as e:
        error = e
    pr.disable()

    s = io.StringIO()
    try:
        from pstats import SortKey
    except ImportError:
        print("END Profiling, saving into %s" % profile_file)
        try:
            ps = pstats.Stats(pr, stream=s).sort_stats('cumulative', 'cumtime')
        except KeyError:
            ps = pstats.Stats(pr, stream=s).sort_stats('cumulative')
    else:
        print("END Profiling, saving into %s" % profile_file)
        sortby = SortKey.CUMULATIVE
        ps = pstats.Stats(pr, stream=s).sort_stats(sortby)

    ps.print_stats()
    with open(profile_file, 'w') as fd:
        fd.write(s.getvalue())

    if error:
        raise error
