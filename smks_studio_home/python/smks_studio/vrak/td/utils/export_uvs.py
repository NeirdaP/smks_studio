from vrak.entities._base_entities import Render, EntityWithTargets, Param
import os
import json


class ExportUV(Render, EntityWithTargets):

    targets = Param(None)
    filename = Param(None)

    @Render.exec_name
    def create_selector(self, exec_context):
        super(ExportUV, self).create_selector(exec_context)

    def get_nodes(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets)
        return plugins

    def cook(self, cook_context):
        if self.filename is None:
            raise ValueError('Please give a filename to export partitions')

        filename = self.filename.replace('\\', '/')
        filename = filename.replace('/_WORK_/', '/System/RVS/Repo/')

        dirname, basename = os.path.split(filename)

        if not os.path.exists(dirname):
            os.makedirs(dirname)

        partitions = {}
        nodes = self.get_nodes(cook_context)
        nb = len(nodes)
        for i,node in enumerate(nodes):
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
                    my_list = []
                    # print dir(channel[1][0])
                    for vec in channel[1]:
                        my_list.append([vec.x, vec.y, vec.z])
                    channel[0] = idx
                    channel[1] = my_list
                partitions[node.name()] = map_channels

        with open(filename, 'w') as f:
            json.dump(partitions, f, sort_keys=True, indent=4, ensure_ascii=True)

        cook_context.log('File saved :%s' % filename)
