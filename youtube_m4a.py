"""Download de áudio do YouTube como M4A (AAC, yt-dlp + FFmpeg). Uso acadêmico / testes."""

from __future__ import annotations

import glob
import os
import re
import subprocess

import yt_dlp

_VIDEO_ID_RE = re.compile(r"^[\w-]{11}$")


def normalize_video_id(video_id: str) -> str:
    v = (video_id or "").strip()
    if not _VIDEO_ID_RE.fullmatch(v):
        raise ValueError("video_id inválido (esperado ID de 11 caracteres).")
    return v


def _bitrate_kbps() -> int:
    raw = (os.environ.get("AUDIO_BITRATE_KBPS") or "192").strip()
    try:
        return max(64, min(int(raw), 320))
    except ValueError:
        return 192


def _ydl_base(verbose: bool) -> dict:
    return {
        "quiet": not verbose,
        "no_warnings": not verbose,
        "noprogress": not verbose,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 3,
        "concurrent_fragment_downloads": 4,
    }


def _list_vid_media_files(out_dir: str, vid: str) -> list[tuple[str, str]]:
    """Ficheiros vid.<ext> (exclui .title.txt e .part)."""
    out: list[tuple[str, str]] = []
    prefix = f"{vid}."
    for name in os.listdir(out_dir):
        if not name.startswith(prefix):
            continue
        if name.endswith(".title.txt") or name.endswith(".part"):
            continue
        path = os.path.join(out_dir, name)
        if os.path.isfile(path):
            ext = os.path.splitext(name)[1].lower()
            out.append((path, ext))
    return out


def _cleanup_vid_media(out_dir: str, vid: str, keep: str | None = None) -> None:
    keep_norm = os.path.normpath(keep) if keep else None
    for path, _ in _list_vid_media_files(out_dir, vid):
        if keep_norm and os.path.normpath(path) == keep_norm:
            continue
        try:
            os.remove(path)
        except OSError:
            pass
    for p in glob.glob(os.path.join(out_dir, f"{vid}.*.part")):
        try:
            os.remove(p)
        except OSError:
            pass


def _ffmpeg_to_m4a(src: str, dst: str, bitrate_kbps: int) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        src,
        "-c:a",
        "aac",
        "-b:a",
        f"{bitrate_kbps}k",
        "-movflags",
        "+faststart",
        dst,
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError as e:
        raise RuntimeError("FFmpeg não encontrado no PATH.") from e
    except subprocess.CalledProcessError as e:
        err = (e.stderr or "").strip() or str(e)
        raise RuntimeError(f"FFmpeg falhou: {err}") from e


def _try_finalize_m4a(out_dir: str, vid: str, full_path: str, bitrate_kbps: int) -> bool:
    """Garante full_path (.m4a) a partir do que o yt-dlp gravou. Retorna True se ok."""
    if os.path.isfile(full_path):
        return True
    files = _list_vid_media_files(out_dir, vid)
    if not files:
        return False

    m4a_paths = [p for p, ext in files if ext == ".m4a"]
    if m4a_paths:
        src = m4a_paths[0]
        if os.path.abspath(src) != os.path.abspath(full_path):
            if os.path.isfile(full_path):
                os.remove(full_path)
            os.replace(src, full_path)
        return os.path.isfile(full_path)

    path, ext = files[0]
    if ext in (".webm", ".mp4", ".opus", ".ogg", ".mkv"):
        _ffmpeg_to_m4a(path, full_path, bitrate_kbps)
        try:
            os.remove(path)
        except OSError:
            pass
        return os.path.isfile(full_path)

    return False


def download_youtube_m4a(
    video_id: str, out_dir: str, *, verbose: bool = False
) -> tuple[str, str]:
    """
    Baixa o áudio e grava como M4A (AAC) em out_dir.

    Otimizações:
      - Se o YouTube já servir M4A, evita re-encoding (só cópia/renome).
      - Caso contrário, converte com FFmpeg (ex.: WebM/Opus → AAC).
      - AUDIO_BITRATE_KBPS no .env (64–320; p.ex. 128 acelera download vs 192).
      - concurrent_fragment_downloads para formatos fragmentados.

    verbose: barra de progresso do yt-dlp no CLI.
    """
    vid = normalize_video_id(video_id)
    os.makedirs(out_dir, exist_ok=True)
    fname = f"{vid}.m4a"
    full_path = os.path.join(out_dir, fname)
    if os.path.isfile(full_path):
        title = _read_title_sidecar(out_dir, vid) or vid
        return fname, title

    url = f"https://www.youtube.com/watch?v={vid}"
    out_template = os.path.join(out_dir, f"{vid}.%(ext)s")
    bitrate = _bitrate_kbps()

    ydl_fast = {
        **_ydl_base(verbose),
        "format": "bestaudio[ext=m4a]/bestaudio/best",
        "outtmpl": out_template,
        "postprocessors": [],
    }

    info: dict | None = None
    try:
        with yt_dlp.YoutubeDL(ydl_fast) as ydl:
            info = ydl.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError:
        info = None

    if info is not None and _try_finalize_m4a(out_dir, vid, full_path, bitrate):
        title = _title_from_info(info, vid)
        _write_title_sidecar(out_dir, vid, title)
        return fname, title

    _cleanup_vid_media(out_dir, vid)

    ydl_slow = {
        **_ydl_base(verbose),
        "format": "bestaudio/best",
        "outtmpl": out_template,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "m4a",
                "preferredquality": str(bitrate),
            }
        ],
    }

    try:
        with yt_dlp.YoutubeDL(ydl_slow) as ydl:
            info = ydl.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError as e:
        raise RuntimeError(str(e)) from e

    if not _try_finalize_m4a(out_dir, vid, full_path, bitrate):
        raise RuntimeError(
            "Não foi possível gerar o M4A. Instale o FFmpeg e confirme que está no PATH."
        )

    title = _title_from_info(info, vid)
    _write_title_sidecar(out_dir, vid, title)
    return fname, title


def _title_from_info(info: dict | None, vid: str) -> str:
    if isinstance(info, dict) and info.get("title"):
        return str(info["title"])
    return vid


def _sidecar_path(out_dir: str, vid: str) -> str:
    return os.path.join(out_dir, f"{vid}.title.txt")


def _write_title_sidecar(out_dir: str, vid: str, title: str) -> None:
    try:
        with open(_sidecar_path(out_dir, vid), "w", encoding="utf-8") as f:
            f.write(title)
    except OSError:
        pass


def _read_title_sidecar(out_dir: str, vid: str) -> str | None:
    p = _sidecar_path(out_dir, vid)
    try:
        with open(p, encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None
