from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateStudentPhotoStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(
            location=settings.STUDENT_PRIVATE_MEDIA_ROOT,
            base_url='/private-student-media/',
        )
