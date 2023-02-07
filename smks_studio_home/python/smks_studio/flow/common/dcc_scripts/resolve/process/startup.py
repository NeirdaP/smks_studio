import os
import tempfile
import sys


def generic_init():
    from smks_studio.utils.python.install_env import install_python_environment
    install_python_environment()

    from smks_studio.flow.common.dcc_scripts.resolve.process.kabaret_session import \
        install_kabaret_client
    from smks_studio.flow.common.dcc_scripts.resolve.utils import install_resolve_api

    install_resolve_api()

    return install_kabaret_client()


def main(*args):
    session = generic_init()
    with open(os.path.join(tempfile.gettempdir(), "resolve_id"), 'w') as fp:
        fp.write(str(os.getpid()))
    session.load_context()


if __name__ == '__main__':
    main(sys.argv)
