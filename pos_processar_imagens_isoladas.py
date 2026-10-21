from __future__ import annotations

import io
import re
import shutil
import time
from pathlib import Path

import pandas as pd
import requests
from PIL import Image
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


ROOT_DIR = Path(__file__).resolve().parent
CATALOGO_PATH = ROOT_DIR / "data" / "processed" / "catalogo_renner_consolidado.csv"
BACKUP_PATH = CATALOGO_PATH.with_suffix(".csv.bak")
RELATORIO_PATH = ROOT_DIR / "data" / "processed" / "relatorio_imagens_isoladas.csv"

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


def criar_sessao() -> requests.Session:
    sessao = requests.Session()
    sessao.headers.update({"User-Agent": USER_AGENT})
    retry = Retry(
        total=2,
        connect=2,
        read=2,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    sessao.mount("http://", adapter)
    sessao.mount("https://", adapter)
    return sessao


def candidatos_url(url: str) -> list[str]:
    """Retorna alternativas de imagem isolada, sem repetir a URL original."""
    if "imgmarketplace.lojasrenner.com.br" in url and url.endswith("/0.jpeg"):
        return [url[:-7] + "/1.jpeg"]

    if "img.lojasrenner.com.br" in url:
        match = re.search(r"/medium/(\d+)\.jpg$", url)
        if match:
            indice_atual = int(match.group(1))
            return [url[: match.start()] + "/medium/13.jpg"] if indice_atual != 13 else []

    return []


def validar_imagem(sessao: requests.Session, url: str) -> tuple[bool, str]:
    try:
        resposta = sessao.get(url, timeout=(8, 20))
        resposta.raise_for_status()
        content_type = resposta.headers.get("Content-Type", "").lower()
        if not content_type.startswith("image/"):
            return False, f"content-type inválido: {content_type or 'ausente'}"
        with Image.open(io.BytesIO(resposta.content)) as imagem:
            imagem.verify()
        return True, f"{resposta.status_code} {content_type}"
    except (requests.RequestException, OSError, ValueError) as exc:
        return False, str(exc)


def executar_atualizacao() -> None:
    if not CATALOGO_PATH.exists():
        raise FileNotFoundError(f"Catálogo não encontrado: {CATALOGO_PATH}")

    df = pd.read_csv(CATALOGO_PATH)
    if "image" not in df.columns:
        raise ValueError("O catálogo não possui a coluna 'image'.")

    shutil.copy2(CATALOGO_PATH, BACKUP_PATH)
    sessao = criar_sessao()
    relatorio = []
    alteradas = 0

    for indice, url_original in df["image"].items():
        url_original = str(url_original)
        url_final = url_original
        status = "mantida"
        detalhe = "sem alternativa conhecida"

        for candidata in candidatos_url(url_original):
            valida, detalhe_teste = validar_imagem(sessao, candidata)
            if valida:
                url_final = candidata
                status = "isolada"
                detalhe = detalhe_teste
                alteradas += 1
                break
            detalhe = detalhe_teste
            time.sleep(0.08)

        df.at[indice, "image"] = url_final
        relatorio.append(
            {
                "id_produto": df.at[indice, "id_produto"],
                "url_original": url_original,
                "url_final": url_final,
                "status": status,
                "detalhe": detalhe,
            }
        )

        if (indice + 1) % 50 == 0 or indice + 1 == len(df):
            print(f"Progresso: {indice + 1}/{len(df)} imagens verificadas.")

    df.to_csv(CATALOGO_PATH, index=False)
    pd.DataFrame(relatorio).to_csv(RELATORIO_PATH, index=False)

    print("\nProcessamento concluído.")
    print(f"URLs atualizadas: {alteradas}")
    print(f"URLs mantidas: {len(df) - alteradas}")
    print(f"Backup: {BACKUP_PATH}")
    print(f"Relatório: {RELATORIO_PATH}")


if __name__ == "__main__":
    executar_atualizacao()
