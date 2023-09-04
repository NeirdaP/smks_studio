import json
import os
import logging
import shutil
import subprocess
import sys
import tempfile

from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_studio.utils.file import IMG_EXTS, find_frame_file, compute_frame_path

LOGGER = logging.getLogger("kabaret.smks_studio.image")


def default_subprocess_options():
    popen_kwargs = dict()
    if sys.platform == "win32":
        # This hides the console window if pythonw.exe is used
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        popen_kwargs["startupinfo"] = startupinfo
    return popen_kwargs


class InputSpaceChoice(flow.values.ChoiceValue):

    _settings = flow.Parent()

    @classmethod
    def default(cls):
        return "Output - sRGB"

    @classmethod
    def default_for_exr(cls):
        return "ACES - ACEScg"

    def choices(self):
        return [
            "",
            "ACES - ACES2065 - 1",
            "ACES - ACEScc",
            "ACES - ACEScct",
            "ACES - ACESproxy",
            "ACES - ACEScg",
            "Utility - Curve - Rec.1886",
            "Utility - Curve - Rec.2020",
            "Utility - Curve - Rec.709",
            "Utility - Curve - sRGB",
            "Utility - Linear - Adobe RGB",
            "Utility - Linear - Adobe Wide Gamut RGB",
            "Utility - Linear - P3 - D60",
            "Utility - Linear - P3 - D65",
            "Utility - Linear - P3 - DCI",
            "Utility - Linear - Rec.2020",
            "Utility - Linear - Rec.709",
            "Utility - Linear - sRGB",
            "Utility - Rec.2020 - Camera",
            "Utility - Rec.2020 - Display",
            "Utility - Rec.709 - Camera",
            "Utility - Rec.709 - Display",
            "Utility - XYZ - D60",
            "Utility - sRGB - Texture",
            "Utility - Raw",
            "Output - Rec.2020",
            "Output - Rec.709",
            "Output - sRGB",
        ]


class DeliverySpaceChoice(flow.values.ChoiceValue):

    _settings = flow.Parent()

    @classmethod
    def default(cls):
        return "ACES - ACEScg"

    def choices(self):

        return [
            "",
            "ACES - ACEScc",
            "ACES - ACEScct",
            "ACES - ACESproxy",
            "ACES - ACEScg",
            "Utility - Linear - Rec.709",
            "Utility - Linear - sRGB",
            "Utility - sRGB - Texture",
            "Utility - Raw",
            "Output - DCDM",
            "Output - P3-D60",
            "Output - P3D65",
            "Output - Rec.2020",
            "Output - Rec.709",
            "Output - Rec.709 (D60 sim.)",
            "Output - sRGB",
            "Output - sRGB (D60 sim.)",
            "Output - P3-D65 ST2084 (1000 nits)",
            "Output - P3D65 ST2084 (108 nits)",
            "Output - P3-D65 ST2084 (2000 nits)",
            "Output - P3-D65 ST2084 (4000 nits)",
            "Output - Rec.2020 HLG (1000 nits)",
            "Output - Rec.2020 ST2084 (1000 nits)",
            "Output - Rec.2020 ST2084 (2000 nits)",
            "Output - Rec.2020 ST2084 (4000 nits)",
        ]


