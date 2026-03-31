"""
Console (Alexa / TCC): busca no YouTube, gera M4A (AAC) e imprime o link HTTPS direto do áudio.

Antes de correr o CLI:
  1. Terminal A: python app.py  (Flask tem de estar a servir /audio/...)
  2. Terminal B (para Alexa na nuvem): ngrok http <PORT>  (igual ao PORT do .env)
  3. No .env: PUBLIC_BASE_URL=https://<teu-subdominio>.ngrok-free.app  (sem barra no fim)

Requisitos: FFmpeg no PATH. Opcional: --open para abrir o link no navegador (teste local).

Uso:
  python cli.py
  python cli.py nome da musica
  python cli.py --open nome da musica
  python cli.py --dev-youtube nome da musica   # só desenvolvimento: abre youtube.com
"""

from __future__ import annotations

import argparse
import os
import sys
import webbrowser

from dotenv import load_dotenv

from youtube_m4a import download_youtube_m4a
from youtube_search import search_videos

load_dotenv()


def _audio_dir() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio_public")


def _public_root() -> str:
    base = (os.environ.get("PUBLIC_BASE_URL") or "").strip().rstrip("/")
    if base:
        return base
    port = int(os.environ.get("PORT", "5000"))
    return f"http://127.0.0.1:{port}"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Busca música, baixa M4A (AAC) e imprime o URL direto (HTTPS com PUBLIC_BASE_URL para Alexa)."
    )
    parser.add_argument(
        "query",
        nargs="*",
        help="Termo de busca (se vazio, pede no console)",
    )
    parser.add_argument(
        "-n",
        "--num",
        type=int,
        default=1,
        metavar="N",
        help="Usar o N-ésimo resultado em vez do primeiro (padrão: 1)",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Abrir o link do áudio (M4A) no navegador (teste local).",
    )
    parser.add_argument(
        "--dev-youtube",
        action="store_true",
        help="Apenas desenvolvimento: abre a página do YouTube (sem MP3).",
    )
    args = parser.parse_args()

    if args.query:
        query = " ".join(args.query).strip()
    else:
        try:
            query = input("Nome da música (ou busca): ").strip()
        except EOFError:
            print("Nada digitado.", file=sys.stderr)
            return 1

    if not query:
        print("Digite um nome ou termo de busca.", file=sys.stderr)
        return 1

    n = max(1, args.num)
    try:
        videos = search_videos(query, max_results=max(n, 5))
    except Exception as e:
        print(f"Erro na busca: {e}", file=sys.stderr)
        return 1

    if not videos:
        print("Nenhum resultado encontrado.", file=sys.stderr)
        return 1

    if n > len(videos):
        print(f"Só há {len(videos)} resultado(s); usando o último.", file=sys.stderr)
        n = len(videos)

    chosen = videos[n - 1]

    if args.dev_youtube:
        url = chosen["watch_url"]
        print(f"[dev] Abrindo no YouTube: {chosen['title']}", file=sys.stderr)
        print(url)
        webbrowser.open(url)
        return 0

    out_dir = _audio_dir()
    os.makedirs(out_dir, exist_ok=True)
    vid = chosen["video_id"]
    print(f"A gerar M4A: {chosen['title']} ({vid})…", file=sys.stderr)
    print(
        "Vídeos longos podem levar vários minutos (download + FFmpeg). Aguarda; evita Ctrl+C.",
        file=sys.stderr,
    )

    try:
        filename, _title = download_youtube_m4a(vid, out_dir, verbose=True)
    except KeyboardInterrupt:
        print("\nInterrompido — o áudio pode ficar incompleto. Apaga ficheiros .part em audio_public se precisares.", file=sys.stderr)
        return 130
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 1

    root = _public_root()
    direct = f"{root}/audio/{filename}"

    has_public = bool((os.environ.get("PUBLIC_BASE_URL") or "").strip())
    if not has_public:
        print("", file=sys.stderr)
        print(
            "AVISO: PUBLIC_BASE_URL não está definido no .env — o link abaixo é localhost.",
            file=sys.stderr,
        )
        print(
            "A Alexa na nuvem precisa de HTTPS: corre ngrok (ex.: ngrok http 5000), "
            "copia o URL https e cola em PUBLIC_BASE_URL no .env, e mantém o Flask na mesma PORT.",
            file=sys.stderr,
        )
        print("", file=sys.stderr)
    elif not direct.lower().startswith("https://"):
        print("", file=sys.stderr)
        print(
            "AVISO: PUBLIC_BASE_URL não começa por https:// — a Alexa costuma exigir HTTPS.",
            file=sys.stderr,
        )
        print("", file=sys.stderr)

    print("Link direto (usar na skill Alexa / AudioPlayer):")
    print(direct)
    print("", file=sys.stderr)
    print(
        "Lembra-te: o Flask (python app.py) tem de estar a correr enquanto a Alexa pede o áudio.",
        file=sys.stderr,
    )

    if args.open:
        print("A abrir no navegador…", file=sys.stderr)
        webbrowser.open(direct)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
