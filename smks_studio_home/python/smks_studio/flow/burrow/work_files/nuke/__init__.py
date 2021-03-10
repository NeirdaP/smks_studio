# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.jobs.local_job import NukeLocalJob
from smks_studio.flow.common.file.nuke import NukeScript

from smks_studio.flow.common.jobs.worker.worker import FakeWorker

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


class BuildNukeWorkJob(NukeLocalJob):
    _work = flow.Parent(2)

    update = flow.BoolParam()
    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def get_nuke_exe(self):
        try:
            return self._work.file.nuke_edit._get_executable('')
        except:
            return super(BuildNukeWorkJob, self).get_nuke_exe()

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._work.build(self, worker)


class FakeNukeWorker(FakeWorker):
    pass


class NukeWork(Work):

    NODE_MARGINS = (10, 20)

    def __init__(self, parent, name):
        super(NukeWork, self).__init__(parent, name)
        self.default_width = 80  # cannot get real width due to batch mode
        self.default_height = 80  # cannot get real height due to batch mode

    def _injection_provider(self, slot_name, default_type):
        return NukeScript

    def get_build_work_job_type(self):
        return BuildNukeWorkJob

    def update_is_available(self):
        return True

    def create_read_nodes(self, worker, nuke, nodes, group_label, x, y, width, height, margins,
                          group_color=None, font_size=None):
        from smks_studio.utils import color

        backdrop = nuke.createNode('BackdropNode')
        backdrop['label'].setValue(group_label)
        backdrop['xpos'].setValue(x - margins[0] * 2)
        backdrop['ypos'].setValue(y)
        if font_size:
            backdrop['note_font_size'].setValue(font_size)
        if group_color:
            backdrop['tile_color'].setValue(color.hex_from_rgb(group_color))

        w = margins[0] * 4
        h = 0
        y = y + margins[1] + font_size
        for node in nodes:
            node['xpos'].setValue(x)
            node['ypos'].setValue(y)
            offset = (node.screenWidth() or width) + margins[0]
            x = x + offset
            w = w + offset
            h = max(height, (node.screenHeight() or height))
        backdrop['bdwidth'].setValue(w)
        backdrop['bdheight'].setValue(h + margins[1] * 2 + font_size)
        y = backdrop.ypos() + backdrop['bdheight'].getValue() + margins[1]
        return x, y

    def get_image_settings(self):
        return self._asset.get_settings().image.as_dict()

    def configure_nuke_script(self, worker):
        import nuke
        first, last = self._asset.montage.get_scene_range()
        image_settings = self.get_image_settings()

        project_format = '%d %d project_format' % (image_settings.get("width"), image_settings.get("height"))
        nuke.addFormat(project_format)
        nuke.root()["format"].setValue("project_format")
        nuke.root()["first_frame"].setValue(first)
        nuke.root()["last_frame"].setValue(last)
        return first, last

    def build(self, job, worker):
        # do what you want to get the value of parameters:
        import nuke  # @UnresolvedImport
        import os

        from smks_studio.flow.organ.organ_procs.nuke.smks_nodes import configure_write_node
        super(NukeWork, self).build(job, worker)

        comp = self.file
        comp_script = comp.path().replace('\\', '/')
        is_update = job.update.get()

        worker.set_progress(0, 100, 'Initializing Compo.')

        if os.path.exists(comp_script) and is_update:
            nuke.scriptOpen(comp_script)
        else:
            try:
                os.makedirs(os.path.dirname(comp_script))
            except OSError:
                pass
            nuke.scriptSave(comp_script)

        first, last = self.configure_nuke_script(worker)
        nodes = dict()
        all_nodes = nuke.allNodes("Read")

        origin_pos = [0, 0]

        if all_nodes:
            origin_pos[0] = min(node['xpos'].getValue() for node in all_nodes) \
                            + self.default_width
            origin_pos[1] = max(node['ypos'].getValue() for node in all_nodes) \
                            + self.default_height * 2

        max_inputs = len(self._task.inputs)
        max_y = origin_pos[1]
        for i, input in enumerate(self._task.inputs.mapped_items()):
            job.set_progress(10 + (i/max_inputs) * 75, 100, "Handle input %s" % input.file_path())
            pos = list(origin_pos)
            self._ingest_input(worker, input, is_update, first, last, nodes, pos)
            origin_pos[0] = max(origin_pos[0], pos[0]) + self.NODE_MARGINS[0]
            max_y = max(max_y, pos[1])

        if not nuke.toNode("Out"):
            w = nuke.nodes.Write(name="Out")
            configure_write_node(w)
            v = nuke.nodes.Viewer(name="Viewer")
            v.setInput(0, w)
            if nodes:
                w.setInput(0, list(nodes.values())[-1][-1])
            w['ypos'].setValue(max_y + self.NODE_MARGINS[0] * 4)
            v['ypos'].setValue(max_y + self.NODE_MARGINS[0] * 8)

        job.set_progress(75, 100, "Saving")
        nuke.scriptSave(comp_script.replace('\\', '/'))
        if job.do_publish.get():
            job.set_progress(80, 100, "Publishing")
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())

    def get_read_file_patterns(self, input):
        result = dict()
        products = input.folder.products()
        for product in products.values():
            frame_path = product[1]
            image = frame_path.rsplit('.', 3)
            if len(image) < 3:
                continue
            base = '.'.join(image[:-2])
            pattern = '.'.join([base, '#' * len(image[-2]), image[-1]]).replace('\\', '/')
            name = product[0].split('.', 1)[0]
            result[name] = result.get(name, []) + [pattern]
        return result

    def _ingest_input(self, worker, input, is_update, first_frame, last_frame, nodes, origin_pos):
        import nuke
        from smks_studio.utils.file import is_image
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput, VersionableInput
        from smks_studio.flow.supa_nexus.dpa.file.product import BaseProduct
        from smks_studio.flow.burrow.products.images.render import RenderProduct
        from smks_studio.flow.organ.organ_procs.nuke.smks_nodes import configure_write_node

        input_path = input.file_path()
        enabled = input.enabled.get()

        if isinstance(input, ProductRefInput):
            input = input.product.get()

        if isinstance(input, BaseProduct) or isinstance(input, VersionableInput):
            if enabled and isinstance(input, RenderProduct):
                worker.message("Computing %r" % input)
                read_file_patterns = self.get_read_file_patterns(input)
                for key, patterns in read_file_patterns.items():
                    created_nodes = []
                    for pattern in patterns:
                        worker.message("Add Read Node %r" % pattern)
                        r = nuke.nodes.Read(file=pattern)
                        r['first'].setValue(first_frame)
                        r['last'].setValue(last_frame)
                        created_nodes.append(r)
                    nodes[key] = created_nodes
        x, y = origin_pos[0], origin_pos[1]

        font_size = 32
        for i, item in enumerate(nodes.items()):
            key, nodes_list = item
            x = origin_pos[0]
            key = key.replace('_', ' ')
            r, g, b = 20, 30, 125
            if len(key) > 3:
                r, g, b = 30 + ord(key[-1]) * 2 % 150, \
                          60 + ord(key[i - 4]) * 3 % 150, \
                          90 + ord(key[i - 6]) * 4 % 150

            x, y = self.create_read_nodes(worker, nuke, nodes_list, key, x, y,
                                          self.default_width, self.default_height,
                                          self.NODE_MARGINS,
                                          (r, g, b), font_size)
        origin_pos[0], origin_pos[1] = x, y
