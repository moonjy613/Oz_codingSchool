class UserNotFoundError(Exception):
    pass


class DuplicateEmailError(Exception):
    pass


class UserDeletionConflictError(Exception):
    pass

class DuplicatePhoneNumberError(Exception):
    pass