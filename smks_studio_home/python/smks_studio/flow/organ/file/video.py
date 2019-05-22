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
        return self.get().replace('\t', ' ').split(' ', 1)[0]


class ConvertVideoCodec(flow.values.ChoiceValue):

    def __init__(self, parent, name):
        super(ConvertVideoCodec, self).__init__(parent, name)
        self.codecs = []
        if not self.get():
            self.set(self.choices()[0])

    def choices(self):
        if not self.codecs:
            self.codecs = ConvertVideo.available_codecs()
        return self.codecs

    def get_codec(self):
        return self.get().replace('\t', ' ').split(' ', 1)[0]


class ConvertVideo(EditAction):

    EDITOR_NAME = 'FFmpeg'

    _item = flow.Parent()

    IMG_EXT = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png']

    @classmethod
    def executable(cls):
        return r"I:\bin\ffmpeg\20190519-fbdb3aa-win64-static\bin\ffmpeg.exe"

    @classmethod
    def convert(cls, source_path, destination_path, output_format='mp4', sound_file=""):
        import subprocess
        args = [cls.executable(), '-i', source_path, '-map', '0:v']
        if sound_file:
            args += ['-i', sound_file, '-map', '1:a']
        if not destination_path.endswith(output_format):
            destination_path += output_format
        args.append(destination_path)
        subprocess.check_call(args)

    @classmethod
    def get_pattern_from_sequence_directory(cls, source_path):
        for file in os.listdir(source_path):
            for img_ext in cls.IMG_EXT:
                if file.lower().endswith(img_ext):
                    filename_parts = file.rsplit('0', 1)
                    if len(filename_parts) > 1:
                        i = 0
                        for character in filename_parts[-1]:
                            if not character.isdigit():
                                break
                            i = i + 1
                        return filename_parts[0] + '%' + '0%dd' % (i+1) + filename_parts[1][i:]


    @classmethod
    def convert_sequences(cls, source_path, frame_rate, destination_path, output_format='mp4',
                          output_codec='', sound_file=""):
        import subprocess
        args = [cls.executable()]
        args += ['-f', 'image2', '-framerate', str(frame_rate)]
        pattern = cls.get_pattern_from_sequence_directory(source_path)
        if not pattern:
            raise RuntimeError("Cannot find images in %r" % source_path)
        args += ['-i', os.path.join(source_path, pattern)]
        if sound_file:
            args += ['-i', sound_file, '-map', '1:a']
        args += ['-map', '0:v']
        args += ['-f', output_format]
        if output_codec:
            args += ['-c:v', output_codec]
        if not destination_path.endswith(output_format):
            destination_path += '.' + output_format
        args.append(destination_path)
        try:
            os.makedirs(os.path.dirname(destination_path))
        except OSError:
            pass
        subprocess.check_call(args)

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
                result.append(format)
        return result

    @classmethod
    def available_codecs(cls):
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
                result.append(codec)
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
