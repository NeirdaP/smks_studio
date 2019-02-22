from vrak.entities.vrak_entities.render import _Render, Param
import os
import fnmatch
import json

class ExportUV(_Render):

    shapes = Param(None)
    filename = Param(None)

    def get_nodes(self, cook_context, patterns):

        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(patterns)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
            return plugins

    def cook(self, cook_context):
        if self.filename is None:
            raise ValueError('Please give a filename to export partitions')

        filename = self.filename.replace('\\', '/')
        filename = filename.replace('/_WORK_/', '/System/RVS/Repo/')

        dirname, basename = os.path.split(filename)

        if not os.path.exists(dirname):
            os.makedirs(dirname)

        shapes = self.shapes
        if not shapes:
            cook_context.log('No shape set. Aborting...')
            return

        partitions = {}
        nodes = self.get_nodes(cook_context, shapes)
        nb = len(nodes)
        for i,node in enumerate(nodes):
            cook_context.log('Exporting partitions %s/%s %s'%(i, nb, node.name()))
            partitions[node.name()] = None
            geom = node.get('geometry')
            if geom.has('map_channels'):
                map_channels = geom.get('map_channels')

                map_channels_names = geom.get('map_channels_names')
                print map_channels_names

                if len(map_channels) != len(map_channels_names):
                    raise ValueError('invalid map channel names')

                for i, channel in enumerate(map_channels):
                    print ('new channel\n'+map_channels_names[i])
                    tokens = map_channels_names[i].split('UVChannel_')
                    idx = channel[0] # by default, no redirection
                    try:
                        idx = int(tokens[-1]) # use map channelscoming from 3dsmax to reconnect uv sets
                    except ValueError:
                        pass

                    print('idx = ' + str(idx))
                    cook_context.log('Exporting uv channel %i'%channel[0])
                    my_list = []
                    # print dir(channel[1][0])
                    for vec in channel[1]:
                        my_list.append([vec.x, vec.y, vec.z])
                    channel[0] = idx
                    channel[1] = my_list
                partitions[node.name()] = map_channels

        with open(filename, 'w') as f:
            json.dump(partitions, f, sort_keys=True, indent=4, ensure_ascii=True)

        cook_context.log('File saved :%s'%filename)