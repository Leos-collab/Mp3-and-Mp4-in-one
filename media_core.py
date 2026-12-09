"""Módulo central unificado para download (MP3/MP4) e conversão local (MP4 -> MP3)."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

import yt_dlp

SUPPORTED_VIDEO_EXTENSIONS = (
    ".mp4", ".mkv", ".avi", ".mov", ".flv", ".wmv", ".webm", ".m4v", ".3gp", ".ts"
)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def format_bytes(size: float) -> str:
    """Formata um tamanho em bytes para uma string legível."""
    if not size:
        return "0 B"
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024.0:
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{value:.1f} TB"


def _windows_hidden_startupinfo():
    """Retorna STARTUPINFO para ocultar janelas de console do FFmpeg no Windows."""
    if sys.platform != "win32":
        return None
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = 0  # SW_HIDE
    return startupinfo


def get_ffmpeg_path() -> str:
    """Localiza o binário do FFmpeg no PATH ou nos pacotes WinGet do Windows."""
    path_bin = shutil.which("ffmpeg")
    if path_bin:
        return path_bin

    local_app_data = os.environ.get("LOCALAPPDATA", "")
    winget_dir = os.path.join(local_app_data, "Microsoft", "WinGet", "Packages")
    if os.path.exists(winget_dir):
        for root, _, files in os.walk(winget_dir):
            if "ffmpeg.exe" in files:
                return os.path.join(root, "ffmpeg.exe")

    return "ffmpeg"


def clean_url(url: str) -> str:
    """Normaliza URLs do YouTube, TikTok e Instagram (incluindo links /share/)."""
    url = url.strip()
    url = re.sub(r"instagram\.com/share/(reel|p)/", r"instagram.com/\1/", url)
    return url


def merge_leftover_streams(output_dir: str) -> None:
    """
    Verifica arquivos residuais separados (.fXXX.mp4 e .fXXX.m4a)
    e mescla automaticamente em um único arquivo .mp4 com áudio AAC.
    """
    if not os.path.exists(output_dir):
        return

    ffmpeg_bin = get_ffmpeg_path()
    files = os.listdir(output_dir)
    video_parts = {}
    audio_parts = {}

    for filename in files:
        full_path = os.path.join(output_dir, filename)
        m_vid = re.match(r"^(.*?)\.f\w+\.(mp4|webm|mkv)$", filename, re.IGNORECASE)
        if m_vid:
            video_parts[m_vid.group(1)] = full_path

        m_aud = re.match(r"^(.*?)\.f\w+\.(m4a|webm|opus|mp3|aac)$", filename, re.IGNORECASE)
        if m_aud:
            audio_parts[m_aud.group(1)] = full_path

    startupinfo = _windows_hidden_startupinfo()

    for base_name, vid_file in video_parts.items():
        if base_name not in audio_parts:
            continue

        aud_file = audio_parts[base_name]
        final_mp4 = os.path.join(output_dir, f"{base_name}.mp4")
        temp_mp4 = os.path.join(output_dir, f"{base_name}.temp.mp4")

        if os.path.exists(temp_mp4):
            try:
                os.remove(temp_mp4)
            except OSError:
                pass

        cmd = [
            ffmpeg_bin, "-y",
            "-i", vid_file,
            "-i", aud_file,
            "-c:v", "copy",
            "-c:a", "aac",
            "-movflags", "+faststart",
            final_mp4,
        ]
        try:
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                startupinfo=startupinfo,
                check=True,
            )
            if os.path.exists(final_mp4) and os.path.getsize(final_mp4) > 0:
                for leftover in (vid_file, aud_file):
                    try:
                        os.remove(leftover)
                    except OSError:
                        pass
        except Exception:
            pass


def _build_format_options(mode: str, quality: str, mp3_bitrate: str) -> dict:
    """Monta as opções de formato e pós-processamento do yt-dlp para MP3 ou MP4."""
    if mode == "mp3":
        bitrate_num = str(mp3_bitrate).lower().replace("k", "")
        return {
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": bitrate_num,
            }],
        }

    # Modo MP4: suporta vídeos horizontais (height) e verticais (width)
    height_limits = {"1080p": 1080, "720p": 720, "480p": 480}
    limit = height_limits.get(quality)
    if limit:
        ydl_format = (
            f"(bestvideo*[height<={limit}]/bestvideo*[width<={limit}])+bestaudio/"
            f"(best[height<={limit}]/best[width<={limit}])/best"
        )
    else:
        ydl_format = "bestvideo*+bestaudio/best"

    return {
        "format": ydl_format,
        "merge_output_format": "mp4",
        "postprocessor_args": {"merger": ["-c:v", "copy", "-c:a", "aac"]},
    }


def download_media(
    url: str,
    output_dir: str,
    mode: str = "mp4",
    quality: str = "best",
    mp3_bitrate: str = "192",
    progress_callback: Optional[Callable[[dict], None]] = None,
) -> str:
    """
    Baixa áudio (MP3) ou vídeo (MP4) de YouTube, TikTok, Instagram e outras plataformas.

    :param url: URL do vídeo/áudio.
    :param output_dir: Pasta de destino.
    :param mode: 'mp3' ou 'mp4'.
    :param quality: 'best', '1080p', '720p' ou '480p' (para mode='mp4').
    :param mp3_bitrate: '128', '192', '256' ou '320' (para mode='mp3').
    :param progress_callback: Função chamada com dicionário de progresso.
    :return: Título do item baixado.
    """
    cleaned_url = clean_url(url)
    os.makedirs(output_dir, exist_ok=True)
    ffmpeg_bin = get_ffmpeg_path()

    def progress_hook(data):
        if not progress_callback:
            return
        status = data.get("status")
        if status == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            downloaded = data.get("downloaded_bytes", 0)
            percent = (downloaded / total * 100.0) if total > 0 else 0.0
            progress_callback({
                "status": "downloading",
                "percent": percent,
                "downloaded_bytes": downloaded,
                "total_bytes": total,
                "speed": data.get("speed") or 0,
                "eta": data.get("eta") or 0,
                "filename": os.path.basename(data.get("filename", "")),
            })
        elif status == "finished":
            progress_callback({
                "status": "processing",
                "percent": 100.0,
                "filename": os.path.basename(data.get("filename", "")),
            })

    def postprocessor_hook(data):
        if not progress_callback:
            return
        pp_name = data.get("postprocessor", "")
        status = data.get("status")
        if status == "started":
            step_text = (
                "Extraindo e convertendo áudio para MP3 com FFmpeg..."
                if mode == "mp3"
                else f"Mesclando áudio e vídeo em MP4 ({pp_name})..."
            )
            progress_callback({
                "status": "postprocessing",
                "percent": 100.0,
                "step": step_text,
            })
        elif status == "finished":
            progress_callback({
                "status": "finished",
                "percent": 100.0,
                "step": "Pronto!",
            })

    ydl_opts = {
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
        "noplaylist": True,
        "no_warnings": True,
        "windowsfilenames": True,
        "ffmpeg_location": ffmpeg_bin,
        "http_headers": {
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,pt-BR;q=0.8,pt;q=0.7",
        },
    }
    ydl_opts.update(_build_format_options(mode=mode, quality=quality, mp3_bitrate=mp3_bitrate))

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(cleaned_url, download=True)
            title = (info or {}).get("title", "Mídia")
    finally:
        if mode == "mp4":
            merge_leftover_streams(output_dir)

    return title


def convert_video_to_mp3(
    video_path: str,
    output_dir: Optional[str] = None,
    bitrate: str = "192k",
    overwrite: bool = True,
) -> str:
    """
    Converte um arquivo de vídeo local para MP3 usando FFmpeg.

    :param video_path: Caminho para o arquivo de vídeo.
    :param output_dir: Pasta ou caminho de saída opcional (padrão: mesma pasta do vídeo).
    :param bitrate: Taxa de bits do áudio ('128k', '192k', '256k', '320k').
    :param overwrite: Se True, sobrescreve arquivo existente.
    :return: Caminho do arquivo MP3 gerado.
    """
    input_file = Path(video_path).resolve()
    if not input_file.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {input_file}")

    if not output_dir:
        output_file = input_file.with_suffix(".mp3")
    else:
        target = Path(output_dir).resolve()
        if target.suffix.lower() == ".mp3":
            output_file = target
        else:
            output_file = target / f"{input_file.stem}.mp3"

    output_file.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = get_ffmpeg_path()

    cmd = [
        ffmpeg_bin,
        "-i", str(input_file),
        "-vn",
        "-acodec", "libmp3lame",
        "-b:a", str(bitrate),
        "-ar", "44100",
        "-y" if overwrite else "-n",
        str(output_file),
    ]

    process = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        startupinfo=_windows_hidden_startupinfo(),
    )

    if process.returncode != 0:
        raise RuntimeError(f"Erro durante a conversão do FFmpeg:\n{process.stderr}")

    return str(output_file)
