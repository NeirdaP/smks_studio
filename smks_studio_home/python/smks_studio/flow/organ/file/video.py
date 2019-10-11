import os

from kabaret import flow

from ..action.edit_action import EditAction



class MediaPlayerClassic(EditAction):
    EDITOR_NAME = 'Media Player Classic'

    _item = flow.Parent()

    def _get_edited_path(self, button):
        path = self._item.full_path.get().replace('/', '\\')
        return path

    def _get_executable(self, button):
        return r"C:\Program Files (x86)\K-Lite Codec Pack\Media Player Classic\mpc-hc.exe"

    def _get_edited_object(self):
        return self._item


class VLC(EditAction):
    EDITOR_NAME = 'VLC'

    _item = flow.Parent()

    def _get_edited_path(self, button):
        path = self._item.full_path.get().replace('/', '\\')
        return path

    def _get_executable(self, button):
        p = r'C:\Program Files (x86)\VideoLAN\VLC\vlc.exe'
        if os.path.exists(p):
            return p

        p = r"C:\Program Files\VideoLAN\VLC\vlc.exe"
        return p

    def _get_edited_object(self):
        return self._item


class QuickTime(EditAction):
    ICON = 'quicktime'

    EDITOR_NAME = 'QuickTime'

    _item = flow.Parent()

    def _get_edited_path(self, button):
        path = self._item.full_path.get().replace('/', '\\')
        return path

    def _get_executable(self, button):
        path = r'C:\Program Files (x86)\(x86)\QuickTime\QuickTimePlayer.exe'
        if not os.path.exists(path):
            path = r'C:\Program Files (x86)\QuickTime\QuickTimePlayer.exe'
        return path

    def _get_edited_object(self):
        return self._item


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
        if not self.get():
            self.set(self.choices()[0])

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
        if not self.get():
            self.set(self.choices()[0])

    def choices(self):
        if not self.codecs:
            self.codecs = ConvertVideo.available_video_codecs()
        return self.codecs

    def get_codec(self):
        return self.get().split(':', 1)[0].lower()


