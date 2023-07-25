# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import logging

from kabaret import flow

from ..file.file import Folder
from smks_studio.flow.common.action.images import PDPlayer
from smks_studio.flow.common.action.video import ConvertVideoAction, ConvertVideo

from .image import InputSpaceChoice, DeliverySpaceChoice, ColorSpaceConvertAction
from .krita import KritaDocument


class FolderReview(KritaDocument):

    _folder = flow.Parent(1)

    def path_dirname(self):
        directory_name = os.path.basename(self._folder.path()) + "_review"
        return os.path.join(os.path.dirname(self._folder.path()), directory_name)

    def inputs(self):
        return [self._folder.path()]

    def output(self):
        return os.path.join(self._folder.reviews.path(), 'review')


class ReviewsFolder(Folder):

    _folder = flow.Parent(1)
    open = flow.Child(PDPlayer)

    def path_dirname(self):
        return os.path.dirname(self._folder.path())

    def get_first_frame_full_path(self):
        if not os.path.isdir(self.path()):
            return ''
        last = sorted(os.listdir(self.path()))[-1]
        folder = os.path.join(self.path(), last)
        return folder


class ExportInputSpaceChoice(InputSpaceChoice):

    def choices(self):
        return [''] + super(ExportInputSpaceChoice, self).choices()

    @classmethod
    def default(cls):
        return ''


class ExportOutputSpaceChoice(DeliverySpaceChoice):

    def choices(self):
        return [''] + super(ExportOutputSpaceChoice, self).choices()

    @classmethod
    def default(cls):
        return ''


class ColorspaceConfig(flow.Object):
    config = flow.Param(ColorSpaceConvertAction.DEFAULT_CONFIG).ui(editor='path', mode='r')
    input_space = flow.Param(ExportInputSpaceChoice.default(), ExportInputSpaceChoice)
    output_space = flow.Param(ExportOutputSpaceChoice.default(), ExportOutputSpaceChoice)


