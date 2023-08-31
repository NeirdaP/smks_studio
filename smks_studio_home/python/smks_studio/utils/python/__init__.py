import fnmatch
import inspect
import contextlib
import sys
from types import ModuleType
import importlib

try:
    reload = importlib.reload
except (ImportError, AttributeError):  # not python 3
    pass


def _rreload_module(root, module, visited, exclude_pattern=""):
    module_name = module.__name__

    if module_name in visited:
        return

    if "built" in module_name:
        return

    print("/!\\ R-Reload of {} /!\\".format(module_name))

    visited[module_name] = None

    # reload all extern modules first
    for module_child_name in dir(module):
        if exclude_pattern:
            continue
        if any(fnmatch.fnmatch(module_child_name, p) for p in exclude_pattern.split(';')):
            continue
        module_child = getattr(module, module_child_name)
        ext_module = None
        ext_module_name = None

        if inspect.isclass(module_child):
            # get imported class to
            # reset them because reload() does not do that
            # and get its module to reload it too
            if module_child.__module__ == module_name:
                continue
            ext_module_name = module_child.__module__
            try:
                ext_module = sys.modules[ext_module_name]
            except KeyError:
                continue

        if isinstance(module_child, ModuleType):
            # do not reload sub_modules, reload it afterward (rreload do it)
            if not module_child.__name__.startswith(module.__name__):
                ext_module_name = module_child.__name__
                ext_module = module_child

        if ext_module and ext_module_name.startswith(root.__name__):
            _rreload_module(root, ext_module, visited)

    for module_child_name in dir(module):
        if exclude_pattern:
            continue
        if any(fnmatch.fnmatch(module_child_name, p) for p in exclude_pattern.split(';')):
            continue
        class_ = getattr(module, module_child_name)

        if not class_:
            continue

        if inspect.isclass(class_):
            # reset imported class because reload() does not do that
            extern_module_name = class_.__module__
            if extern_module_name == module_name:
                setattr(module, class_.__name__, None)
                print("\t\tClear {}".format(class_))
                del class_
            else:
                pass
                # if extern_module_name not in visited and '.' in extern_module_name:
                #     visited[extern_module_name] = None
                #     try:
                #         del sys.modules[extern_module_name]
                #     except KeyError:
                #         pass

    del sys.modules[module_name]


def rreload(module, exclude_pattern=""):
    """
    Reload recursively the given module
    :param str|ModuleType module: module to reload, can be a string or a ModuleType
    """
    import sys

    if module in sys.modules:
        module = sys.modules[module]
    if not module:
        return
    if any(fnmatch.fnmatch(module.__name__, p) for p in exclude_pattern.split(';')):
        return
    print("/!\\ Reload of %r /!\\" % module)

    to_reload = set()

    # List modules to reload
    parent_module = module.__name__ + '.'
    for k, sub_module in sys.modules.items():
        if sub_module and k.startswith(parent_module):
            if not fnmatch.fnmatch(sub_module.__name__, exclude_pattern):
                to_reload.add(sub_module.__name__)

    visited = dict()
    for sub_module in sorted(to_reload, key=lambda x: -len(x)):
        try:
            _rreload_module(module, sys.modules[sub_module], visited, exclude_pattern=exclude_pattern)
        except KeyError:
            print("\t{} is already cleared".format(sub_module))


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

    if module_name not in sys.modules:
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
    import logging

    try:
        import StringIO as io
    except ImportError:
        import io

    logger = logging.getLogger("smks_profiler")

    if not profile_file:
        profile_file = os.path.join("./.profiling", "%s_%s.log" % (getpass.getuser(), int(time.time())))
    elif not profile_file.endswith('.log'):
        profile_file += "_%s_%s.log" % (getpass.getuser(), int(time.time()))

    profile_file = os.path.abspath(profile_file)
    try:
        os.makedirs(os.path.dirname(profile_file))
    except OSError:
        pass

    pr = cProfile.Profile()
    logger.debug("START Profiling")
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
        logger.debug("END Profiling, saving into %s" % profile_file)
        try:
            ps = pstats.Stats(pr, stream=s).sort_stats('cumulative', 'cumtime')
        except KeyError:
            ps = pstats.Stats(pr, stream=s).sort_stats('cumulative')
    else:
        logger.debug("END Profiling, saving into %s" % profile_file)
        sortby = SortKey.CUMULATIVE
        ps = pstats.Stats(pr, stream=s).sort_stats(sortby)

    ps.print_stats()

    try:
        os.makedirs(os.path.dirname(profile_file))
    except OSError:
        pass
    with open(profile_file, 'w') as fd:
        fd.write(s.getvalue())

    if error:
        raise error


def get_python():
    import os
    python = sys.executable
    if "python" not in python:
        python = os.path.join(os.getenv("PYTHONDIR", "I:/bin/Python3KBR"), "python")
    return python