class ConvertAudioCodec(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(ConvertAudioCodec, self).__init__(parent, name)
        self.codecs = []
        if not self.get():
            self.set(self.choices()[0])

    def choices(self):
        if not self.codecs:
            self.codecs = ConvertVideo.available_audio_codecs()
        return self.codecs

    def get_codec(self):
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

    output_video_format = flow.Param("-------------", ConvertVideoFormat)
    output_video_codec = flow.Param("-------------", ConvertVideoCodec)
    output_pixel_format = flow.Param("-------------", ConvertPixelFormat)
    frame_rate = flow.Param(25)
    frame_width = flow.Param(0).ui(label="Width (use source width by default)")
    frame_height = flow.Param(0).ui(label="Height (use source height by default)")
    video_bits_rate = flow.Param(0).ui(label="Video bits rate (in Kbits/s)")
    output_audio_codec = flow.Param("-------------", ConvertAudioCodec)
    audio_sampling_frequency = flow.Param("").ui(label="Audio Sampling (in Hz)")
    audio_bits_rate = flow.Param(0).ui(label="Audio bits rate (in Kbits/s)")

    remove = flow.Child(RemoveConversionParameters)

    def get_parameters(self):
        return dict(
            output_video_format=self.output_video_format.get_format(),
            output_video_codec=self.output_video_codec.get_codec(),
            output_pixel_format=self.output_pixel_format.get_format(),
            frame_rate=self.frame_rate.get(),
            resolution=(self.frame_width.get(), self.frame_height.get()),
            video_bits_rate=self.video_bits_rate.get(),
            output_audio_codec=self.output_audio_codec.get_codec(),
            audio_sampling_frequency=self.audio_sampling_frequency.get(),
            audio_bits_rate=self.audio_bits_rate.get(),
        )


class ConvertVideo(EditAction):

    EDITOR_NAME = 'FFmpeg'

    _item = flow.Parent()

    IMG_EXT = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png']
    AUDIO_EXT = ['.wav', '.mp3', '.flac']

    @classmethod
    def executable(cls):
        return r"I:\bin\ffmpeg\20190519-fbdb3aa-win64-static\bin\ffmpeg.exe"

    @classmethod
    def get_pattern_from_sequence_directory(cls, source_path):
        for file in os.listdir(source_path):
            for img_ext in cls.IMG_EXT:
                if file.lower().endswith(img_ext):
                    start_number, end_number = -1, -1
                    for i in range(len(file)-1, 0, -1):
                        if file[i].isdigit():
                            end_number = start_number = i
                            while file[start_number].isdigit():
                                start_number = start_number - 1
                            break
                    if start_number > 0:
                        return file[:start_number+1] + '%' + '0%dd' % (end_number-start_number) + file[end_number+1:]


    @classmethod
    def find_audio_file(cls, source_path):
        for file in os.listdir(source_path):
            for ext in cls.AUDIO_EXT:
                if file.lower().endswith(ext):
                    return os.path.join(source_path, file)
        return None

    @classmethod
    def get_video_info(cls, source_path):
        import subprocess
        import re

        result = {}
        process = subprocess.Popen([cls.executable(), '-i', source_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        output = process.communicate()
        match = re.search("Duration:\s+(\d+):(\d+):(\d+)\.(\d+),", output[1])
        if match:
            result["hours"] = match.group(1)
            result["minutes"] = match.group(2)
            result["seconds"] = match.group(3)
            result["mseconds"] = match.group(4)
        match = re.search("Video:(.| )+\n", output[1])
        if match:
            match = re.search("(\d+)x(\d+),", match.group())
            if match:
                result["width"] = match.group(1)
                result["height"] = match.group(2)
        return result

    @classmethod
    def get_sequence_info(cls, source_path, frame_rate):
        import subprocess
        import re

        result = {}
        pattern = cls.get_pattern_from_sequence_directory(source_path)
        if pattern:
            source_path = os.path.join(source_path, pattern)
        process = subprocess.Popen([cls.executable(), '-f', 'image2', '-r', str(frame_rate), '-i', source_path],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        output = process.communicate()
        match = re.search("Duration:\s+(\d+):(\d+):(\d+)\.(\d+),", output[1])
        if match:
            result["hours"] = match.group(1)
            result["minutes"] = match.group(2)
            result["seconds"] = match.group(3)
            result["mseconds"] = match.group(4)
        match = re.search("Video:(.| )+\n", output[1])
        if match:
            match = re.search("(\d+)x(\d+),", match.group())
            if match:
                result["width"] = match.group(1)
                result["height"] = match.group(2)
        return result

    @classmethod
    def build_command_args(cls, source_path, destination_path, output_video_format, frame_rate, resolution=(0, 0),
                            sound_file="", output_video_codec="", output_pixel_format="",
                            video_bits_rate=0, output_audio_codec="",
                            audio_sampling_frequency=0, audio_bits_rate=0, double_audio=True):

        args = [cls.executable()]
        if os.path.isdir(source_path):
            args += ['-f', 'image2', '-r', str(frame_rate)]
            pattern = cls.get_pattern_from_sequence_directory(source_path)
            if not pattern:
                raise RuntimeError("Cannot find images in %r" % source_path)
            if not sound_file:
                sound_file = cls.find_audio_file(source_path)
            source_path = os.path.join(source_path, pattern)

        args += ['-i', source_path]
        if sound_file:
            args += ['-i', sound_file, '-map', '1:a']
            if double_audio:
                args += ['-filter_complex', '[1:a]channelsplit']
            args += ['-metadata:s:a', 'language=fra']
        elif os.path.isfile(source_path):
            args += ['-map', '0:a']
            if double_audio:
                args += ['-filter_complex', '[0:a]channelsplit']
            args += ['-metadata:s:a', 'language=fra']
        args += ['-map', '0:v']
        args += ['-f', output_video_format]
        args += ['-r', str(frame_rate)]

        if output_video_codec:
            args += ['-c:v', output_video_codec]
        if output_audio_codec:
            args += ['-c:a', output_audio_codec]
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

        args += ['-threads', '0']
        if not destination_path.endswith(output_video_format):
            destination_path += '.' + output_video_format
        args.append(destination_path)
        try:
            os.makedirs(os.path.dirname(destination_path))
        except OSError:
            pass
        return args

    @classmethod
    def available_formats(cls):
        """
        :return: all formats which can be read and exported by ffmpeg ('DE' = Demuxing/Muxing)
        """
        import subprocess
        args = [cls.executable(), '-formats']
        out = subprocess.check_output(args)
        formats = [format for format in out.replace('\r', '').split('\n') if ' DE ' in format or ' E ' in format]
        formats = [format.replace(' DE ', ' E ').replace(' E ', '').strip() for format in formats]
        result = []
        for format in formats:
            format = format.lower()
            if 'video' in format or 'mpeg' in format or 'mov' in format:
                format = format.replace('\t', ' ').strip().split(' ')
                format = [c for c in format if c]
                result.append(format[0].upper() + ':\t' + ' '.join(format[1:]))
        return result


    @classmethod
    def available_pixel_formats(cls):
        """
        :return: all formats which can be read and exported by ffmpeg ('DE' = Demuxing/Muxing)
        """
        import subprocess
        args = [cls.executable(), '-pix_fmts']
        out = subprocess.check_output(args)
        formats = [format for format in out.replace('\r', '').split('\n') if 'IO' in format and ' 3 ' in format]
        formats = [format.strip().split(' ', 1)[1] for format in formats]
        result = []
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
        args = [cls.executable(), '-codecs']
        out = subprocess.check_output(args)
        codecs = [codec for codec in out.replace('\r', '').split('\n') if 'DEV' in codec]
        codecs = [codec.strip().split(' ', 1)[1] for codec in codecs]
        result = []
        for codec in codecs:
            codec = codec.lower()
            if 'video' in codec or 'h26' in codec or 'apple' in codec:
                codec = codec.replace('\t', ' ').strip().split(' ')
                codec = [c for c in codec if c]
                result.append(codec[0].upper() + ':\t' + ' '.join(codec[1:]))
        return result

    @classmethod
    def available_audio_codecs(cls):
        """
        :return: all video codecs which can be exported by ffmpeg ('EV' = Encoding video)
        """
        import subprocess
        args = [cls.executable(), '-codecs']
        out = subprocess.check_output(args)
        codecs = [codec for codec in out.replace('\r', '').split('\n') if 'DEA' in codec]
        codecs = [codec.strip().split(' ', 1)[1] for codec in codecs]
        result = []
        for codec in codecs:
            codec = codec.lower()
            if 'audio' in codec or 'h26' in codec or 'apple' in codec:
                codec = codec.replace('\t', ' ').strip().split(' ')
                codec = [c for c in codec if c]
                result.append(codec[0].upper() + ':\t' + ' '.join(codec[1:]))
        return result

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Not Yet Available']

    def run(self, button):
        pass

    def _get_edited_path(self, button):
        path = self._item.full_path.get().replace('/', '\\')
        return path

    def _get_executable(self, button):
        return self.executable()