class ImageConverter(object):

    EXE = r"I:\bin\OpenColorIO\bin\ocioconvert.exe"
    IINFO_EXE = r"I:\bin\OpenImageIO\bin\iinfo.exe"
    OIIO_EXE = r"I:\bin\OpenImageIO\bin\oiiotool.exe"
    EXIF_EXE = r"I:\bin\ExifTool\current\exiftool.exe"
    DEFAULT_CONFIG = r"P:\SYSTEM\OpenColorIO-Configs\aces_1.2\config.ocio"

    @classmethod
    def get_ocio(cls):
        local_ocio = "C:/software/OpenColorIO/bin"
        if not os.path.isfile(os.path.join(local_ocio, os.path.basename(cls.EXE))):
            if os.path.isdir(local_ocio):
                shutil.rmtree(os.path.dirname(local_ocio))
            try:
                os.makedirs(os.path.dirname(local_ocio))
                shutil.copytree(os.path.dirname(cls.EXE), local_ocio)
            except Exception as e:
                logging.getLogger("kabaret.smks_studio.image").warning(str(e))
                return cls.EXE
        return os.path.join(local_ocio, os.path.basename(cls.EXE))


    @classmethod
    def get_iinfo(cls):
        local_oiio = "C:/software/OpenImageIO/bin"
        if not os.path.isfile(os.path.join(local_oiio, os.path.basename(cls.OIIO_EXE))):
            if os.path.isdir(local_oiio):
                shutil.rmtree(os.path.dirname(local_oiio))
            try:
                os.makedirs(os.path.dirname(local_oiio))
                shutil.copytree(os.path.dirname(cls.OIIO_EXE), local_oiio)
            except Exception as e:
                logging.getLogger("kabaret.smks_studio.image").warning(str(e))
                return cls.OIIO_EXE
        return os.path.join(local_oiio, os.path.basename(cls.OIIO_EXE))


    @classmethod
    def get_oiio(cls):
        local_oiio = "C:/software/OpenImageIO/bin"
        if not os.path.isfile(os.path.join(local_oiio, os.path.basename(cls.OIIO_EXE))):
            if os.path.isdir(local_oiio):
                shutil.rmtree(os.path.dirname(local_oiio))
            try:
                os.makedirs(os.path.dirname(local_oiio))
                shutil.copytree(os.path.dirname(cls.OIIO_EXE), local_oiio)
            except Exception as e:
                logging.getLogger("kabaret.smks_studio.image").warning(str(e))
                return cls.OIIO_EXE
        return os.path.join(local_oiio, os.path.basename(cls.OIIO_EXE))

    @classmethod
    def get_exif(cls):
        local_exif = "C:/software/ExifTool/"
        local_exif_file = os.path.join(local_exif, os.path.basename(cls.EXIF_EXE))
        if not os.path.isfile(local_exif_file):
            if os.path.isdir(local_exif):
                shutil.rmtree(local_exif)
            try:
                os.makedirs(local_exif)
                shutil.copyfile(cls.EXIF_EXE, local_exif_file)
            except Exception as e:
                logging.getLogger("kabaret.smks_studio.image").warning(str(e))
                return cls.EXIF_EXE
        return local_exif_file

    @classmethod
    def get_metadata(cls, source_file, *tag_patterns):
        patterns = []
        for pattern in tag_patterns:
            patterns.append("-{}".format(pattern))
        result = subprocess.run(
            [cls.get_exif()] + patterns + ["-a", "-json", source_file],
            stderr=subprocess.PIPE, stdout=subprocess.PIPE,
            **default_subprocess_options()
        )
        error = result.stderr.decode("latin-1")
        if result.returncode != 0 and error:
            raise RuntimeError(error)
        return json.loads(result.stdout.decode("latin-1"))[0]

    @classmethod
    def get_exr_channels(cls, source_file):
        channels = []
        result = subprocess.run(
            [cls.get_exif(), "-*channels*", "-a", "-json", source_file],
            stderr=subprocess.PIPE, stdout=subprocess.PIPE,
            **default_subprocess_options()
        )
        result = json.loads(result.stdout.decode("latin-1"))[0]
        for key, value in result.items():
            if "color" in key.lower():
                channels = value
        return dict(
            ch.split(" ", 1) for ch in channels
        )

    @classmethod
    def get_color_space(cls, source_file):
        meta_data = cls.get_metadata(source_file, "*color_space*", "*colorspace*")
        for key, value in meta_data.items():
            if "color" in key.lower():
                return value
        if source_file.endswith('.png') or source_file.endswith(".jpg"):
            return InputSpaceChoice.default()  # native colorspace for PNG
        if source_file.endswith('.exr'):
            return InputSpaceChoice.default_for_exr()  # native colorspace for EXR for now
        raise RuntimeError("Cannot find colorspace in metadata of {}".format(source_file))

    @classmethod
    def convert_color(
        cls, source_file, destination_file, input_space, output_space, environ=None,
        layer=None, frames=None
    ):
        """
        Call ocioconvert to change the colorspace of given file
        This method assumes that destination folder exists
        :param source_file:
        :param destination_file:
        :param str input_space: OCIO config name, can be empty, then it will be detected and returned
        :param str output_space: OCIO config name
        :param str layer: TODO: extract specific layer
        :param None|tuple[int, int] frames:
        :param dict environ:
        """
        tmp_img = ""
        if not environ:
            environ = os.environ.copy()
        if not os.path.isfile(environ.get("OCIO", "null.ocio")):
            environ["OCIO"] = cls.DEFAULT_CONFIG.replace('\\', '/')

        if not input_space:
            if "%0" in source_file:
                frame = find_frame_file(source_file)
                if not frame:
                    frame = source_file
            else:
                frame = source_file

            try:
                input_space = cls.get_color_space(frame)
            except RuntimeError:
                input_space = InputSpaceChoice.default()
                LOGGER.debug("Cannot image colorspace of {}, use {}".format(
                    os.path.basename(source_file), input_space)
                )
            else:
                LOGGER.debug("Detect image colorspace of {}: {}".format(
                    os.path.basename(source_file), input_space)
                )
        elif input_space.endswith("RGB") and "-" not in input_space:
            input_space = InputSpaceChoice.default()

        source_args = []
        print("FRAMES", frames)
        if frames and frames[0] <= frames[1]:
            source_args.append("--frames")
            source_args.append("{}-{}".format(frames[0], frames[1]))
        if source_file.endswith("exr"):
            source_args += ["-i:ch=R,G,B", source_file]
        else:
            source_args += [source_file]

        if destination_file.endswith("png"):
            out_args = ["-o:type=uint16", destination_file]
        else:
            out_args = ["-o", destination_file]

        args = [cls.get_oiio()] + source_args \
                + ["--colorconvert", input_space, output_space] \
                + out_args
        LOGGER.debug("Convert {}".format(" ".join(args)))
        result = subprocess.run(
            args, env=environ,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            **default_subprocess_options()
        )

        if tmp_img and os.path.isfile(tmp_img):
            os.remove(tmp_img)

        out, err = result.stdout.decode(), result.stderr.decode()
        if "%0" in source_file:
            if frames and frames[0] <= frames[1]:
                destination_file = compute_frame_path(destination_file, frames[1])
            else:
                found_file = find_frame_file(destination_file)
                if not found_file:
                    raise RuntimeError("Cannot find image from pattern {}".format(destination_file))
                destination_file = found_file

        if not os.path.isfile(destination_file) or (result.returncode != 0 and err):
            error_msg = err.split("ERROR:", 1)[-1]
            error_msg = error_msg.split("Full command", 1)[0]
            LOGGER.debug(out + ':' + error_msg)
            if error_msg:
                raise RuntimeError("Cannot convert colorspace of {}:\n<bold>{}</bold>".format(source_file, error_msg))
        else:
            LOGGER.debug(out)
        return input_space

    @classmethod
    def convert_image(cls, source_file, destination_file, environ=None, layer=None):
        """
        Call ocioconvert to change the colorspace of given file
        This method assumes that destination folder exists
        :param source_file:
        :param destination_file:
        :param str layer: TODO: extract specific layer
        :param dict environ:
        """
        tmp_img = ""
        if not environ:
            environ = os.environ

        if source_file.endswith("exr"):
            tmp_img = tempfile.NamedTemporaryFile(suffix=".exr", delete=False).name
            args = [cls.get_oiio(), "-i:ch=R,G,B", source_file, "-o", tmp_img]
            subprocess.run(
                args, env=environ, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                **default_subprocess_options()
            )
            source_args = [tmp_img]
        else:
            source_args = [source_file]

        args = [cls.get_oiio()] + source_args + ["-o", destination_file]

        result = subprocess.run(
            args, env=environ, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            **default_subprocess_options()
        )

        if tmp_img and os.path.isfile(tmp_img):
            os.remove(tmp_img)

        out, err = result.stdout.decode(), result.stderr.decode()
        if not os.path.isfile(destination_file) or (result.returncode != 0 and err):
            error_msg = err.split("ERROR:", 1)[-1]
            error_msg = error_msg.split("Full command", 1)[0]
            LOGGER.debug(out + "\n" + error_msg)
            raise RuntimeError("Cannot convert colorspace of {}:\n<bold>{}</bold>".format(source_file, error_msg))
        else:
            LOGGER.debug(out)

    @classmethod
    def extract_channels(cls, source_file, destination_file, *channels):
        args = [
            cls.get_oiio(), "-i:ch={}".format(",".join(channels)), source_file,
            "-o", destination_file
        ]

        process = subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            **default_subprocess_options()
        )
        return_code = process.wait()
        out, err = process.stdout.read().decode(), process.stderr.read().decode()
        if return_code != 0 and err:
            raise RuntimeError("Cannot extract channels of %s:\n%s" % (source_file, err))
        else:
            print(out)


