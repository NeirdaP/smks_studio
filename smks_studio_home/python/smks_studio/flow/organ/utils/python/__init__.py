'''



'''

import inspect


def is_valid_identifier(name):
    test = name+' = None'
    try:
        exec(test)
    except Exception:
        return False
    return True


def get_call_script(callable, imports=None, litteral_args=None, litteral_kwargs=None, *args, **kwargs):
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
    if imports is None:
        imports = []
    def_script = get_function_script(callable, imports)

    args_script = (litteral_args and [litteral_args] or [])+[ repr(i) for i in args ]
    kwargs_script = (litteral_kwargs and [litteral_kwargs] or [])+[ '%s=%r' % (k, v) for k, v in kwargs.items() ]
    arguments_scripts = ',\n\t'.join(args_script+kwargs_script)

    call_script = callable.__name__+'(\n\t'+arguments_scripts+'\n)'

    return def_script, call_script


def get_function_script(callable, imports=None):
    '''
    Same as get_call_script, but without the call to the function.
    '''
    if imports is None:
        imports = []
    import_script = '\n'.join([ 'import %s' % (module.__name__,) for module in imports ])+'\n'

    definition_script = inspect.getsource(callable)

    return import_script+definition_script

