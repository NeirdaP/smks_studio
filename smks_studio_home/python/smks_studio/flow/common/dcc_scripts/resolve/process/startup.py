import sys


def generic_init():
    from smks_studio.utils.python.install_env import install_maya_python_environment
    install_maya_python_environment()

    from smks_studio.flow.common.dcc_scripts.resolve.process.kabaret_session import \
        install_kabaret_client
    from smks_studio.flow.common.dcc_scripts.resolve.utils import install_resolve_api

    install_resolve_api()

    install_kabaret_client()


def main(*args):
    from smks_studio.flow.common.dcc_scripts.resolve.process.kabaret_session import \
        SESSION
    generic_init()
    SESSION.load_context()


if __name__ == '__main__':
    main(sys.argv)
