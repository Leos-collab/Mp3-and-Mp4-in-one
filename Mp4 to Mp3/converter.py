import os
import subprocess
import sys
from pathlib import Path

SUPPORTED_EXTENSIONS = (
    ".mp4", ".mkv", ".avi", ".mov", ".flv", ".wmv", ".webm", ".m4v", ".3gp", ".ts"
)


def convert_video_to_mp3(
    video_path: str,
    output_path: str = None,
    bitrate: str = "192k",
    overwrite: bool = True
) -> str:
    """
    Converte um arquivo de vídeo para MP3 utilizando o FFmpeg.

    :param video_path: Caminho completo para o arquivo de vídeo.
    :param output_path: Caminho de saída desejado para o MP3 (opcional).
    :param bitrate: Taxa de bits do áudio (ex.: '128k', '192k', '320k').
    :param overwrite: Se True, sobrescreve o arquivo existente sem perguntar.
    :return: Caminho do arquivo MP3 gerado.
    """
    input_file = Path(video_path).resolve()

    if not input_file.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {input_file}")

    if not output_path:
        output_file = input_file.with_suffix(".mp3")
    else:
        output_file = Path(output_path).resolve()
        # Se o usuário passou um diretório em vez de arquivo
        if output_file.is_dir():
            output_file = output_file / f"{input_file.stem}.mp3"

    # Garante que o diretório de destino exista
    output_file.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-i", str(input_file),
        "-vn",                 # Sem vídeo
        "-acodec", "libmp3lame",
        "-b:a", str(bitrate),  # Bitrate do áudio
        "-ar", "44100",        # Taxa de amostragem padrão
    ]

    if overwrite:
        cmd.append("-y")
    else:
        cmd.append("-n")

    cmd.append(str(output_file))

    # Executa o FFmpeg ocultando a janela no Windows
    startupinfo = None
    if sys.platform == "win32":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = 0  # SW_HIDE

    process = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        startupinfo=startupinfo
    )

    if process.returncode != 0:
        raise RuntimeError(f"Erro durante a conversão do FFmpeg:\n{process.stderr}")

    return str(output_file)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python converter.py <caminho_do_video> [bitrate: 128k|192k|320k]")
        print("Exemplo: python converter.py \"meu_video.mp4\" 320k")
        sys.exit(1)

    input_vid = sys.argv[1]
    b_rate = sys.argv[2] if len(sys.argv) > 2 else "192k"

    try:
        print(f"Convertendo '{input_vid}'...")
        mp3_result = convert_video_to_mp3(input_vid, bitrate=b_rate)
        print(f"Sucesso! Arquivo MP3 salvo em:\n{mp3_result}")
    except Exception as e:
        print(f"Falha na conversão: {e}")
        sys.exit(1)
