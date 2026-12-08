class UserNotFoundError(Exception):
    pass


class DuplicateEmailError(Exception):
    pass


class UserDeletionConflictError(Exception):
    pass

class DuplicatePhoneNumberError(Exception):
    pass


class PatientNotFoundError(Exception):
    pass


class MedicalRecordNotFoundError(Exception):
    pass


class DuplicateChartNumberError(Exception):
    pass


class InvalidImageExtensionError(Exception):
    pass


class XrayImageNotFoundError(Exception):
    """진료기록의 X-ray 주소가 DB에 없거나, 파일이 디스크에 없을 때"""
