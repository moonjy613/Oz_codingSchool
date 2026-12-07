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
