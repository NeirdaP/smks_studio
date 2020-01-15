from __future__ import print_function


double_quote_token = "__double_quote__"


def load_source_as_module(source, module_name, import_it=True):
    import sys
    import os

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
        module = imp.load_source(module_name, source)

    if import_it:
        path = os.path.dirname(source)
        if path not in sys.path:
            sys.path.append(path)
        sys.modules[module_name] = module
    return module


def parse_arguments():
    import sys
    import argparse

    parser = argparse.ArgumentParser(
        description='Muster Worker'
    )

    parser.add_argument(
        '-H', '--host', dest='host', help='Server Host address'
    )
    parser.add_argument(
        '-P', '--port', dest='port', help='Server Port number'
    )
    parser.add_argument(
        '-u', '--username', default='supamonkuser', dest='username', help='Muster Session Login'
    )
    parser.add_argument(
        '-p', '--password', default='supamonk09,', dest='password', help='Muster Session Password'
    )
    parser.add_argument(
        '-args', '--args', default='[]', dest='args', help='Muster Session Password'
    )
    parser.add_argument(
        '-kwargs', '--kwargs', default='{}', dest='kwargs', help='Muster Session Password'
    )
    parser.add_argument(
        'script', help='Script to execute, should have a "main" function'
    )

    try:
        return parser.parse_known_args(sys.argv[1:])
    except argparse.ArgumentError:
        sys.stderr.write(sys.argv)
        sys.stderr.write('\n')
        sys.stderr.write(parser.format_help())
        exit(-1)


def get_session(host, port, username, password):
    import sys
    import MClientAPI
    import MTemplateAPI

    err = MClientAPI.InitializeLibrary("")
    if err.getErrorCode() != 0:
        raise RuntimeError(err.getDescription())
    session = MClientAPI.InitializeSession()

    address = str(host)
    port = int(port)

    err = MClientAPI.Connect(session, address, port)
    if err.getErrorCode() != 0:
        raise RuntimeError(err.getDescription())

    username, password = str(username), str(password)
    err = MClientAPI.Authenticate(session, username, password)
    if err.getErrorCode() != 0:
        raise RuntimeError(err.getDescription())
    sys.stdout.flush()
    return session


if __name__ == '__main__':
    import os
    import sys
    import json
    import MClientAPI
    import MTemplateAPI

    values, remaining = parse_arguments()
    session = get_session(values.host, values.port, values.username, values.password)
    args, kwargs = json.loads(values.args.replace(double_quote_token, '"')), \
                   json.loads(values.kwargs.replace(double_quote_token, '"'))
    load_source_as_module(values.script, os.path.splitext(os.path.basename(values.script))[0], False)\
        .main(session, MClientAPI, MTemplateAPI, *args, **kwargs)
    MClientAPI.Disconnect(session)
    MClientAPI.ShutdownLibrary()
