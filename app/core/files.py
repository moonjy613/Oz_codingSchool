import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.exceptions import InvalidImageExtensionError


async def save_xray_image(xray_image: UploadFile) -> str:
    """업로드 이미지를 media/xray-images/에 UUID와 소문자 확장자로 저장한다.

    DB에 넣을 /media/xray-images/<파일명> 주소를 반환한다.
    확장자는 대소문자 구분 없이 .png, .jpg, .jpeg만 허용하며,
    그 외의 확장자는 InvalidImageExtensionError를 발생시킨다.
    """
    # TODO [MJY] X-ray 이미지 파일 저장을 구현해주세요
    raise NotImplementedError("TODO [MJY]")


def delete_xray_images(image_urls: list[str]) -> None:
    """DB에 저장된 /media/xray-images/<파일명> 주소 목록으로 실제 파일을 삭제한다."""
    # TODO [MJY] X-ray 이미지 파일 삭제를 구현해주세요
    raise NotImplementedError("TODO [MJY]")