class ColorSpaceConvertAction(SmksAction):

    ICON = 'colorspace'

    EXE = r"I:\bin\OpenColorIO\bin\ocioconvert.exe"
    DEFAULT_CONFIG = r"P:\SYSTEM\OpenColorIO-Configs\aces_1.2\config.ocio"

    source = flow.Param('').ui(editor='path', mode='r', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')

    config = flow.Param(DEFAULT_CONFIG).ui(editor='path', mode='r')
    input_space = flow.Param(InputSpaceChoice.default(), InputSpaceChoice)
    output_space = flow.Param(DeliverySpaceChoice.default(), DeliverySpaceChoice)

    destination = flow.Param('').ui(editor='path', mode='w', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')

    OK = 'Convert'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Utility for running maketx:")
        return super(ColorSpaceConvertAction, self).get_buttons()

    @classmethod
    def convert_color(cls, source_file, destination_file, input_space, output_space, environ):
        """
        Call ocioconvert to change the colorspace of given file
        This method assumes that destination folder exists
        :param source_file:
        :param destination_file:
        :param str input_space: OCIO config name
        :param str output_space: OCIO config name
        :param dict environ:
        """
        process = subprocess.Popen(["cmd", "/C", cls.EXE, source_file, input_space,
                                    destination_file, output_space],
                                  env=environ, shell=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE)
        return_code = process.wait()
        out, err = process.stdout.read().decode(), process.stderr.read().decode()
        if return_code != 0 and err:
            raise RuntimeError("Cannot convert colorspace of %s:\n%s" % (source_file, err))

    @classmethod
    def export(cls, source, destination_path, input_space, output_space, environ):
        """
        Call ocioconvert to change the colorspace of given file. If a folder is given, then all images
        of this folder are converted and saved into destination_path
        If destination_path does not exist, it will create it
        If destination files exist, it will update only if they are older than sources
        :param str source:
        :param str destination_path:
        :param str input_space: OCIO config name
        :param str output_space: OCIO config name
        :param dict environ:
        """
        from . import file_modification_date

        logger = logging.getLogger("kabaret.smks_studio.file")
        if os.path.isdir(source):
            files = [os.path.join(source, file) for file in os.listdir(source)]
            if not os.path.exists(destination_path):
                os.makedirs(destination_path)
            elif os.path.isfile(destination_path):
                destination_path = os.path.dirname(destination_path)
        else:
            files = [source]

        logger.info("Export %s\nprogress:1" % source)
        errors = []
        for i, file in enumerate(files):
            logger.info("Export %s\nprogress:%d" % (source, (100.0 * i) / len(files)))

            if os.path.isdir(file):
                cls.export(file, os.path.join(destination_path, os.path.basename(file)),
                           input_space, output_space, environ)
                continue
            if not os.path.exists(destination_path) or os.path.isfile(destination_path):
                destination_file = destination_path
                if '.' not in os.path.basename(destination_file):
                    destination_file += os.path.splitext(file)[1]
            else:
                destination_file = os.path.join(destination_path, os.path.basename(file))
            try:
                do_it = True
                if os.path.isfile(destination_file):
                    if file_modification_date(file) - file_modification_date(destination_file) > 50:
                        do_it = True
                    else:
                        do_it = False
                if not do_it:
                    logger.info("Skip %s\nprogress:%d" % (file, (100.0 * i) / len(files)))
                    continue
                cls.convert_color(file, destination_file, input_space, output_space, environ)
            except subprocess.CalledProcessError as e:
                errors.append(str(e))
            else:
                logger.info("Export %s ended\nprogress:%d" % (destination_file, (100.0 * (i+0.75)) / len(files)))
        if errors:
            logger.error("Export %s ended with %d error(s):\n\n%s" % (source, len(errors), errors[0]))
        else:
            logger.info("Export %s ended\nprogress:100" % source)

    @classmethod
    def export_files(cls, files, destination_folder, input_space, output_space, environ):
        """
        Call ocioconvert to change the colorspace of given files.
        If destination_path does not exist, it will create it
        If destination files exist, it will update only if they are older than sources
        :param list[str] files:
        :param str destination_folder:
        :param str input_space: OCIO config name
        :param str output_space: OCIO config name
        :param dict environ:
        """
        from . import file_modification_date

        logger = logging.getLogger("kabaret.smks_studio.file")
        errors = []
        for i, file in enumerate(files):
            logger.info("Export %s\nprogress:%d" % (file, (100.0 * i) / len(files)))
            destination_file = os.path.join(destination_folder, os.path.basename(file))
            try:
                do_it = True
                if os.path.isfile(destination_file):
                    if file_modification_date(file) - file_modification_date(destination_file) > 50:
                        do_it = True
                    else:
                        do_it = False
                if not do_it:
                    logger.info("Skip %s\nprogress:%d" % (file, (100.0 * i) / len(files)))
                    continue
                cls.convert_color(file, destination_file, input_space, output_space, environ)
            except subprocess.CalledProcessError as e:
                errors.append(str(e))
            else:
                logger.info("Export %s ended\nprogress:%d" % (destination_file, (100.0 * (i+0.75)) / len(files)))
        if errors:
            logger.error("Export ended with %d error(s):\n\n%s" % (len(errors), errors[0]))
        else:
            logger.info("Export ended\nprogress:100")

    def export_process(self):
        environ = os.environ.copy()
        environ["OCIO"] = self.config.get().replace('\\', '/')

        for source in self.source.get().split(';'):
            self.export(source, self.destination.get(), self.input_space.get(),
                        self.output_space.get(), environ)

    def run(self, button):
        import threading
        if button == self.CANCEL:
            return
        threading.Thread(target=self.export_process).start()
        return self.get_result(close=False)


class MakeTXAction(SmksAction):

    ICON = 'maketx'

    EXE = r"I:\bin\OpenImageIO\bin\maketx.exe"
    DEFAULT_CONFIG = ColorSpaceConvertAction.DEFAULT_CONFIG

    source = flow.Param('').ui(editor='path', mode='r', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')

    ocio_config = flow.Param(DEFAULT_CONFIG).ui(editor='path', mode='r')
    input_space = flow.Param(InputSpaceChoice.default(), InputSpaceChoice)
    output_space = flow.Param(DeliverySpaceChoice.default(), DeliverySpaceChoice)

    destination = flow.Param('').ui(editor='path', mode='w', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')

    OK = 'Convert'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Utility for running ocioconvert:")
        return super(MakeTXAction, self).get_buttons()

    def export(self, source, destination_path, environ):
        from . import file_modification_date

        logger = logging.getLogger("kabaret.smks_studio.file")
        if os.path.isdir(source):
            files = [os.path.join(source, file) for file in os.listdir(source)]
            if not os.path.exists(destination_path):
                os.makedirs(destination_path)
            elif os.path.isfile(destination_path):
                destination_path = os.path.dirname(destination_path)
        else:
            files = [source]

        logger.info("Export %s\nprogress:1" % source)
        for i, file in enumerate(files):
            logger.info("Export %s\nprogress:%d" % (source, 100.0 * i / len(files)))

            if os.path.isdir(file):
                self.export(file, os.path.join(destination_path, os.path.basename(file)), environ)
                continue
            if not os.path.exists(destination_path) or os.path.isfile(destination_path):
                destination_file = destination_path
                if '.' not in os.path.basename(destination_file):
                    destination_file += os.path.splitext(file)[1]
            else:
                destination_file = os.path.join(destination_path, os.path.basename(file))
            if not destination_file.endswith('.tx'):
                destination_file += '.tx'
            try:
                do_it = True
                if os.path.isfile(destination_file):
                    if file_modification_date(file) - file_modification_date(destination_file) > 50:
                        do_it = True
                    else:
                        do_it = False
                if not do_it:
                    logger.info("Skip %s\nprogress:%d" % (file, 100.0 * i / len(files)))
                    continue
                process = subprocess.Popen(["cmd", "/C", self.EXE, "-v", "-u", "--oiio", "--checknan", "--filter",
                                            "lanczos3", "--colorconvert", self.input_space.get(), self.output_space.get(),
                                            file, '-o', destination_file],
                                           env=environ, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                out, err = process.communicate()
                if err:
                    raise RuntimeError(err.decode('latin-1'))
                if b"ERROR" in out:
                    raise RuntimeError(out.decode('latin-1'))
            except Exception as e:
                self.message.set("<font color='#F05656'>Running conversion failed ! %s</font>" % str(e))
            else:
                self.message.set("Running conversion ended: \n%s" % out.decode("latin-1"))
        logger.info("Export %s Ended\nprogress:100" % source)

    def export_process(self):
        environ = os.environ.copy()
        environ["OCIO"] = self.ocio_config.get().replace('\\', '/')

        for source in self.source.get().split(';'):
            self.export(source, self.destination.get(), environ)

    def run(self, button):
        import threading
        if button == self.CANCEL:
            return
        threading.Thread(target=self.export_process).start()
        return self.get_result(close=False)


class MakeTXUIAction(SmksAction):

    ICON = 'maketx'

    EXE = r"I:\bin\OpenImageIO\bin\maketx.exe"
    EXT = ('.jpg', '.png', '.bmp', '.raw', '.exr', '.tif', '.tiff', '.tx')
    DEFAULT_CONFIG = ColorSpaceConvertAction.DEFAULT_CONFIG

    source = flow.Param('').ui(editor='path', mode='d', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')
    destination = flow.Param('').ui(editor='path', mode='d', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')

    ocio_config = flow.Param(DEFAULT_CONFIG).ui(editor='path', mode='r')

    OK = 'Convert'

    def get_main_window(self):
        try:
            return self.root().session().main_window_manager.main_window
        except AttributeError as e:
            import logging
            logging.getLogger('kabaret.smks_studio.maya').warn("Cannot find MainWindow: %r", e)
        return None

    def allow_context(self, context):
        return self.get_main_window() is not None

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Utility for running ocioconvert:")
        return super(MakeTXUIAction, self).get_buttons()

    def export(self, source, destination_path, input_space, output_space, environ):
        from . import file_modification_date
        logger = logging.getLogger("kabaret.smks_studio.file")
        errors = []
        if os.path.isdir(source):
            files = [os.path.join(source, file) for file in os.listdir(source)]
            if not os.path.exists(destination_path):
                os.makedirs(destination_path)
            elif os.path.isfile(destination_path):
                destination_path = os.path.dirname(destination_path)
        else:
            files = [source]

        for i, file in enumerate(files):
            if not os.path.exists(destination_path) or os.path.isfile(destination_path):
                destination_file = destination_path
                if '.' not in os.path.basename(destination_file):
                    destination_file += os.path.splitext(file)[1]
            else:
                destination_file = os.path.join(destination_path, os.path.basename(file))
            if not destination_file.endswith('.tx'):
                destination_file += '.tx'
            try:
                do_it = True
                if os.path.isfile(destination_file):
                    if file_modification_date(file) - file_modification_date(destination_file) > 50:
                        do_it = True
                    else:
                        do_it = False
                if not do_it:
                    logger.info("Skip %s\nprogress:%d" % (file, 100.0 * i / len(files)))
                    continue
                colorspace = []
                if input_space is None:
                    return
                if input_space and output_space:
                    colorspace += ["--colorconvert", input_space, output_space]
                process = subprocess.Popen(["cmd", "/C", self.EXE, "-v", "-u", "--oiio", "--checknan", "--filter",
                                            "lanczos3"] + colorspace +
                                           [file, '-o', destination_file],
                                           env=environ, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                out, err = process.communicate()
                if err:
                    raise RuntimeError(err.decode('latin1'))
                if b"ERROR" in out:
                    raise RuntimeError(out.decode('latin1'))
            except Exception as e:
                errors.append(str(e))
        if errors:
            logger.error("Error when exporting images:\n%s" % '\n'.join(errors))

    def export_process(self, dialog, destination_path):
        logger = logging.getLogger("kabaret.smks_studio.file")

        textures = dialog.get_textures()
        output = dialog.get_output_space()
        environ = os.environ.copy()
        environ["OCIO"] = self.ocio_config.get().replace('\\', '/')

        logger.info("Export...\nprogress:1")
        for i, texture in enumerate(textures):
            logger.info("Export %s\nprogress:%d" % (texture, 2.0 + 95.0 * i / len(textures)))
            input = dialog.get_input_space(texture)
            self.export(texture, destination_path, input, output, environ)
        logger.info("Export Ended !\nprogress:100")

    def run(self, button):
        if button == self.CANCEL:
            return

        from . import ocio_dialog
        import threading

        source = self.source.get()
        destination_path = self.destination.get()

        if os.path.isdir(source):
            files = [os.path.join(source, file) for file in os.listdir(source)]
            files = [file for file in files if os.path.isfile(file)]
            files = [file for file in files if any((file.endswith(ext) for ext in self.EXT))]
            if not os.path.exists(destination_path):
                os.makedirs(destination_path)
            elif os.path.isfile(destination_path):
                destination_path = os.path.dirname(destination_path)
        else:
            files = [source]
        dialog = ocio_dialog.OCIOConvertUi(files, self.get_main_window())
        if dialog.exec_() == ocio_dialog.OCIOConvertUi.Rejected:
            return

        threading.Thread(target=self.export_process, args=[dialog, destination_path]).start()


class PixelFormatChoice(flow.values.ChoiceValue):

    CHOICES = [
        "", "uint8", "sint8", "uint10", "uint12", "uint16", "sint16", "half",
        "float", "double"
    ]


class ImageCompressionChoice(flow.values.ChoiceValue):

    CHOICES = [
        "", "none", "zip", "jpeg"
    ]


class ImageFormat(flow.values.ChoiceValue):

    CHOICES = [""] + IMG_EXTS


class ConvertImageAction(SmksAction):
    """
    Use OpenImageIO to convert image, you can change the pixel format (int, float, 8bits, 16bits...),
    the compression and the image format
    TODO: Handle Colorspace
    """

    ICON = 'convert_image'

    EXE = r"I:\bin\OpenImageIO\bin\iconvert.exe"
    DEFAULT_OCIO_CONFIG = ColorSpaceConvertAction.DEFAULT_CONFIG
    FILE_FILTERS = ';'.join('*%s' % ext for ext in IMG_EXTS)

    source = flow.Param('').ui(editor='path', mode='r', filters=FILE_FILTERS)

    ocio_config = flow.Param(DEFAULT_OCIO_CONFIG).ui(editor='path', mode='r')
    input_space = flow.Param("", InputSpaceChoice)
    output_space = flow.Param("", DeliverySpaceChoice)
    pixel_format = flow.Param("", PixelFormatChoice).ui(placeholder="Let it empty to keep original format")
    compression = flow.Param("", ImageCompressionChoice).ui(placeholder="Let it empty to keep original compression")
    image_format = flow.Param("", ImageFormat).ui(placeholder="Let it empty to keep original format")

    destination = flow.Param('').ui(editor='path', mode='w', filters=FILE_FILTERS)
    force_overwrite = flow.BoolParam().ui(tooltip="If the destination files already exist, they will be "
                                                  "updated only if they are older")

    OK = 'Convert'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Utility for running iconvert:")
        return super(ConvertImageAction, self).get_buttons()

    def export(self, source, destination_path, environ, force_overwrite=False):
        """
        Convert images of source according to the action parameters
        :param str source: image source or directory containing images to convert
        :param str destination_path: image destination or directory where to export (then
        :param dict environ: environment to use for the iconvert executable
        :param bool force_overwrite:
        :return:
        """
        from smks_studio.utils.file import open_file_manager, file_modification_date

        logger = logging.getLogger("kabaret.smks_studio.file")
        # list all files to convert and their destination
        files = []  # list[tuple[source, destination]]
        if os.path.isdir(source):
            if not os.path.exists(destination_path):
                os.makedirs(destination_path)
            elif os.path.isfile(destination_path):
                destination_path = os.path.dirname(destination_path)
            for file in os.listdir(source):
                source_file = os.path.join(source, file)
                if os.path.isfile(source_file):
                    dst_file = os.path.join(destination_path, file)
                    extension = self.image_format.get() or os.path.splitext(file)[-1]
                    if not dst_file.endswith(extension):
                        dst_file = dst_file.rsplit('.', 1)[0]
                        dst_file += extension
                    files.append((source_file, dst_file))
        else:
            extension = self.image_format.get() or os.path.splitext(source)[-1]
            if os.path.isdir(destination_path):
                destination_path = os.path.join(destination_path, os.path.basename(source))
            if not destination_path.endswith(extension):
                destination_path = destination_path.rsplit('.', 1)[0]
                destination_path += extension
            files = [(source, destination_path)]

        logger.info("Export %s\nprogress:1" % source)
        for i, file in enumerate(files):
            logger.info("Export %s\nprogress:%d" % (source, 100.0 * i / len(files)))

            file, destination_file = file
            try:
                # check if update is needed
                do_it = True
                if not force_overwrite:
                    if os.path.isfile(destination_file):
                        if file_modification_date(file) - file_modification_date(destination_file) > 50:
                            do_it = True
                        else:
                            do_it = False
                if not do_it:
                    logger.info("Skip %s\nprogress:%d" % (file, 100.0 * i / len(files)))
                    continue

                command = ["cmd", "/C", self.EXE, "-v"]
                if self.pixel_format.get():
                    command += ['-d', self.pixel_format.get()]
                if self.compression.get():
                    command += ['--compression ', self.compression.get()]
                if self.input_space.get() and self.output_space.get():
                    ColorSpaceConvertAction.convert_color(file, destination_file, self.input_space.get(),
                                                          self.output_space.get(), environ)
                    file = destination_file

                command += [file, destination_file]
                process = subprocess.Popen(command, env=environ, shell=True,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                out, err = process.communicate()
                if err:
                    raise RuntimeError(err.decode('latin-1'))
                if b"ERROR" in out:
                    raise RuntimeError(out.decode('latin-1'))
            except Exception as e:
                self.message.set("<font color='#F05656'>Running conversion failed ! %s</font>" % str(e))
            else:
                self.message.set("Running conversion ended: \n%s" % out.decode("latin-1"))

        open_file_manager(destination_path)
        logger.info("Export %s Ended\nprogress:100" % source)

    def export_process(self):
        environ = os.environ.copy()
        environ["OCIO"] = self.ocio_config.get().replace('\\', '/')
        overwrite = self.force_overwrite.get()

        for source in self.source.get().split(';'):
            try:
                self.export(source, self.destination.get(), environ, force_overwrite=overwrite)
            except Exception as e:
                logging.getLogger('kabaret.smks_studio.image').error("Cannot convert image %s\n%s" % (source, e))

    def run(self, button):
        import threading
        if button == self.CANCEL:
            return
        threading.Thread(target=self.export_process).start()
        return self.get_result(close=False)
