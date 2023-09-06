"""
Video utils
Especially contains :class:`ConvertVideo` which abstract ffmpeg usage.
Also contains video player actions.
"""
import logging
import os
import platform
import shutil
import subprocess
import tempfile
import time
import threading
import subprocess
import re
from datetime import datetime

from kabaret import flow
from kabaret.app import resources

from smks_studio.utils.file import is_image, get_ffmpeg_sequence_pattern
from .edit_action import EditAction


LOGGER = logging.getLogger("kabaret.smks_studio.video")


class _Player(EditAction):
    EXES = ()
    CANCEL = 'Cancel'
    LABEL = 'Player'

    _item = flow.Parent()

    @classmethod
    def accepts_extension(cls, extension):
        return True

    @classmethod
    def get_default_executable(cls, button=None):
        import glob
        for p in cls.EXES:
            found = glob.glob(p)
            if found:
                return found[0]
        return None

    def _get_edited_path(self, button):
        path = self._item.full_path.get().replace('/', '\\')
        return path

    def _get_edited_object(self):
        return self._item

    def needs_dialog(self):
        if self._get_executable('') is None:
            return True
        return super(_Player, self).needs_dialog()

    def allow_context(self, context):
        if self._get_executable('') is None:
            return False
        return True

    def get_buttons(self):
        if self._get_executable('') is None:
            self.message.set("Sorry this application is not available")
            return [self.CANCEL]
        return super(_Player, self).get_buttons()

    def run(self, button):
        if button != self.CANCEL:
            return super(_Player, self).run(button)


class MediaPlayerClassic(_Player):
    ICON = 'player'
    EDITOR_NAME = 'Media Player Classic'
    LABEL = EDITOR_NAME

    EXES = (
        r"C:\Program Files (x86)\K-Lite Codec Pack\Media Player Classic\mpc-hc.exe",
        r"C:\Program Files (x86)\Windows Media Player\wmplayer.exe",
        r"C:\Program Files\Windows Media Player\wmplayer.exe"
    )


class VLC(_Player):
    ICON = 'vlc'
    EDITOR_NAME = 'VLC'
    LABEL = EDITOR_NAME

    EXES = (
        r'C:\Program Files (x86)\VideoLAN\VLC\vlc.exe',
        r"C:\Program Files\VideoLAN\VLC\vlc.exe"
    )


class PDPlayer(_Player):
    ICON = 'pdplayer'
    EDITOR_NAME = 'PD Player'
    LABEL = EDITOR_NAME

    EXES = (
        r'I:/bin/Pdplayer/pdplayer.exe',
    )


class QuickTime(_Player):
    ICON = 'quicktime'
    EDITOR_NAME = 'QuickTime'
    LABEL = EDITOR_NAME

    EXES = (
        r"C:\Program Files (x86)\QuickTime\QuickTimePlayer.exe",
        r"C:\Program Files\QuickTime\QuickTimePlayer.exe",
    )


