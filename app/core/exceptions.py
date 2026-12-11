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


# ----- Stage 5 로그인 -----
class InvalidCredentialsError(Exception):
    """로그인 실패: 이메일 없음, 탈퇴 회원, 비밀번호 불일치를 구분하지 않는다"""


class InvalidTokenError(Exception):
    """토큰 검증 실패: 서명 오류, 만료, 필수 항목 누락, 종류(access/refresh) 불일치"""


# ----- Stage 5 ② 내 정보 -----
class InvalidCurrentPasswordError(Exception):
    """비밀번호 변경 시 현재 비밀번호 불일치 (401이 아니라 400으로 응답)"""


# ----- Stage 5 ④ 관리자 -----
class SelfRoleChangeError(Exception):
    """관리자가 본인의 권한을 바꾸려 할 때 (관리자가 0명이 되는 것을 막는다)"""
