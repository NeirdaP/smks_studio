import os, sys

import logging
logger = logging.getLogger("stax_app_template_redirection")
logger.info('---------STAX APP TEMPLATE IMPORT ------------')
logger.info('---------STAX APP TEMPLATE IMPORT ------------')
logger.info('---------STAX APP TEMPLATE IMPORT ------------')
logger.info('---------STAX APP TEMPLATE IMPORT ------------')
logger.info('---------STAX APP TEMPLATE IMPORT ------------')
logger.info('---------STAX APP TEMPLATE IMPORT ------------')
logger.info('---------STAX APP TEMPLATE IMPORT ------------')
print('------------ STAX APP TEMPLATE IMPORT ------------')
print('------------ STAX APP TEMPLATE IMPORT ------------')
print('------------ STAX APP TEMPLATE IMPORT ------------')
print('------------ STAX APP TEMPLATE IMPORT ------------')
print('------------ STAX APP TEMPLATE IMPORT ------------')


def install_stax():
    try:
        import stax
    except ImportError:
        pass
    else:
        return
        
    STAX_REPO_PATH = os.environ.get('STAX_REPO_PATH')
    if not STAX_REPO_PATH:
        raise Exception(
            'Could not find STAX_REPO_PATH env var, please configure before launch.'
        )
    if not os.path.exists(STAX_REPO_PATH):
        raise Exception(
            'The STAX_REPO_PATH env var points to unexisting folder "%s", please configure before launch.'%(
                STAX_REPO_PATH
            )
        )

    stax_python_path = os.path.normpath(
        os.path.join(
            STAX_REPO_PATH, 'python'
        )
    )
    if not stax_python_path in sys.path:
        sys.path.append(stax_python_path)

def register():
    install_stax()
    import stax
    stax.register()

def unregister():
    install_stax()
    import stax
    stax.unregister()