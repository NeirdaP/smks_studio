import time
import sys
import traceback
import logging

if __name__ == '__main__':
    try:
        import maya.cmds
    except ImportError:
        traceback.print_exc()
        exit(1)

    logger = logging.getLogger('kabaret.entorgan')
    logging.debug("Execution of %r at time: %r\n\n" % (sys.argv, time.ctime(time.time())))
    logging.debug("=" * 15)
    try:
        sys.argv = sys.argv[1:]
        exec(open(sys.argv[0]).read())
    except Exception:
        logging.debug("=" * 4 + " Error " + "=" * 4)
        traceback.print_exc()
        logging.debug("=" * 15 + '\n')
        exit(1)
    else:
        logging.debug("Done without error at time: %r" % time.ctime(time.time()))
        logging.debug("=" * 15 + '\n')
        exit(0)
