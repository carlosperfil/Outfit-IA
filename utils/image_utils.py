import base64
import io

import requests
from PIL import Image


def pil_to_base64(img: Image.Image, max_width: int = 480) -> str:
    """Converte uma imagem PIL para uma data URI JPEG redimensionada."""
    img_copy = img.copy()
    ratio = max_width / img_copy.width
    new_size = (max_width, int(img_copy.height * ratio))
    img_copy = img_copy.resize(new_size, Image.LANCZOS)
    buffer = io.BytesIO()
    img_copy.save(buffer, format="JPEG", quality=85)
    encoded = base64.b64encode(buffer.getvalue()).decode()
    return f"data:image/jpeg;base64,{encoded}"


def recortar_peca(img: Image.Image, categoria: str | None = None) -> Image.Image:
    """Recorta uma imagem para focar na região da peça de roupa."""
    width, height = img.size
    margin_x = int(width * 0.08)

    if categoria == "Parte de Cima":
        top, bottom = int(height * 0.12), int(height * 0.58)
    elif categoria == "Parte de Baixo":
        top, bottom = int(height * 0.38), int(height * 0.88)
    else:
        top, bottom = int(height * 0.10), int(height * 0.78)

    return img.crop((margin_x, top, width - margin_x, bottom))


def descarregar_imagem_url(url: str) -> Image.Image | None:
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=5,
        )
        if response.status_code == 200:
            return Image.open(io.BytesIO(response.content)).convert("RGB")
    except (requests.RequestException, OSError):
        return None
    return None
