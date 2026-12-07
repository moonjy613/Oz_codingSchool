import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.exceptions import InvalidImageExtensionError


# app/core/files.py → app/core → app → 프로젝트 폴더(team1)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
XRAY_DIR = BASE_DIR / "media" / "xray-images"
XRAY_URL_PREFIX = "/media/xray-images/"
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg"}

async def save_xray_image(xray_image: UploadFile) -> str:
    """업로드 이미지를 media/xray-images/에 UUID와 소문자 확장자로 저장한다.

    DB에 넣을 /media/xray-images/<파일명> 주소를 반환한다.
    확장자는 대소문자 구분 없이 .png, .jpg, .jpeg만 허용하며,
    그 외의 확장자는 InvalidImageExtensionError를 발생시킨다.
    """

    # 1. 확장자 확인: "Chest.PNG" -> ".png" (대소문자 무시)
    extension = Path(xray_image.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise InvalidImageExtensionError()

    # 2. 폴더가 없으면 만들기
    XRAY_DIR.mkdir(parents=True, exist_ok=True)

    # 3. 겹치지 않는 새 이름으로 저장
    file_name = f"{uuid.uuid4().hex}{extension}"
    content = await xray_image.read()
    (XRAY_DIR / file_name).write_bytes(content)

    # 4. DB에 넣을 주소를 돌려주기
    return f"{XRAY_URL_PREFIX}{file_name}"
    


def delete_xray_images(image_urls: list[str]) -> None:
    """DB에 저장된 /media/xray-images/<파일명> 주소 목록으로 실제 파일을 삭제한다."""
    for image_url in image_urls:
        # 주소에서 파일 이름만 꺼내 xray-images 폴더 안에서만 지운다
        file_name = Path(image_url).name
        (XRAY_DIR / file_name).unlink(missing_ok=True)
    