class ExportSequenceAction(ConvertVideoAction):
    """
    Export the folder into a video
    """

    _folder = flow.Parent()  # type: ReviewableFolder

    colorspace = flow.Child(ColorspaceConfig)

    def source_path(self):
        return self._folder.path()

    def get_sequence_info(self):
        product = self._folder.default_product()
        path = self.source_path()
        preset = self.conversion_preset.get_preset()
        if preset:
            frame_rate = preset.frame_rate.get()
        else:
            frame_rate = 25
        return ConvertVideo.get_sequence_info(path, frame_rate, product[2], product[3])

    def get_images_product(self):
        return self._folder.default_product()

    def get_buttons(self):
        buttons = super(ExportSequenceAction, self).get_buttons()
        product = self._folder.default_product()
        if product:
            source_path = os.path.dirname(product[0])
            self.message.set("Convert {}:".format(source_path))
        else:
            self.set_error_message("Cannot find any images !")
            return [self.CANCEL]
        return buttons

    def _get_command_args(self, button):
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern, get_sequence_glob_pattern
        from datetime import datetime
        import glob

        export_path = os.path.join(self.export_path.get(), datetime.now().strftime("Export_%y_%m_%d__%H_%M"),
                                   self.export_name.get())
        preset = self.conversion_preset.get_preset()

        if preset:
            parameters = preset.get_parameters()
        else:
            parameters = dict()

        product = self.get_images_product()
        source_pattern = get_sequence_glob_pattern(product[1])
        images = glob.glob(source_pattern)

        start = product[2]
        duration = product[3] - product[2]
        working_dir = os.path.dirname(source_pattern)
        if len(images) >= duration:
            source_pattern = get_ffmpeg_sequence_pattern(product[1])
            args = ConvertVideo.build_sequence_conversion_command_args(source_pattern, start,
                                                                       export_path,
                                                                       duration=duration,
                                                                       verbose=self.verbose.get(),
                                                                       working_directory=working_dir,
                                                                       **parameters)
        else:
            sequences = []
            for image in sorted(images):
                sequences.append(dict(
                    path=image, images_start=None, duration=1,
                    still_frame=True
                ))
            args = ConvertVideo.build_multi_sequences_conversion_command_args(sequences, export_path,
                                                                              duration=duration,
                                                                              verbose=self.verbose.get(),
                                                                              working_directory=working_dir,
                                                                              **parameters)

        logging.getLogger('kabaret.organ.file').debug(repr(args))
        return args

    def color_spaced_run(self):
        import subprocess
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern, get_sequence_glob_pattern
        from datetime import datetime
        import tempfile
        import glob

        export_converted_path = tempfile.mkdtemp()
        environ = os.environ.copy()
        environ["OCIO"] = self.colorspace.config.get().replace('\\', '/')

        export_path = os.path.join(self.export_path.get(), datetime.now().strftime("Export_%y_%m_%d__%H_%M"),
                                   self.export_name.get())
        preset = self.conversion_preset.get_preset()

        if preset:
            parameters = preset.get_parameters()
        else:
            parameters = dict()

        product = self._folder.default_product()
        source_path = get_ffmpeg_sequence_pattern(product[1])
        glob_path = get_sequence_glob_pattern(product[1])
        converted_source_path = os.path.join(export_converted_path, os.path.basename(source_path))
        start = product[2]
        duration = product[3] - product[2]
        images = glob.glob(glob_path)

        ColorSpaceConvertAction.export_files(images, export_converted_path,
                                       self.colorspace.input_space.get(),
                                       self.colorspace.output_space.get(), environ)
        images = glob.glob(os.path.join(export_converted_path, os.path.basename(glob_path)))
        working_dir = export_converted_path

        if len(images) >= duration:
            args = ConvertVideo.build_sequence_conversion_command_args(converted_source_path, start,
                                                                       export_path,
                                                                       duration=duration,
                                                                       verbose=self.verbose.get(),
                                                                       working_directory=working_dir,
                                                                       **parameters)
        else:
            sequences = []
            for image in sorted(images):
                sequences.append(dict(
                    path=image, images_start=None, duration=1,
                    still_frame=True
                ))
            args = ConvertVideo.build_multi_sequences_conversion_command_args(sequences, export_path,
                                                                              duration=duration,
                                                                              verbose=self.verbose.get(),
                                                                              working_directory=working_dir,
                                                                              **parameters)

        logging.getLogger('kabaret.organ.file').debug(repr(args))

        command_args = ['start', 'cmd', '/K'] + args  # use /K instead of /C to keep shell open ?

        popen = subprocess.Popen(command_args, shell=True, env=environ)
        popen.wait()
        # shutil.rmtree(export_converted_path)

    def run(self, button):
        import subprocess
        import threading

        if button in [self.CANCEL, self.FAIL]:
            return

        if '<' in self.export_name.get() or '>' in self.export_name.get():
            self.message.set("<font color='#F05656'>Please set a valid filename !</font>")
            return self.get_result(close=False)

        self.message.set('Running the %s.' % (self.EDITOR_NAME,))

        if self.colorspace.input_space.get() and self.colorspace.output_space.get():
            threading.Thread(target=self.color_spaced_run).start()
            return
        command_args = self._get_command_args(button)
        command_args = ['start', 'cmd', '/K'] + command_args  # use /K instead of /C to keep shell open ?

        product = self.get_images_product()
        source_directory = os.path.dirname(product[1])
        popen = subprocess.Popen(command_args, shell=True, env=os.environ, cwd=source_directory)
        if self.TRACK_PROCESS:
            self.popen = popen


