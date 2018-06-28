'''




'''

raise Exception('OBSOLETE MODULE '+__name__)


def print_scene(vray, params=True, settings=False, links=True, name_filters=[]):
    nodes = []
    for plugin in vray.utils.findByType("*"):
        try:
            plugin.type()
        except:
            print('ERROR READING PLUGIN', plugin.name())
            continue

        if not settings and plugin.type().lower().startswith('setting'):
            continue

        if name_filters:
            passed = False
            for nf in name_filters:
                if nf in plugin.name():
                    passed = True
                    break
            if not passed:
                continue

        nodes.append((plugin.type(), plugin.name(), plugin))

    lt = None
    for t, n, p in sorted(nodes):
        if t != lt:
            print('#-------------------------------------------', t)
            lt = t
        print(' -%s'%(n,))
        if params:
            pp = vray.utils.getPluginParams(p, True)
            for ppn in sorted(pp.keys()):
                print('    %s=%r'%(ppn, str(pp[ppn])[:100]))
        elif links:
            pp = vray.utils.getPluginParams(p, True)
            for ppn in sorted(pp.keys()):
                v = pp[ppn]
                if isinstance(v, vray.utils.Plugin):
                    print('    %s->%s'%(ppn, v.name()))