class ConvertVideoFormat(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(ConvertVideoFormat, self).__init__(parent, name)
        self.formats = []
        if not self.get():
            self.set(self.choices()[0])

    def choices(self):
        if not self.formats:
            self.formats = ConvertVideo.available_formats()
        return self.formats

    def get_format(self):
        return self.get().split(':', 1)[0].lower()


class ConvertPixelFormat(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(ConvertPixelFormat, self).__init__(parent, name)
        self.formats = []

    def choices(self):
        if not self.formats:
            self.formats = ConvertVideo.available_pixel_formats()
        return self.formats

    def get_format(self):
        return self.get().lower()


class ConvertVideoCodec(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(ConvertVideoCodec, self).__init__(parent, name)
        self.codecs = []

    def choices(self):
        if not self.codecs:
            self.codecs = ConvertVideo.available_video_codecs()
        return self.codecs

    def get_codec(self):
        return self.get().split(':', 1)[0].lower()


class DecodeMode(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(DecodeMode, self).__init__(parent, name)
        self.modes = []

    def choices(self):
        if not self.modes:
            self.modes = ConvertVideo.available_decode_mode()
        return self.modes

    def get_mode(self):
        return self.get()


class EncodeMode(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(EncodeMode, self).__init__(parent, name)
        self.modes = []

    def choices(self):
        if not self.modes:
            self.modes = ConvertVideo.available_encode_mode()
        return self.modes

    def get_mode(self):
        return self.get()


class ConvertAudioCodec(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(ConvertAudioCodec, self).__init__(parent, name)
        self.codecs = []

    def choices(self):
        if not self.codecs:
            self.codecs = ConvertVideo.available_audio_codecs()
        return self.codecs

    def get_codec(self):
        return self.get().split(':', 1)[0].lower()


class ConvertAudioSamples(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(ConvertAudioSamples, self).__init__(parent, name)
        self.codecs = []

    def choices(self):
        if not self.codecs:
            self.codecs = ConvertVideo.available_audio_samples()
        return self.codecs

    def get_samples(self):
        return self.get().split(':', 1)[0].lower()


class RemoveConversionParameters(flow.Action):
    _parameters = flow.Parent()
    _param_map = flow.Parent(2)
    _grant_parent = flow.Parent(3)

    CANCEL, OK = "Cancel", "Let us do this bro"

    def allow_context(self, context):
        return isinstance(self._param_map, flow.Map)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You are about to delete %s" % self._parameters.name())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        exit_oid = self._grant_parent.oid()
        self._param_map.remove(self._parameters.name())
        return self.get_result(goto=exit_oid)


class ConversionParameters(flow.Object):
    _presets = flow.Parent()

    decode_mode = flow.Param("", DecodeMode)
    output_video_format = flow.Param("-------------", ConvertVideoFormat).ui(placeholder="Source format by default")
    output_video_codec = flow.Param("", ConvertVideoCodec).ui(placeholder="Source codec by default")
    output_pixel_format = flow.Param("", ConvertPixelFormat).ui(placeholder="Source colorspace by default")
    encode_mode = flow.Param("", EncodeMode)
    frame_rate = flow.Param(25)
    frame_width = flow.Param(0).ui(label="Width (use source width by default)")
    frame_height = flow.Param(0).ui(label="Height (use source height by default)")
    video_bits_rate = flow.Param(0).ui(label="Video bits rate (in Kbits/s)")
    output_audio_codec = flow.Param("", ConvertAudioCodec).ui(placeholder="Source codec by default")
    output_audio_samples = flow.Param("", ConvertAudioSamples).ui(placeholder="Source samples by default")
    audio_sampling_frequency = flow.Param("").ui(label="Audio Sampling (in Hz)")
    audio_bits_rate = flow.Param(0).ui(label="Audio bits rate (in Kbits/s)")
    double_audio = flow.BoolParam(False).ui(tooltip="Duplicate audio track")
    exr_default_layer = flow.Param("").ui(placeholder="Ex: Diffuse")

    remove = flow.Child(RemoveConversionParameters)

    def get_parameters(self):
        return dict(
            input_decode_mode=self.decode_mode.get_mode(),
            output_video_format=self.output_video_format.get_format(),
            output_video_codec=self.output_video_codec.get_codec(),
            output_pixel_format=self.output_pixel_format.get_format(),
            output_encode_mode=self.encode_mode.get_mode(),
            frame_rate=self.frame_rate.get(),
            resolution=(self.frame_width.get(), self.frame_height.get()),
            video_bits_rate=self.video_bits_rate.get(),
            output_audio_codec=self.output_audio_codec.get_codec(),
            audio_sampling_frequency=self.audio_sampling_frequency.get(),
            output_audio_samples=self.output_audio_samples.get_samples(),
            audio_bits_rate=self.audio_bits_rate.get(),
            double_audio=self.double_audio.get(),
            layer=self.exr_default_layer.get()
        )


class AddExportPresetAction(flow.Action):
    _presets = flow.Parent()

    preset_name = flow.SessionParam("")

    CANCEL, OK = "Cancel", "Add"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("New preset:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        preset = self._presets.add(self.preset_name.get())
        return self.get_result(goto=preset.oid())


class AddExportPresetConnectAction(flow.ConnectAction):
    ICON = ('icons.gui', 'plus-symbol-in-a-rounded-black-square')

    _presets = flow.Parent()

    def get_connectables(self, objects):
        ret = []
        for object in objects:
            if isinstance(object, ConversionParameters):
                ret.append(object)
        return ret

    def accept_label(self, objects, urls):
        connectable = self.get_connectables(objects)
        if not connectable:
            return None
        return 'Add {}\n here'.format(
            ', '.join(['"' + o.name() + '"' for o in connectable])
        )

    def run(self, objects, urls):
        for connectable in self.get_connectables(objects):
            self._presets.add_preset_from_drag_and_drop(connectable)
        self._presets.touch()


class ConversionPresets(flow.Map):
    add_preset = flow.Child(AddExportPresetAction)
    _add_preset = flow.Child(AddExportPresetConnectAction)

    def mapped_type(cls):
        return ConversionParameters

    def add_preset_from_drag_and_drop(self, source_preset):
        """
        This method add a source preset to the map. Especially use for the drag & drop function.
        :param source_preset:
        :return:
        """
        name = source_preset.name()
        if name in self.mapped_names():
            return
        preset = self.add(name)

        # Here we get  all the param of the source to put in inside the destination preset
        source_relations = source_preset._mng.relations()
        for source_relation in source_relations:
            if issubclass(type(source_relation), flow.Param):
                attribute = getattr(preset, source_relation.name)
                source_attribute = getattr(source_preset, source_relation.name)
                if source_attribute.get():
                    attribute.set(source_attribute.get())


class ConvertVideo(object):
    """
    Utils using ffmpeg to convert video
    Mainly used for converting image sequences to video
    """

    IMG_EXT = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png']
    AUDIO_EXT = ['.wav', '.mp3', '.flac']

    @classmethod
    def executable(cls):
        return r"I:\bin\ffmpeg\current\bin\ffmpeg.exe"

    @classmethod
    def is_valid_video(cls, file):
        process = subprocess.Popen([cls.executable(), '-hide_banner', '-i', file],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        process.wait()
        output = process.stdout.read().decode('latin-1') + process.stderr.read().decode('latin-1')
        output = output.split('Duration:', 1)[-1]
        return 'start:' in output

    @classmethod
    def get_placeholder_image(cls, resolution, input_id):
        """
        :param tuple[int, int] resolution:
        :param str input_id:
        """
        import tempfile
        from kabaret.app import resources

        w, h = resolution
        placeholder_dir = os.path.join(tempfile.gettempdir(), 'SMKS_PLACEHOLDER')
        if not os.path.isdir(placeholder_dir):
            os.makedirs(placeholder_dir)

        supa_logo = resources.get("icons.flow", "SUPAMONKS-LOGO_white-BGBlack")
        supa_logo = supa_logo.rsplit(".", 1)[0] + ".png"
        placeholder_file = os.path.join(placeholder_dir, '{}_{}_{}.png'.format(w, h, input_id))

        if sum(resolution) > 1:
            if not os.path.isfile(placeholder_file):
                try:
                    from qtpy import QtGui, QtCore
                except ImportError:
                    pass
                else:
                    image = QtGui.QImage(w, h, QtGui.QImage.Format_RGBA8888)
                    logo = QtGui.QImage(supa_logo)
                    p = QtGui.QPainter(image)
                    logo = logo.scaled(w, h, QtCore.Qt.KeepAspectRatio)
                    x, y = (image.width() - logo.width()) / 2, (image.height() - logo.height()) / 2
                    p.drawImage(max(0, x), max(0, y), logo)
                    p.end()
                    image.save(placeholder_file)
        else:
            shutil.copy2(supa_logo, placeholder_file)
        return placeholder_file

    @classmethod
    def get_pattern_from_sequence_directory(cls, source_path):
        from smks_studio.utils.file import (
            get_ffmpeg_sequence_pattern, is_image, get_frame_id
        )

        pattern = ''
        pattern_base = ''
        start = -1
        source_path = source_path.strip()
        if not os.path.isdir(source_path):
            pattern = os.path.basename(source_path)
            if '%' not in pattern:
                pattern = get_ffmpeg_sequence_pattern(pattern)
            pattern_base = pattern.split('.', 1)[0]
            source_path = os.path.dirname(source_path)

        for file in os.listdir(source_path):
            if is_image(file):
                if not pattern_base:
                    pattern = get_ffmpeg_sequence_pattern(file)
                    # frame number is flagged with string format character
                    # like %04d
                    pattern_base = pattern.split('%', 1)[0]
                if file.startswith(pattern_base):
                    try:
                        frame = get_frame_id(file)
                    except ValueError as e:
                        print(e)
                    else:
                        start = min(start, frame) if start >= 0 else frame
        return start, os.path.join(source_path, pattern)

    @classmethod
    def find_audio_file(cls, source_path):
        for file in os.listdir(source_path):
            for ext in cls.AUDIO_EXT:
                if file.lower().endswith(ext):
                    return os.path.join(source_path, file)
        return None

    @classmethod
    def get_video_info(cls, source_path):
        import re

        result = {}
        process = subprocess.Popen([cls.executable(), '-i', source_path], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE)
        output = process.communicate()
        output = (output[0].decode('latin-1'), output[1].decode('latin-1'))
        match = re.search(r"Duration:\s+(\d+):(\d+):(\d+)\.(\d+),", output[1])
        if match:
            result["hours"] = match.group(1)
            result["minutes"] = match.group(2)
            result["seconds"] = match.group(3)
            result["mseconds"] = match.group(4)
        match = re.search("Video:(.| )+\n", output[1])
        if match:
            match = re.search(r"(\d+)x(\d+),", match.group())
            if match:
                result["width"] = match.group(1)
                result["height"] = match.group(2)
        return result

    @classmethod
    def get_sequence_info(cls, source_path, frame_rate, start=None, end=None):
        import subprocess
        import re

        if start and end:
            return cls.get_bounded_sequence_info(source_path, frame_rate, start, end)

        result = {}
        start_frame, pattern = cls.get_pattern_from_sequence_directory(source_path)
        if pattern:
            source_path = os.path.join(source_path, pattern)
        result["pattern"] = source_path
        result["start"] = start_frame
        result["duration"] = None
        result["minutes"] = "0"
        result["seconds"] = "0"

        process = subprocess.Popen([cls.executable(), '-f', 'image2', '-r', str(frame_rate), '-i', source_path],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        output = process.communicate()
        match = re.search(b"Duration:\s+(\d+):(\d+):(\d+)\.(\d+),", output[1])
        if match:
            result["hours"] = match.group(1).decode()
            result["minutes"] = match.group(2).decode()
            result["seconds"] = match.group(3).decode()
            result["mseconds"] = match.group(4).decode()
        match = re.search(b"Video:(.| )+\n", output[1])
        if match:
            match = re.search(b"(\d+)x(\d+),", match.group())
            if match:
                result["width"] = match.group(1).decode()
                result["height"] = match.group(2).decode()
        return result

    @classmethod
    def get_bounded_sequence_info(cls, source_path, frame_rate, start, end):
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern
        import subprocess
        import re

        result = {}
        source_path = get_ffmpeg_sequence_pattern(source_path)
        result["pattern"] = source_path
        result["start"] = start
        result["duration"] = end - start

        process = subprocess.Popen([cls.executable(), '-f', 'image2', '-r', str(frame_rate),
                                    '-start_number', str(start), '-i', source_path,
                                    '-vframes', str(end - start)],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        output = process.communicate()
        match = re.search(b"Duration:\s+(\d+):(\d+):(\d+)\.(\d+),", output[1])
        if match:
            result["hours"] = match.group(1).decode('ascii')
            result["minutes"] = match.group(2).decode('ascii')
            result["seconds"] = match.group(3).decode('ascii')
            result["mseconds"] = match.group(4).decode('ascii')
        match = re.search(b"Video:(.| )+\n", output[1])
        if match:
            match = re.search(b"(\d+)x(\d+),", match.group())
            if match:
                result["width"] = match.group(1).decode('ascii')
                result["height"] = match.group(2).decode('ascii')
        return result

    @classmethod
    def _generate_drawtext_filter(cls, text_filter_parameter, font="Arial",
                                  font_size=18, x="0", y="0",
                                  font_color="white", stream_label="vid"):
        """
        Generate a FFMPEG Filter which ask ffmpeg to draw a text according to the given
        parameters. See https://ffmpeg.org/ffmpeg-filters.html#toc-drawtext-1
        to learn more about parameters syntax.

        :param str text_filter_parameter: a drawtext parameter like "text=<my_text>" or
            "timecode=<timecode_format>"
        :param str font: font file, in Windows you can use installed font by
            giving only the name of the font. Be care to font style, some styles are
            in specific files (like Montserrat-Bold).
        :param int font_size:
        :param str x: x coordinate of the text relative to top left corner
        :param str y: y coordinate of the text relative to top left corner
        :param str font_color:
        :param str stream_label: label of the stream generated, see
            https://ffmpeg.org/ffmpeg-filters.html#toc-Filtergraph-syntax-1
        :return: a "drawtext" complex filter for ffmpeg command line options
        :rtype: str
        """
        if stream_label[0] != '[':
            stream_label = "[{}]".format(stream_label)
        base_cmd = "{stream_label}drawtext='" \
                   "fontsize={font_size}:" \
                   "fontfile={font}:" \
                   "x={x}:y={y}:" \
                   "fontcolor={font_color}:" \
                   "{text_parameter}" \
                   "'{stream_label}"
        return base_cmd.format(
            stream_label=stream_label, font=font.replace(":", "\\:"),
            font_size=font_size, x=x, y=y,
            font_color=font_color, text_parameter=text_filter_parameter
        )

    @classmethod
    def _normalize_text_for_drawtext(cls, text):
        return text.replace("\\", "\\\\") \
            .replace('"', '""') \
            .replace("'", "''") \
            .replace("%", "\\%") \
            .replace(":", "\\:")

    @classmethod
    def generate_drawtext_filter(cls, text, font="Arial", font_size=18, x="0", y="0",
                                 font_color="white", stream_label="vid"):
        """
        Generate a FFMPEG Filter which ask ffmpeg to draw a text according to the given
        parameters. See https://ffmpeg.org/ffmpeg-filters.html#toc-drawtext-1
        to learn more about parameters syntax.

        :param str text: text to draw
        :param str font:
        :param int font_size:
        :param int|str x: x coordinate of the text relative to top left corner
        :param int|str y: y coordinate of the text relative to top left corner
        :param str font_color:
        :param str stream_label: label of the stream generated, see
            https://ffmpeg.org/ffmpeg-filters.html#toc-Filtergraph-syntax-1
        :return: a "drawtext" complex filter for ffmpeg command line options
        :rtype: str
        """
        text = cls._normalize_text_for_drawtext(text)
        return cls._generate_drawtext_filter(
            "text={}".format(text), font, font_size,
            x, y, font_color, stream_label
        )

    @classmethod
    def generate_frame_drawtext_filter(cls, start_number, text="%{frame_num}", font="Arial",
                                       font_size=18, x="0", y="0", font_color="white"):
        """
        Generate a FFMPEG Filter which ask ffmpeg to draw the frame number
        of the current image. see also generate_drawtext_filter.
        """
        return cls._generate_drawtext_filter(
            "text={}:start_number={}".format(text, start_number), font,
            font_size, x, y, font_color
        )

    @classmethod
    def generate_timecode_drawtext_filter(cls, timecode="00\\:00\\:01\\:00", font="Arial",
                                          font_size=18, x="0", y="0", font_color="white"):
        """
        Generate a FFMPEG Filter which ask ffmpeg to draw the frame number
        of the current image. see also generate_drawtext_filter.
        """
        return cls._generate_drawtext_filter(
            "timecode={}".format(timecode), font,
            font_size, x, y, font_color
        )

    @classmethod
    def build_command_args(cls, source_path, destination_path, output_video_format,
                           frame_rate, range=(-1, -1), resolution=(0, 0),
                           sound_file="", input_decode_mode="", output_video_codec="",
                           output_pixel_format="",
                           output_encode_mode="", video_bits_rate=0, output_audio_codec="", output_audio_samples="",
                           audio_sampling_frequency=0, audio_bits_rate=0, double_audio=False,
                           crop_width=0, crop_height=0, layer="", verbose=False):
        """
        Build a list of command arguments (including the executable) to execute ffmpeg for
        converting a video or an images sequence with the given parameters
        For most of these parameters, if 0 or empty string are given, then ffmpeg use
        the default behavior which is often taking the source specification.

        :param str source_path: source file or directory if images sequence
        :param str destination_path: destination file path
        :param str output_video_format: extension of the output ("mp4", "mov", ...)
        :param int frame_rate: video frame rate
        :param (int, int) range: range to convert. If negative values are given (default)
            whole frames will be converted
        :param (int, int) resolution: output resolution (width, height). If both width
            and height are null then the source resolution is used
        :param str sound_file: extra sound file to integrate
        :param str input_decode_mode: ffmpeg decode mode

            https://x265.readthedocs.io/en/master/presets.html#tuning
        :param str output_video_codec: output video codec, use :meth:`available_video_codecs`
            to get available values

            https://en.wikipedia.org/wiki/Comparison_of_video_codecs
        :param str output_pixel_format: output pixel format, use :meth:`available_pixel_formats`
            to get available values
        :param str output_encode_mode: encoding mode, mainly define the conversion process speed

            https://write.corbpie.com/ffmpeg-preset-comparison-x265-2019-encode-speed-and-file-size/
        :param int video_bits_rate: output video bits rate in kilobytes
        :param output_audio_codec: output audio codec, use :meth:`available_audio_codecs`
            to get available values

            https://en.wikipedia.org/wiki/List_of_codecs#Audio_compression_formats
        :param output_audio_samples: audio samples, define how a sample is stored
            in memory (int 64bits, float 32bits...)

            use :meth:`available_audio_samples` to get available values
        :param audio_sampling_frequency: output audio frequency in Hz
        :param audio_bits_rate: output audio bits rate in kilobytes
        :param double_audio: if True, audio is cut into two single channels (rather
            than one channel in stereo)
        :param crop_width: crop image horizontally
        :param crop_height: crop image vertically
        :param verbose: activate verbose mode of ffmpeg to get more information
            in the log/console
        :rtype: List[str]
        """
        import subprocess
        from smks_studio.utils.time import frames_to_timecode, str_timecode

        args = [cls.executable(), '-hide_banner']

        if not verbose:
            args += ["-loglevel", "warning"]
            args += ["-stats"]

        if os.path.isdir(source_path) or '*' in source_path or '%' in source_path:
            args += ['-f', 'image2']
            if frame_rate:
                args += ['-r', str(frame_rate)]
            start_frame, pattern = cls.get_pattern_from_sequence_directory(source_path)
            if not pattern:
                raise RuntimeError("Cannot find images in %r" % source_path)
            if not sound_file and os.path.isdir(source_path):
                sound_file = cls.find_audio_file(source_path)
            source_path = os.path.join(source_path, pattern)
            args += ['-start_number', str(start_frame)]

        if source_path.endswith('.exr'):
            layer = layer or ''
            args += ["-color_trc", "linear"]
            args += ["-color_primaries", "bt709"]
            args += ["-colorspace", "rgb"]
            args += ['-layer', layer]

        args += ['-i', source_path]
        if range:
            print("SPLIT %s %s" % range)
            if range[0] >= 0:
                args += ['-ss', str_timecode(frames_to_timecode(range[0], frame_rate))]
            if range[1] >= 0:
                args += ['-to', str_timecode(frames_to_timecode(range[1], frame_rate))]
        if input_decode_mode:
            args += ['-crf', '28']
            args += ['-tune', input_decode_mode]
        if crop_width or crop_height:
            args += ["-filter:v", "crop=%s:%s" % (crop_width or "iw", crop_height or "ih")]

        if sound_file:
            args += ['-i', sound_file]
            if double_audio:
                args += ["-map", "1:a:0", "-map", "1:a:0"]
            else:
                args += ["-map", "1:a"]
            args += ['-metadata:s:a', 'language=fra']
        elif os.path.isfile(source_path):
            try:
                process = subprocess.Popen([cls.executable(), '-i', source_path], stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE)
            except:
                pass
            else:
                out = process.stdout.read().decode("latin-1") + process.stderr.read().decode("latin-1")
                if "Audio:" in out:
                    if double_audio:
                        args += ["-map", "0:a:0", "-map", "0:a:0"]
                    else:
                        args += ["-map", "0:a"]
                    args += ['-metadata:s:a', 'language=fra']
        args += ['-map', '0:v']
        args += ['-f', output_video_format]
        if not destination_path.endswith(output_video_format):
            destination_path += '.' + output_video_format

        if frame_rate:
            args += ['-r', str(frame_rate)]

        if output_video_codec:
            args += ['-c:v', output_video_codec]
            if output_encode_mode:
                args += ['-preset', output_encode_mode]

        if output_audio_codec:
            args += ['-c:a', output_audio_codec]
        if output_audio_samples:
            args += ['-sample_fmt', output_audio_samples]
        if resolution[0] and resolution[1]:
            args += ['-s', '%dx%d' % resolution]
        if output_pixel_format:
            args += ['-pix_fmt', output_pixel_format]
        if video_bits_rate:
            args += ['-b:v', '%sk' % video_bits_rate, "-maxrate:v",
                     '%sk' % int(video_bits_rate * 1.25), "-minrate:v", '%sk' % int(video_bits_rate * 0.75),
                     "-bufsize", '%sk' % int(video_bits_rate * 2)]
        if audio_bits_rate:
            args += ['-b:a', '%sk' % audio_bits_rate]
        if audio_sampling_frequency:
            args += ['-ar:a', str(audio_sampling_frequency)]
        if double_audio:
            args += ['-ac', '2']

        args += ['-threads', '0', '-y']
        args.append(destination_path)
        try:
            os.makedirs(os.path.dirname(destination_path))
        except OSError:
            pass
        return args

    @classmethod
    def build_sequence_conversion_command_args(
        cls, pattern, start, destination_path, output_video_format,
        frame_rate, duration=0, resolution=(0, 0), sound_file="", input_decode_mode="",
        output_video_codec="", output_pixel_format="", output_encode_mode="", video_bits_rate=0,
        output_audio_codec="", output_audio_samples="", audio_sampling_frequency=0, audio_bits_rate=0,
        double_audio=False, sounds=None, layer=None, gamma=None, supa_burnin=None, burnin_logo=None,
        verbose=False, working_directory=""
    ):
        """
        Build a list of command arguments (including the executable) to execute ffmpeg for
        converting an images sequence with the given parameters
        For most of these parameters, if 0 or empty string are given, then ffmpeg use
        the default behavior which is often taking the source specification.
        Please see meth:`ConvertPixelFormat.build_command_args` to get more details for parameters
        This function sightly differ from build_command_args, it is more specific to images
        sequence and have therefore some specific parameters

        :param pattern: source path pattern which describe images sequence, it will return a
            command line with a path relative to the source path directory, you have to run the
            converter in this directory.

            see :func:`smks_studio.utils.file.get_sequence_pattern`
        :param start: first frame number to take
        :param duration: number of frame to take
        :param sounds: list of dict ("path": sound path, "offset": sound offset in frames,
            "source_start": first frame of sound to take, "source_end": last frame of sound to take)
        :param layer: in case of multi-layer images, specify which layer will be taken for the
            conversion
        :param gamma: specify gamma transformation.
            https://www.cambridgeincolour.com/tutorials/gamma-correction.htm
        :param str working_directory: if defined, it will return command line with paths relative to
            this directory
        """
        from kabaret.app import resources

        from smks_studio.utils.time import frames_to_timecode, str_timecode

        directory = os.path.dirname(pattern)

        video_output_name = ""
        filter_complex = ""
        audio_output_name = ""

        if not sounds:
            sounds = []

        maps = []
        args = [cls.executable(), '-hide_banner']

        if not verbose:
            args += ["-loglevel", "warning"]
            args += ["-stats"]

        if pattern.endswith('.exr'):
            args += ["-apply_trc", "iec61966_2_1"]

        args += ['-f', 'image2', '-r', str(frame_rate)]
        if not sound_file and sounds is None:
            sound_file = cls.find_audio_file(directory)
            if working_directory:
                sound_file = os.path.relpath(sound_file, working_directory)
        args += ['-start_number', str(start)]

        if pattern.endswith('.exr'):
            # if gamma:
            #     args += ['-gamma', str(gamma)]  # disable for now
            layer = layer or ''
            args += ["-color_trc", "linear"]
            args += ["-color_primaries", "bt709"]
            args += ["-colorspace", "rgb"]
            args += ['-layer', layer]
        input_id = 1

        if '*' in pattern:
            args += ["-pattern_type", "glob"]

        if working_directory:
            pattern = os.path.relpath(pattern, working_directory)
        args += ['-i', pattern]

        if supa_burnin:
            burnin_logo = resources.get("icons.flow",
                                        "SUPAMONKS-LOGO_small.png")
            args += ['-i', burnin_logo]
            filter_complex += "[{}]hue=s=1[logo]".format(input_id)  # just for naming
            input_id += 1

        if input_decode_mode:
            args += ['-crf', '28']
            args += ['-tune', input_decode_mode]

        audios_ids = []
        if sound_file:
            args += ['-ss', str(start)]

            args += ['-i', sound_file]
            if double_audio:
                args += ["-map", "%s:a:0" % input_id, "-map", "%s:a:0" % input_id]
            else:
                args += ["-map", "%s:a" % input_id]
            args += ['-metadata:s:a', 'language=fra']
            audios_ids.append(input_id)
            input_id += 1

        if supa_burnin:
            # We need to add the output name at the end of the Supa_burnin
            video_output_name = "[vid]"
            if filter_complex:
                filter_complex += ";"
            filter_complex = supa_burnin + video_output_name

        if filter_complex:
            maps += ['-filter_complex', filter_complex]

        args += maps
        if audio_output_name:
            args += ['-map', audio_output_name]

        if video_output_name:
            args += ['-map', video_output_name]

        args += ['-f', output_video_format]
        args += ['-r', str(frame_rate)]

        if output_video_codec:
            args += ['-c:v', output_video_codec]
            if output_encode_mode:
                args += ['-preset', output_encode_mode]

        if output_audio_codec:
            args += ['-c:a', output_audio_codec]
        if output_audio_samples:
            args += ['-sample_fmt', output_audio_samples]
        # else:
        #     args += ["-c:a", "copy"]
        if resolution[0] and resolution[1]:
            args += ['-s', '%dx%d' % resolution]
        if output_pixel_format:
            args += ['-pix_fmt', output_pixel_format]
        if video_bits_rate:
            args += ['-b:v', '%sk' % video_bits_rate, "-maxrate:v",
                     '%sk' % int(video_bits_rate * 1.25), "-minrate:v", '%sk' % int(video_bits_rate * 0.75),
                     "-bufsize", '%sk' % int(video_bits_rate * 2)]
        if audio_bits_rate:
            args += ['-b:a', '%sk' % audio_bits_rate]
        if audio_sampling_frequency:
            args += ['-ar:a', str(audio_sampling_frequency)]
        if double_audio:
            args += ['-ac', '2']

        args += ['-threads', '0', '-y']
        if duration:
            args += ['-t', str(str_timecode(frames_to_timecode(duration, frame_rate)))]
        if not destination_path.endswith(output_video_format):
            destination_path += '.' + output_video_format
        args.append(destination_path)
        try:
            os.makedirs(os.path.dirname(destination_path))
        except OSError:
            pass
        print(args)
        return args

    @classmethod
    def build_multi_sequences_conversion_command_args(
        cls, sequences, destination_path, output_video_format, duration=0, resolution=(0, 0),
        sound_file="", input_decode_mode="", output_video_codec="", output_pixel_format="",
        output_encode_mode="", video_bits_rate=0, output_audio_codec="",
        output_audio_samples="", audio_sampling_frequency=0, audio_bits_rate=0,
        double_audio=False, sounds=None, layer=None, gamma=None,
        frame_rate=24, supa_burnin=None, burnin_logo=None, verbose=False, working_directory=""
    ):
        """
        Build a list of command arguments (including the executable) to execute ffmpeg for
        converting several images with the given parameters
        For most of these parameters, if 0 or empty string are given, then ffmpeg use
        the default behavior which is often taking the source specification.
        Please see meth:`ConvertVideo.build_command_args` to get more details for parameters
        This function sightly differ from build_command_args, it is more specific to images
        sequence and have therefore some specific parameters

        :param list[dict] sequences: list of dict describing the images to take. Especially,
            if you have to convert images sequences, you should give the frame rate and the first frame
            of the sequence.

            .. code-block:: python

                sequences = [dict(
                    path="sequence/path",  # type: str, sequence path
                    frame_rate=24,  # type: int, sequence frame rate
                    still_frame=False,  # type: bool, True if the sequence is one looping frame
                    edit_start=100, # type: int, the frame on the global edit where we start this sequence
                    sequence_start=0, # type: int, the first frame of the image sequences
                    duration=66  # type: int, number of frame
                )]

            see :func:`smks_studio.utils.file.get_sequence_pattern`
        :param duration: number of frame to take
        :param sounds: list of dict ("path": sound path, "offset": sound offset in frames,
          "source_start": first frame of sound to take, "source_end": last frame of sound to take)
        :param layer: in case of multi-layer images, specify which layer will be taken for the
            conversion
        :param gamma: specify gamma transformation.

            https://www.cambridgeincolour.com/tutorials/gamma-correction.htm
        :param str working_directory: if defined, it will return command line with paths relative to
        """
        from smks_studio.utils.time import frames_to_timecode, str_timecode

        placeholder_dir = os.path.join(tempfile.gettempdir(), 'SMKS_PLACEHOLDER')
        if os.path.isdir(placeholder_dir):
            shutil.rmtree(placeholder_dir)

        maps = []
        args = [cls.executable(), '-hide_banner']

        if not verbose:
            args += ["-loglevel", "warning"]
            args += ["-stats"]

        if not sounds:
            sounds = []
        input_id = 0
        videos_ids = []

        end = next(iter(sequences)).get("edit_start", 0) - 1
        for sequence in sequences:
            videos_ids.append(input_id)
            still_frame = sequence.get("still_frame", False)
            path = sequence['path']
            frame_rate = sequence.get('frame_rate', frame_rate)
            start = sequence.get("edit_start", 0)
            if start > end + 1 and frame_rate:
                blank_duration = (start - end)
                offset = blank_duration / frame_rate
                args += [
                    '-stream_loop', "-1", '-framerate', str(frame_rate),
                    '-t', str(offset), '-i', cls.get_placeholder_image(resolution, input_id)
                ]
                input_id += 1
                videos_ids.append(input_id)

            sequence_duration = sequence.get("duration", 1)
            end = start + sequence_duration

            args += ['-t', str(sequence_duration / frame_rate)]

            args += ['-f', 'image2']
            if frame_rate:
                args += ["-r", str(frame_rate)]
            if sequence.get('sequence_start') is not None:
                args += ['-start_number', str(sequence.get('sequence_start', 1))]

            if path.endswith('.exr'):
                pass  # consider it is converted with oiio before

            if working_directory:
                path = os.path.relpath(path, working_directory)

            # if still_frame and frame_rate:
            #     args += ['-stream_loop', '1', '-t', str(duration/frame_rate)]

            args += ['-i', path]
            input_id += 1

        if input_decode_mode:
            args += ['-crf', '28']
            args += ['-tune', input_decode_mode]

        audios_ids = []
        audio_output_name = ""
        filter_complex = ""

        if sounds:
            nb_sounds = len(sounds)

            audio_output_name = '[audio]'
            audio_filters = []

            for sound in sounds:
                if "offset" in sound:
                    offset = int(1000 * sound["offset"] / frame_rate)
                else:
                    offset = 0

                source_start = 0
                source_end = 0
                if offset < 0:
                    source_start = -sound["offset"]
                    source_end = -sound["offset"]
                    offset = 0

                source_start = source_start + sound.get("source_start", 0)
                start_timecode = frames_to_timecode(source_start, frame_rate)
                if sum(start_timecode) > 1:
                    args += ["-ss", str(source_start / frame_rate)]  # Start frame needs to be set before -i

                args += ['-i', sound["path"]]

                source_end = source_end + sound.get("source_end", 0)
                end_timecode = frames_to_timecode(min(source_end - source_start, duration), frame_rate)
                if sum(end_timecode) > 1:
                    args += ["-t", str_timecode(end_timecode)]

                audio_filters.append("[{}:a]adelay={}|{}[a{}]".format(input_id, offset, offset, input_id))
                audios_ids.append(input_id)
                input_id += 1

            audio_filters = ','.join(audio_filters)
            audio_input_names = ''.join('[a{}]'.format(audio_id) for audio_id in audios_ids)
            mixout = "{audio_filters},{input}amix=inputs={nb_sounds}:duration=longest{output}," \
                     "{output}volume={volume}{output}".format(
                audio_filters=audio_filters,
                input=audio_input_names,
                output=audio_output_name,
                nb_sounds=nb_sounds,
                volume=nb_sounds + 1
            )

            if filter_complex:
                filter_complex += ";"
            filter_complex += mixout
            maps += ['-metadata:s:a', 'language=fra']

        videos_params = []

        for i in videos_ids:
            if resolution[0] + resolution[1] > 0:
                videos_params.append("[%(id)s:v]"
                                     "scale=w=min(iw*%(h)s/ih\,%(w)s):h=min(%(h)s\,ih*%(w)s/iw), "
                                     "pad=w=%(w)s:h=%(h)s:x=(%(w)s-iw)/2:y=(%(h)s-ih)/2"
                                     "[v%(id)s]" %
                                     dict(id=i, w=resolution[0], h=resolution[1]))
            else:
                videos_params.append("[%s]setfield=auto[v%s]" % (i, i))
        videos_ids = ['[v{}]'.format(i) for i in videos_ids]

        video_output_name = "[v]"
        if filter_complex:
            filter_complex += ";"
        filter_complex += "%s;%sconcat=n=%s:v=1%s" % (
            ';'.join(videos_params), ''.join(videos_ids), len(videos_ids), video_output_name
        )

        if supa_burnin:
            burnin_logo = resources.get("icons.flow",
                                        "SUPAMONKS-LOGO_small.png")
            args += ['-i', burnin_logo]
            if filter_complex:
                filter_complex += ";"
            filter_complex += "[{}]hue=s=1[logo]".format(input_id)  # just for naming
            input_id += 1
            # We need to add the output name at the end of the supa_burnin
            supa_burnin = supa_burnin.replace("[0:v]", "[%s]" % video_output_name.strip("[]"))
            video_output_name = "[vid]"

            if filter_complex:
                filter_complex += ";"
            filter_complex += supa_burnin + video_output_name

        if filter_complex:
            maps += ['-filter_complex', filter_complex]

        args += maps
        if audio_output_name:
            args += ['-map', audio_output_name]

        if video_output_name:
            args += ['-map', video_output_name]

        args += ['-f', output_video_format]
        args += ['-r', str(frame_rate)]

        if output_video_codec:
            args += ['-c:v', output_video_codec]
            if output_encode_mode:
                args += ['-preset', output_encode_mode]

        if output_audio_codec:
            args += ['-c:a', output_audio_codec]
        if output_audio_samples:
            args += ['-sample_fmt', output_audio_samples]
        # else:
        #     args += ["-c:a", "copy"]
        if resolution[0] and resolution[1]:
            args += ['-s', '%dx%d' % resolution]
        if output_pixel_format:
            args += ['-pix_fmt', output_pixel_format]
        if video_bits_rate:
            args += ['-b:v', '%sk' % video_bits_rate, "-maxrate:v",
                     '%sk' % int(video_bits_rate * 1.25), "-minrate:v", '%sk' % int(video_bits_rate * 0.75),
                     "-bufsize", '%sk' % int(video_bits_rate * 2)]
        if audio_bits_rate:
            args += ['-b:a', '%sk' % audio_bits_rate]
        if audio_sampling_frequency:
            args += ['-ar:a', str(audio_sampling_frequency)]
        if double_audio:
            args += ['-ac', '2']

        args += ['-threads', '0', '-y']
        if duration and frame_rate:
            args += ['-t', str(str_timecode(frames_to_timecode(duration, frame_rate)))]
        if not destination_path.endswith(output_video_format):
            destination_path += '.' + output_video_format
        args.append(destination_path)
        try:
            os.makedirs(os.path.dirname(destination_path))
        except OSError:
            pass
        print(args)
        return args


    @classmethod
    def convert(cls, source_path, destination_path, output_video_format, frame_rate=None, range=(-1, -1),
                resolution=(0, 0), sound_file="", input_decode_mode="", output_video_codec="", output_pixel_format="",
                output_encode_mode="", video_bits_rate=0, output_audio_codec="", output_audio_samples="",
                audio_sampling_frequency=0, audio_bits_rate=0, double_audio=False, crop_width=0, crop_height=0):
        """
        Run a ffmpeg process (with subprocess) for converting a video with the given parameters.
        For most of these parameters, if 0 or empty string are given,
        then ffmpeg use the default behavior which is often taking the source specification.
        Please see meth:`ConvertVideo.build_command_args` to get details for parameters
        """
        command_args = ConvertVideo.build_command_args(source_path, destination_path, output_video_format, frame_rate,
                                                       range, resolution, sound_file, input_decode_mode,
                                                       output_video_codec, output_pixel_format,
                                                       output_encode_mode, video_bits_rate, output_audio_codec,
                                                       output_audio_samples,
                                                       audio_sampling_frequency, audio_bits_rate, double_audio,
                                                       crop_width, crop_height)

        logging.getLogger('kabaret.organ.file').debug(repr(command_args))

        environ = dict((str(key), str(value)) for key, value in os.environ.items())
        subprocess.check_call(command_args, env=environ)

    @classmethod
    def convert_sequence(cls, pattern, start, duration, frame_rate, destination_path, output_video_format,
                         resolution=(0, 0), sound_file="", input_decode_mode="", output_video_codec="",
                         output_pixel_format="", output_encode_mode="", video_bits_rate=0, output_audio_codec="",
                         output_audio_samples="", audio_sampling_frequency=0, audio_bits_rate=0,
                         double_audio=False, sounds=None, layer=None,
                         gamma=None, supa_burnin=None, verbose=False):
        """
        Run a ffmpeg process (with subprocess) for converting an images sequence
        with the given parameters. For most of these parameters, if 0 or empty string are given,
        then ffmpeg use the default behavior which is often taking the source specification.
        Please see meth:`ConvertVideo.build_seqeunce_converions_command_args` to get details
        for parameters
        This function sightly differ from convert meth:`ConvertVideo.method`,
        it is more specific to images sequence and have therefore some specific parameters
        """

        command_args = ConvertVideo.build_sequence_conversion_command_args(
            pattern, start, destination_path,
            output_video_format, frame_rate, duration,
            resolution, sound_file, input_decode_mode,
            output_video_codec, output_pixel_format,
            output_encode_mode, video_bits_rate, output_audio_codec, output_audio_samples,
            audio_sampling_frequency, audio_bits_rate, double_audio, sounds=sounds, layer=layer,
            gamma=gamma, supa_burnin=supa_burnin, verbose=verbose
        )

        logging.getLogger('kabaret.smks_studio.file').debug(repr(command_args))
        process = subprocess.Popen(command_args, cwd=os.path.dirname(pattern),
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   stdin=subprocess.PIPE, shell=True)
        time.sleep(1)
        out, err = process.communicate(b"\n")

        if process.returncode != 0:
            raise RuntimeError("Export of {} failed ! {}".format(pattern, err.decode('utf-8')))

    @classmethod
    def convert_multi_sequences(
        cls, sequences, destination_path, output_video_format, duration=0,
        resolution=(0, 0), sound_file="", input_decode_mode="", output_video_codec="",
        output_pixel_format="", output_encode_mode="", video_bits_rate=0, output_audio_codec="",
        output_audio_samples="", audio_sampling_frequency=0, audio_bits_rate=0, input_color="",
        double_audio=False, sounds=None, layer=None, gamma=None, supa_burnin=None, verbose=False
    ):
        """
        execute ffmpeg for converting several images with the given parameters
        For most of these parameters, if 0 or empty string are given, then ffmpeg use
        the default behavior which is often taking the source specification.
        Please see meth:`ConvertVideo.convert` to get more details for parameters
        This function sightly differ from build_command_args, it is more specific to images
        sequence and have therefore some specific parameters

        :param list[dict] sequences: list of dict describing the images to take. Especially,
            if you have to convert images sequences, you should give the frame rate and the first frame
            of the sequence.

            .. code-block:: python

                sequences = [dict(
                    path="sequence/path",  # type: str, sequence path
                    frame_rate=24,  # type: int, sequence frame rate
                    still_frame=False  # type: bool, True if the sequence is one looping frame
                    edit_start=0, # type: int, the frame where we start this sequence
                    duration=66  # type: int, number of frame
                )]

            see :func:`smks_studio.utils.file.get_sequence_pattern`
        :param duration: number of frame to take
        :param sounds: list of dict ("path": sound path, "offset": sound offset in frames,
          "source_start": first frame of sound to take, "source_end": last frame of sound to take)
        :param layer: in case of multi-layer images, specify which layer will be taken for the
            conversion
        :param str input_color: if filled, force the input color space, otherwise it will be
        determined from image metadata and extension
        :param gamma: specify gamma transformation.
            https://www.cambridgeincolour.com/tutorials/gamma-correction.htm
        :param str working_directory: if defined, it will return command line with paths relative to
        """
        from smks_studio.utils import file as file_utils
        from smks_studio.flow.common.file.image import ImageConverter

        logger = logging.getLogger('kabaret.smks_studio.file')

        logger.info("Downloading images...\nprogress:0")
        cwd = os.path.join(tempfile.tempdir, "SMKS_BAB_CACHE")
        try:
            shutil.rmtree(cwd)
            os.makedirs(cwd)
        except OSError:
            pass
        count = len(sequences)
        one_step = 80/count

        for i, sequence in enumerate(sequences):
            current_step = i*one_step
            logger.info("Downloading images {}...\nprogress:{}".format(sequence['path'], current_step))
            seq_dir, pattern = os.path.split(sequence['path'])

            def copy_visitor(value, src_file, dst_file, *args):
                frame = file_utils.get_frame_id(src_file)
                if frame < sequence["sequence_start"] or frame > sequence["sequence_start"] + sequence["duration"]:
                    return False
                logger.info("Downloading images {}...\nprogress:{}".format(
                    os.path.basename(src_file), current_step + value*one_step/2
                ))
                return True

            copied = []
            file_utils.copy_folder(
                seq_dir, cwd, include_pattern=pattern, if_exists_behavior=file_utils.UPDATE_IF_EXISTS,
                logger=logger.debug,
                copy_visitor=copy_visitor, copied_result=copied
            )
            pattern = pattern.split(".", 1)[0]
            current_step = current_step + one_step/2
            logger.info("Converting color {}...\nprogress:{}".format(sequence['path'], current_step))
            file_counts = len(copied)

            to_convert = dict()
            for j, file in enumerate(copied):
                if os.path.basename(file).startswith(pattern) and is_image(file):
                    file_pattern = get_ffmpeg_sequence_pattern(file)
                    if file_pattern not in to_convert:
                        to_convert[file_pattern] = []
                    to_convert[file_pattern].append(file)

            count = 0
            for file_pattern, files in to_convert.items():
                logger.info("Converting color {}:{} -> {}...\nprogress:{}".format(
                    os.path.basename(file_pattern),
                    sequence["sequence_start"],
                    sequence["sequence_start"] + sequence["duration"] - 1,
                    current_step
                ))
                try:
                    ImageConverter.convert_color(
                        file_pattern, file_pattern + '.png', input_color, "Output - sRGB",
                        frames=(sequence["sequence_start"], sequence["sequence_start"] + sequence["duration"] - 1)
                    )
                except RuntimeError as e:
                    LOGGER.warning("Cannot convert multi frames: {}".format(e))
                    for file in files:
                        logger.info("Converting color {}...\nprogress:{}".format(
                            os.path.basename(file), current_step + (count/file_counts) * one_step / 2
                        ))
                        try:
                            ImageConverter.convert_color(file, file + '.png', "", "Output - sRGB")
                        except RuntimeError as e:
                            LOGGER.debug(e)
                            try:
                                ImageConverter.convert_image(file, file + '.png')
                            except RuntimeError as e:  # not a good image
                                LOGGER.debug(e)
                                os.remove(file)
                                sequence["duration"] = count
                                break
                        count += 1

            sequence['path'] = os.path.basename(sequence['path']) + '.png'

        count = len(sounds)
        for i, sound in enumerate(sounds):
            logger.info("Downloading sounds...\nprogress:%s" % (80 + 20 * i / count))
            seq_dir = os.path.dirname(sound['path'])
            for file in os.listdir(seq_dir):
                if file_utils.is_audio(file):
                    file_utils.copy_file(
                        os.path.join(seq_dir, file), cwd,
                        if_exists_behavior=file_utils.UPDATE_IF_EXISTS, logger=logger.debug
                    )
            sound['path'] = os.path.basename(sound['path'])
        logger.info("Downloading ended\nprogress:100")

        command_args = ConvertVideo.build_multi_sequences_conversion_command_args(
            sequences, destination_path,
            output_video_format,
            duration, resolution, sound_file, input_decode_mode,
            output_video_codec, output_pixel_format,
            output_encode_mode, video_bits_rate, output_audio_codec, output_audio_samples,
            audio_sampling_frequency, audio_bits_rate, double_audio, sounds=sounds,
            layer=layer, gamma=gamma, supa_burnin=supa_burnin, verbose=verbose
        )

        logger.debug(cwd)
        logger.debug(repr(command_args))
        subprocess.check_call(command_args, cwd=cwd)

    @classmethod
    def available_formats(cls):
        """
        :return: all formats which can be read and exported by ffmpeg ('DE' = Demuxing/Muxing)
        """
        import subprocess
        args = [cls.executable(), '-hide_banner', '-formats']
        out = subprocess.check_output(args)
        formats = [format for format in out.decode().replace('\r', '').split('\n') if
                   ' DE ' in format or ' E ' in format]
        formats = [format.replace(' DE ', ' E ').replace(' E ', '').strip() for format in formats]
        result = ['']
        for format in formats:
            format = format.lower()
            if 'video' in format or 'mpeg' in format or 'mov' in format:
                format = format.replace('\t', ' ').strip().split(' ')
                format = [c for c in format if c]
                result.append(format[0].upper() + ':\t' + ' '.join(format[1:]))
        result.append("GIF:\tGraphics Interchange Format")
        return result

    @classmethod
    def available_pixel_formats(cls):
        """
        :return: all formats which can be read and exported by ffmpeg ('DE' = Demuxing/Muxing)
        """
        import subprocess
        args = [cls.executable(), '-hide_banner', '-pix_fmts']
        out = subprocess.check_output(args)
        formats = [format for format in out.decode().replace('\r', '').split('\n') if
                   'IO' in format and ' 3 ' in format]
        formats = [format.strip().split(' ', 1)[1] for format in formats]
        result = ['']
        for format in formats:
            format = format.lower()
            if 'rgb' in format or 'yuv' in format:
                format = format.replace('\t', ' ').strip().split(' ')
                format = [c for c in format if c]
                result.append(format[0].upper())
        return sorted(result)

    @classmethod
    def available_video_codecs(cls):
        """
        :return: all video codecs which can be exported by ffmpeg ('EV' = Encoding video)
        """
        import subprocess
        args = [cls.executable(), '-hide_banner', '-codecs']
        out = subprocess.check_output(args)
        codecs = [codec for codec in out.decode().replace('\r', '').split('\n') if 'DEV' in codec]
        codecs = [codec.strip().split(' ', 1)[1] for codec in codecs]
        result = ['']
        for codec in codecs:
            codec = codec.lower()
            if 'video' in codec or 'h26' in codec or 'apple' in codec:
                codec = codec.replace('\t', ' ').strip().split(' ')
                codec = [c for c in codec if c]
                result.append(codec[0].upper() + ':\t' + ' '.join(codec[1:]))
        return result

    @classmethod
    def available_decode_mode(cls):
        """
        :return: all video codecs which can be exported by ffmpeg ('EV' = Encoding video)
        """
        import subprocess
        args = [cls.executable(), '-hide_banner', '-f', 'lavfi', '-i', 'nullsrc', '-c:v', 'libx264', '-preset', 'help',
                '-f', 'mp4', '-']
        process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out, _ = process.communicate()
        modes = [mode for mode in out.decode().replace('\r', '').split('\n') if 'tunes:' in mode]
        modes = [mode.rsplit(':', 1)[-1] for mode in modes]
        result = ['']
        for mode in modes:
            for m in mode.strip().split(' '):
                result.append(m)
        return result

    @classmethod
    def available_encode_mode(cls):
        """
        :return: all video codecs which can be exported by ffmpeg ('EV' = Encoding video)
        """
        import subprocess
        args = [cls.executable(), '-hide_banner', '-f', 'lavfi', '-i', 'nullsrc', '-c:v', 'libx264', '-preset', 'help',
                '-f', 'mp4', '-']
        process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out, _ = process.communicate()
        modes = [mode for mode in out.decode().replace('\r', '').split('\n') if 'presets:' in mode]
        modes = [mode.rsplit(':', 1)[-1] for mode in modes]
        result = ['']
        for mode in modes:
            for m in mode.strip().split(' '):
                result.append(m)
        return result

    @classmethod
    def available_audio_codecs(cls):
        """
        :return: all video codecs which can be exported by ffmpeg ('EV' = Encoding video)
        """
        import subprocess
        args = [cls.executable(), '-hide_banner', '-codecs']
        out = subprocess.check_output(args)
        codecs = [codec for codec in out.decode().replace('\r', '').split('\n') if 'DEA' in codec]
        codecs = [codec.strip().split(' ', 1)[1] for codec in codecs]
        result = ['']
        for codec in codecs:
            codec = codec.lower()
            if 'audio' in codec or 'h26' in codec or 'apple' in codec or ('pcm' in codec and 'signed' in codec):
                codec = codec.replace('\t', ' ').strip().split(' ')
                codec = [c for c in codec if c]
                result.append(codec[0].upper() + ':\t' + ' '.join(codec[1:]))
        return result

    @classmethod
    def available_audio_samples(cls):
        """
        :return: all audio samples (bits depth)
        """
        import subprocess
        args = [cls.executable(), '-hide_banner', '-sample_fmts']
        out = subprocess.check_output(args)
        codecs = [codec for codec in out.decode().replace('\r', '').split('\n') if 'name' not in codec]
        result = ['']
        for codec in codecs:
            codec = codec.lower()
            part = [p for p in codec.split(' ') if p.strip()]
            try:
                int(part[-1])
            except (ValueError, TypeError, IndexError):
                pass
            else:
                result.append(part[0].upper() + ':\t' + ' '.join(part[1:]))
        return result


class ConversionPreset(flow.values.ChoiceValue):
    DEFAULT = ""

    def choices(self):
        try:
            admin = self.root().project().admin
            return admin.conversion_presets.mapped_names()
        except AttributeError:
            try:
                return self.root().project().conversion_presets.mapped_names()
            except AttributeError:
                pass
        return []

    def get_preset(self):
        if not self.get():
            return None
        try:
            admin = self.root().project().admin
            return admin.conversion_presets.get_mapped(self.get())
        except (AttributeError, flow.MappedNameError):
            try:
                return self.root().project().conversion_presets.get_mapped(self.get())
            except (AttributeError, flow.MappedNameError):
                pass
        return None

    def default(self):
        if self.choices():
            return self.choices()[0]

    def get(self):
        value = super(ConversionPreset, self).get()
        if not value:
            return self.default()
        return value


class ConvertVideoAction(EditAction):
    EDITOR_NAME = 'FFmpeg'

    conversion_preset = flow.Param("", ConversionPreset).watched()
    export_path = flow.Param("").ui(editor='path', mode='d')
    export_name = flow.Param("")
    parameters = flow.Child(ConversionParameters)

    FAIL, CANCEL, OK = "Cancel", "Hmmm finally, Don't do that", "Time to Export !"

    def needs_dialog(self):
        return True

    def source_path(self):
        raise NotImplementedError()

    def sound_path(self):
        return ""

    def get_sequence_info(self):
        path = self.source_path()
        preset = self.conversion_preset.get_preset()
        if preset:
            frame_rate = preset.frame_rate.get()
        else:
            frame_rate = 25
        return ConvertVideo.get_sequence_info(path, frame_rate)

    def get_buttons(self):
        import os

        if not self.conversion_preset.choices():
            self.message.set("<font color='#F05656'>There is no preset</font>")
            return [self.FAIL]

        if not self.conversion_preset.get():
            self.conversion_preset.set(self.conversion_preset.default())

        preset = self.conversion_preset.get_preset()
        path = self.source_path()

        if ';' not in path:
            if preset:
                width, height = preset.frame_width.get(), preset.frame_height.get()
                frame_rate = preset.frame_rate.get()
                format = preset.output_video_format.get_format().lower()
            else:
                width, height = 0, 0
                frame_rate = 25
                format = self.source_path().split('.', 1)[-1]

            mins, seconds = "<minutes>", "<seconds>"

            if self.export_name.get():
                basename = self.export_name.get().split('[')[0].rsplit('.', 1)[0]
            else:
                basename = os.path.basename(path)
            if os.path.isdir(path):
                info = self.get_sequence_info()
                if info:
                    mins, seconds = info['minutes'], info['seconds']
                    if not width:
                        width = info.get("width", width)
                        height = info.get("height", height)
                else:
                    try:
                        seconds = len([filename for filename in os.listdir(path)
                                       if not filename.startswith('.') and not filename.endswith('.db')]) / int(
                            frame_rate)
                    except OSError:
                        seconds = 0
                    mins, seconds = ('%02d' % int(seconds / 60)), ('%02d' % (seconds % 60))
            else:
                info = ConvertVideo.get_video_info(path)
                if "minutes" in info:
                    mins, seconds = info['minutes'], info['seconds']
                if not width and "width" in info:
                    width = info.get("width", width)
                    height = info.get("height", height)

            if width and height:
                self.export_name.set("%s[%sx%s_%smin%s].%s" % (
                    basename, width, height,
                    mins, seconds,
                    format
                ))
            if not self.export_path.get() or not os.path.exists(self.export_path.get()):
                self.export_path.set(os.path.dirname(path))
        self.message.set("Convert %r to:" % path[:255])
        return [self.CANCEL, self.OK]

    def child_value_changed(self, child_value):
        if child_value is self.conversion_preset:
            import re
            preset = self.conversion_preset.get_preset()
            export_name = self.export_name.get()
            match = re.search("\d+x\d+", export_name)
            if match:
                export_name = export_name.replace(match.group(),
                                                  "%dx%d" % (preset.frame_width.get(), preset.frame_height.get()))
                self.export_name.set(export_name)
            return
        return super(ConvertVideoAction, self).child_value_changed(child_value)

    def allow_context(self, context):
        from smks_studio.utils.file import is_video
        path = self.source_path()
        if not os.path.exists(path):
            return False
        return os.path.isdir(path) or is_video(path)

    def _get_edited_path(self, button):
        return self.source_path()

    @classmethod
    def get_default_executable(cls, button):
        return ConvertVideo.executable()

    def _get_executable(self, button):
        return self.get_default_executable(button)

    def _get_command_args(self, button):
        export_path = os.path.join(
            self.export_path.get(),
            datetime.now().strftime("Export_%y_%m_%d__%H_%M"),
            self.export_name.get()
        )
        preset = self.conversion_preset.get_preset()
        source = self._get_edited_path(button)
        sound_file = self.sound_path()

        if preset:
            parameters = preset.get_parameters()
        else:
            parameters = dict()

        if sound_file:
            parameters["sound_file"] = sound_file

        for key, value in self.parameters.get_parameters().items():
            if value:
                parameters[key] = value

        if ';' in source:
            sources = source.split(';')
            if platform.system() == 'Windows':
                suffix = '.bat'
            else:
                suffix = '.sh'
            if not os.path.exists(export_path):
                os.makedirs(export_path)
            elif os.path.isfile(export_path):
                export_path = os.path.dirname(export_path)
            with tempfile.NamedTemporaryFile(mode='w', suffix=suffix, delete=False) as script_fp:
                for source in sources:
                    basename = os.path.splitext(os.path.basename(source))[0]
                    destination = os.path.join(export_path, basename)
                    args = ConvertVideo.build_command_args(source, destination, **parameters)
                    script_fp.write(subprocess.list2cmdline(args) + '\n')
            os.chmod(script_fp.name, 0o770)
            return [script_fp.name]

        args = ConvertVideo.build_command_args(source, export_path, verbose=True,
                                               **parameters)
        logging.getLogger('kabaret.smks_studio.video').debug(repr(args))
        return args

    def _on_conversion_end(self, process, result):
        logger = logging.getLogger('kabaret.smks_studio.video')
        if not result:
            logger.error(
                "Conversion failed ! Please see log for more details"
            )
        else:
            logger.info("Conversion succeed !")

    def thread_ffmpeg(self, popen, logger):
        def _parse_duration(line):
            duration = line.split(',')[0].split(':')[1:]
            duration = [float(d) for d in duration]
            duration = duration[0] * 3600 + duration[1] * 60 + duration[2]
            return duration

        duration = None
        frame_rate = self.parameters.get_parameters()['frame_rate']
        output_file = ""

        while True:
            line = popen.stdout.readline()
            if not line:
                break

            line = line.decode().strip()

            if line.startswith('Duration:'):
                duration = _parse_duration(line)

            if line.startswith('frame=') and duration:
                frame = re.findall('\d+', line)
                logger.info("Conversion in progress...\nprogress:%s" % (int(frame[0]) / (duration * frame_rate) * 100))

            if line.startswith('Output #0'):
                output_file = line.split(' ')[4].strip(':\'')

        popen.wait()
        logger.info("Conversion in progress...\nprogress:100")
        logger.info("Conversion done!\nGenerated file: {}".format(output_file))

    def run(self, button):
        import subprocess
        import re

        if button in [self.CANCEL, self.FAIL]:
            return

        name = self.export_name.get()

        if '<' in name or '>' in name:
            matcher = re.compile(r"<.*>")
            name = matcher.sub("", name)
            self.export_name.set(name)

        self.message.set('Running the %s.' % (self.EDITOR_NAME,))

        command_args = self._get_command_args(button)

        # use /K instead of /C to keep shell open ?
        # command_args = ['start', 'cmd', '/K'] + command_args
        command_args = command_args + ['-progress', '-', '-nostats']

        logger = logging.getLogger('kabaret.smks_studio.project')

        popen = subprocess.Popen(command_args, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                                 env = os.environ)

        x = threading.Thread(target = self.thread_ffmpeg, args = [popen, logger])
        x.start()

        if self.TRACK_PROCESS:
            self.popen = popen


class VideoPlayerChoice(flow.values.ChoiceValue):
    CHOICES = {
        VLC.EDITOR_NAME: VLC.get_default_executable(),
        PDPlayer.EDITOR_NAME: PDPlayer.get_default_executable(),
        QuickTime.EDITOR_NAME: QuickTime.get_default_executable(),
        MediaPlayerClassic.EDITOR_NAME: MediaPlayerClassic.get_default_executable()
    }

    @classmethod
    def get_default(cls):
        return next(iter((cls.CHOICES.keys())))

    def choices(self):
        return [key for key, executable in self.CHOICES.items() if executable]

    def get_player(self):
        return self.CHOICES[self.get()]


class VideoPlayersAction(EditAction):
    ICON = 'player'

    _DEFAULT_EDITORS = []
    _EDITORS = []

    TRACK_PROCESS = False
    EDITOR_NAME = 'VideoPlayer'

    _edited = flow.Parent()
    player = flow.Param(VideoPlayerChoice.get_default(), VideoPlayerChoice)

    def _get_executable(self, button):
        return self.player.get_player()

    def _get_edited_object(self):
        return self._edited