class ReviewableFolder(Folder):
    """
    Folder planned for reviewing some images
    It stores some information to know how to read these images
    """

    review = flow.Child(FolderReview)
    reviews = flow.Child(ReviewsFolder)
    export = flow.Child(ExportSequenceAction)
    _products_info = flow.Param({})

    def get_edit_action(self):
        return self.explore

    def make_key_from_layer(self, layer_name):
        prefix = self.name()

        key = layer_name.split(prefix, 1)[-1]
        if not key:
            key = prefix
        if key.startswith('.'):
            key = key[1:]
        return key

    def copy_to(self, dst_folder, start=-1, end=-1):
        try:  # Tweak to remove old file.json module
            os.remove(os.path.join(os.path.dirname(__file__), 'json.pyc'))
        except:
            pass

        import shutil
        import json
        from smks_studio.utils.file import is_image, is_audio, get_frame_id

        read_path = self.get_direct_read_path()

        print("Copying %s to %s" % (read_path, dst_folder))
        for root, folder, files in os.walk(read_path):
            for file in sorted(files):
                if is_audio(file):
                    file = os.path.join(root, file)
                    dst = os.path.join(dst_folder, os.path.relpath(file, read_path))
                    shutil.copyfile(file, dst)
                if file.endswith('.meta'):
                    file = os.path.join(root, file)
                    dst = os.path.join(dst_folder, os.path.relpath(file, read_path))
                    with open(file) as fp:
                        data = json.load(fp)
                        if start > 0 and end > 0:
                            frame_data = data.get("frame_data", dict())
                            original_start = min((int(frame) for frame in frame_data))
                            frame_data = dict((frame, f_data) for frame, f_data in frame_data.items() if start < int(frame) < end)
                            data["frame_data"] = frame_data
                            sounds = data.get("sounds", [])
                            data["sounds"] = []
                            for sound in sounds:
                                if start <= float(sound["offset"]+original_start) < end:
                                    print(start, float(sound["offset"] + original_start), end, sound)
                                    sound["offset"] -= (start-original_start)
                                    data["sounds"].append(sound)
                            data["frame_count"] = (end-start) + 1
                            data["end"] = end
                            data["start"] = start

                    print("COPY metadata %s" % data)
                    with open(dst, 'w') as fp:
                        json.dump(data, fp)
                elif is_image(file):
                    frame = get_frame_id(file)
                    if 0 <= frame < start:
                        continue
                    if 0 <= end < frame:
                        continue
                    print("COPY Frame %s %s" % (file, frame))
                    file = os.path.join(root, file)
                    dst = os.path.join(dst_folder, os.path.relpath(file, read_path))
                    shutil.copyfile(file, dst)

    @classmethod
    def list_folder(cls, folder):
        from smks_studio.utils.file import is_image
        items = sorted([file for file in os.listdir(folder) if is_image(file)])
        sub_files = (os.path.join(folder, sub_file) for sub_file in items if not sub_file.startswith('.'))
        return [sub_file for sub_file in sub_files if os.path.isfile(sub_file) and os.stat(sub_file).st_size > 5000]

    @classmethod
    def list_folders(cls, root):
        items = sorted(os.listdir(root))
        sub_folders = (os.path.join(root, sub_file) for sub_file in items if not sub_file.startswith('.'))
        files = []
        for folder in sub_folders:
            if os.path.isdir(folder):
                try:
                    files += cls.list_folder(folder)
                except OSError as e:
                    logging.getLogger("kabaret.smks_studio.folder").warning("Cannot read {}: {}".format(folder, e))
        return files

    def invalid_frames(self, version='VALID'):
        from smks_studio.utils.file import is_image, file_size
        from smks_studio.flow.common.file import seq_matcher

        files = []
        vs_system = self.root().project().versioning_system()
        root = vs_system.get_path(self, version=version, in_repo=False)

        items = os.listdir(root)
        if not items:
            raise Exception("No images found")

        for item in items:
            if item.startswith('.'):
                continue
            file = os.path.join(root, item)
            if os.path.isdir(file):
                files = self.list_folders(root)
            elif os.path.isfile(file):
                files = self.list_folder(root)
            break

        matcher = seq_matcher()
        frames = []
        invalid = []

        total_size = 0

        for i, file in enumerate(sorted(files)):
            if is_image(file):
                size = file_size(file)
                if size < 10000:
                    continue
                if i > 5:
                    average_size = total_size / (i+1)
                    if size < average_size * 0.5:
                        continue
                total_size += size
                match = matcher.search(file)
                if match:
                    frame = int(match.group(2))
                    frames.append(frame)

        if not frames:
            raise RuntimeError("Cannot find any images/frames")

        frames = sorted(frames)
        for i in range(len(frames)-1):
            for j in range(frames[i]+1, frames[i+1]):
                invalid.append(j)
        return invalid

    def update_products_list(self, version=None, ensure_version=True):
        import math
        from smks_studio.utils.file import is_image, file_size
        from smks_studio.flow.common.file import seq_matcher
        from collections import OrderedDict

        products = OrderedDict()
        files = []

        vs_system = self.root().project().versioning_system()
        if not version:
            root = self.get_direct_read_path()
        else:
            root = self.get_version_path(version=version)
        items = []

        try:
            items = os.listdir(root)
            if not items:
                raise Exception("No images found")
        except Exception as e:
            print(e)
            root = self.path()
            items = os.listdir(root)

        for item in items:
            if item.startswith('.'):
                continue
            file = os.path.join(root, item)
            if os.path.isdir(file):
                files = self.list_folders(root)
            elif os.path.isfile(file):
                files = self.list_folder(root)
            break

        matcher = seq_matcher()
        frames = []
        warnings = []

        sizes = []

        for i, file in enumerate(sorted(files)):
            basename = os.path.basename(file)
            if is_image(file):
                match = matcher.search(file)
                if not match:
                    continue
                size = file_size(file)
                if size < 1000:
                    warnings.append("%s weights %sKo !" % (file, size / 1000))
                else:
                    sizes.append(size)
                if i > 5:
                    average_size = sum(sizes) / (i + 1)
                    variance = math.sqrt(
                        sum(pow(size - average_size, 2) for size in sizes) / (i + 1))
                    if size + variance < average_size * 0.25:
                        warnings.append("%s weights %sKo !" % (file, size / 1000))
                basename = basename.split(match.group(), 1)[0]
                frame = int(match.group(2))
                key = self.make_key_from_layer(basename)
                frames.append(frame)
                if key not in products:
                    products[key] = (basename, file, frame, frame, self.oid())
                else:
                    product = products[key]
                    products[key] = (basename, product[1], min(frame, product[2]), max(frame, product[3]), self.oid())
            else:
                key = self.make_key_from_layer(basename)
                products[key] = (basename, file, -1, -1, self.oid())

        if not version or version == "VALID":
            self._products_info.set(products)

        frames = sorted(frames)
        for i in range(len(frames)-1):
            for j in range(frames[i]+1, frames[i+1]):
                warnings.append("frame %s is missing" % j)

        if warnings:
            logging.getLogger("kabaret.smks_studio.image").warning(
                "Some images of %s are suspect !\n\t-%s" % (self.path(), "\n\t-".join(warnings))
            )

        return products

    def has_products(self):
        vs_system = self.root().project()
        root = vs_system.get_direct_read_path(self)
        if not os.path.isdir(root):
            return False
        return len(os.listdir(root)) > 1

    def match_products(self, paths):
        from smks_studio.flow.common.file import seq_matcher

        matcher = seq_matcher()
        paths_corresponding = dict()
        for path in sorted(paths):
            basename = os.path.basename(path)
            if not path.endswith('mov') and not path.endswith('avi'):
                match = matcher.search(path)
                if match:
                    basename = basename.split(match.group(), 1)[0]
            if basename not in paths_corresponding:
                paths_corresponding[basename] = path

        result = dict([(path, '') for path in paths])
        for product in self.products(update=True):
            if product[0] in paths_corresponding:
                result[paths_corresponding[product[0]]] = product[1]
        return result

    def default_product(self, direct_path=False, force_update=False, version=None):
        """
        :return: [layer_name, first_frame_path, start, end, oid]
        """

        products = self._products_info.get()
        if not products or force_update or version:
            try:
                products = self.update_products_list(version)
            except Exception as e:
                print(e)
                return []

        default_layers = ('Render_RGB', 'rgb', 'rgba', 'beauty')
        render_layer = ''
        render_layers = list(products.keys())

        if not render_layers:
            return None

        for default_layer in default_layers:
            if default_layer in render_layers:
                render_layer = default_layer
                break

        for layer in render_layers:
            # Tweak to get layer "All", we should find a cleaner way but...
            # fuck it for now
            if '.rgba' in layer or layer.endswith("All"):
                render_layer = layer
                break
        if render_layer:
            product = products[render_layer]
        else:
            if render_layers:
                product = products[render_layers[0]]
            else:
                product = []

        if direct_path:
            vs_system = self.root().project()
            root = vs_system.get_direct_read_path(self)
            revision_root = os.path.abspath(vs_system.get_direct_read_path(self, revision_path=True))
            if root in product[1]:
                product[1] = product[1].replace(root, revision_root)
        return product

    def products(self, direct_path=False, update=False, ensure_version=True):
        """
        :return: dict of layer_name: [layer_name, first_frame_path, start, end, oid]
        """
        if not self._products_info.get() and update:
            try:
                self.update_products_list(ensure_version=ensure_version)
            except Exception as e:
                print(e)
                return dict()

        products = self._products_info.get()
        if direct_path:
            valid_root = os.path.abspath(self.get_direct_read_path(ensure_version=ensure_version))
            revision_root = os.path.abspath(self.get_direct_read_path(
                revision_path=True, ensure_version=ensure_version)
            )
            for key in products:
                product = products[key][1]
                if valid_root in product:
                    products[key][1] = product.replace(valid_root, revision_root)
        return products or dict()
