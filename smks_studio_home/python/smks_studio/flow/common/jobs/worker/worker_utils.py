# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging


def install_smks_studio():
    import os
    import sys
    try:
        import smks_studio
    except ImportError:
        try:
            smks_studio_home = os.environ['SMKS_STUDIO_HOME']
        except KeyError:
            raise Exception('Could not find SMKS_STUDIO_HOME environment variable.')
        else:
            if not os.path.exists(smks_studio_home):
                raise Exception(
                    'Invalid SMKS_STUDIO_HOME environment variable value,'
                    ' path %r does not exists.' % (smks_studio_home,)
                )
            sys.path.append(smks_studio_home)

    import third_party
    third_party.install_smks_core()


def install_maya_tools():
    import os
    import sys

    tools_root = os.environ.get("SUPA_TOOLS_ROOT")

    logger = logging.getLogger('kabaret.smks_studio.maya')
    logger.info("Prepare Supa Tools from {}".format(tools_root))

    logger.info("Installing Supa Tools")
    if not tools_root or not os.path.exists(os.path.join(tools_root, 'supa_tools_install.py')):
        logger.error('{} does not have supa_tools_install.py file'.format(tools_root))
        return

    if tools_root is not None and tools_root not in sys.path:
        sys.path.append(tools_root)

    try:
        import supa_tools_install
    except ImportError:
        logger.warning("Cannot install Maya tools from {}".format(tools_root))
