import time
import sys
import traceback

try:
    import maya.cmds
except ImportError:
    traceback.print_exc()
    exit(1)

print "Execution of %r at time: %r\n\n" % (sys.argv, time.ctime(time.time()))
print "=" * 15
try:
    sys.argv = sys.argv[1:]
    execfile(sys.argv[0])
except Exception:
    print "=" * 4 + " Error " + "=" * 4
    traceback.print_exc()
    print "=" * 15 + '\n'
    exit(1)
else:
    print "Done without error at time: %r" % time.ctime(time.time())
    print "=" * 15 + '\n'
    exit(0)