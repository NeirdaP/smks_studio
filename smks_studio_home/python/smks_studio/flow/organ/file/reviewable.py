import os

from kabaret import flow

from ..file.file import Folder
from ..file.browsing.browser import PDPlayer
from .video import ConvertVideoAction
from .reversion_file import ReversionFolder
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


class ExportSequenceAction(ConvertVideoAction):

    _folder = flow.Parent()

    def source_path(self):
        return self._folder.path()


class ReviewableFolder(ReversionFolder):

    review = flow.Child(FolderReview)
    reviews = flow.Child(ReviewsFolder)
    export = flow.Child(ExportSequenceAction)
