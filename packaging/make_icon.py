# 수정일시: 2026-12-10 11:05
"""로고 PNG로 아이콘을 만든다: dist/icon/timesnap.ico(16~256)·timesnap.png(256, 창 아이콘)·wizard_small_55/110.bmp(설치 화면
오른쪽 위)·wizard_large_164/328.bmp(설치 첫·끝 화면 왼쪽, 흰 바탕 가운데 로고).
흰 바탕 로고면 흰색을 투명으로 바꾸고(가장자리 부드러움 유지) 마크만 정사각에 가운데로 놓는다. 로고 원본과 결과는 git에 넣지 않는다.
쓰기: python packaging/make_icon.py <로고.png>
"""
import sys
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "dist" / "icon"


def clear_white(image: Image.Image) -> Image.Image:
    """흰 바탕 위 색 마크: 파랑이 흰색(255)에서 빠진 만큼을 불투명도로 잡고 흰색을 빼 원래 색을 되살린다(노랑·빨강 계열 마크용)."""
    pixels = []
    for r, g, b, a in image.get_flattened_data():
        if a < 255:                                   # 이미 투명 바탕이면 그대로
            return image
        alpha = (255 - b) / 255
        if alpha <= 0.02:
            pixels.append((0, 0, 0, 0))
            continue
        pixels.append(tuple(max(0, min(255, round((v - (1 - alpha) * 255) / alpha))) for v in (r, g, b)) + (round(alpha * 255),))
    image.putdata(pixels)
    return image


def main(source: str) -> None:
    image = clear_white(Image.open(source).convert("RGBA"))
    mark = image.crop(image.getchannel("A").point(lambda a: 255 if a >= 16 else 0).getbbox())
    side = round(max(mark.size) * 1.08)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(mark, ((side - mark.width) // 2, (side - mark.height) // 2), mark)
    OUT.mkdir(parents=True, exist_ok=True)
    big = square.resize((256, 256), Image.LANCZOS)
    big.save(OUT / "timesnap.png")
    big.save(OUT / "timesnap.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    for size in (55, 110):                            # Inno Setup 설치 화면 오른쪽 위(100%·200%), 흰 바탕 bmp
        small = Image.new("RGB", (size, size), "white")
        icon = square.resize((size, size), Image.LANCZOS)
        small.paste(icon, (0, 0), icon)
        small.save(OUT / f"wizard_small_{size}.bmp")
    for width in (164, 328):                          # 설치 첫·끝 화면 왼쪽(100%·200%, 164x314 비율)
        large = Image.new("RGB", (width, width * 314 // 164), "white")
        side = width * 3 // 4
        icon = square.resize((side, side), Image.LANCZOS)
        large.paste(icon, ((width - side) // 2, (large.height - side) // 2), icon)
        large.save(OUT / f"wizard_large_{width}.bmp")
    print(f"만듦: {OUT}")


if __name__ == "__main__":
    main(sys.argv[1])
