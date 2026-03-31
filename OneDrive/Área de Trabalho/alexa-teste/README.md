# Busca no YouTube (Flask)

Aplicação web em Flask: você digita o nome de uma música, a busca obtém resultados **sem YouTube Data API** (usa [yt-dlp](https://github.com/yt-dlp/yt-dlp) para consultar a pesquisa do site) e a página mostra resultados com reprodução pelo **player oficial embutido** (iframe).

## Pré-requisitos

- Python 3.10+

Não é necessária chave de API do Google.

## Configuração

1. Ambiente virtual:

   ```bash
   python -m venv venv
   ```

2. Ative o venv (Windows PowerShell):

   ```powershell
   .\venv\Scripts\Activate.ps1
   ```

3. Instale dependências:

   ```bash
   pip install -r requirements.txt
   ```

Opcional: crie `.env` com `PORT=8080` se quiser outra porta.

## Executar

```bash
flask --app app run
```

Ou:

```bash
python app.py
```

Abra `http://127.0.0.1:5000`, busque uma música e use **Reproduzir** em cada resultado para trocar o vídeo no player.

## Link direto de áudio (Alexa) + pasta local + ngrok

A Alexa precisa de uma **URL HTTPS** que aponte **direto** para o arquivo de áudio (por exemplo `.mp3`), não para a página do YouTube.

1. Coloque arquivos **seus** (ou com direito de uso) na pasta **`audio_public/`** — extensões aceitas: `.mp3`, `.m4a`, `.aac`.
2. Com o Flask rodando (`python app.py` ou `flask --app app run`), o arquivo `audio_public/demo.mp3` fica em:
   - `http://127.0.0.1:5000/audio/demo.mp3`
3. Instale o [ngrok](https://ngrok.com/), autentique com token, e em **outro** terminal exponha a mesma porta:
   - `ngrok http 5000`
4. Use o URL **https** que o ngrok mostrar, montando o caminho completo, por exemplo:
   - `https://xxxx.ngrok-free.app/audio/demo.mp3`

Esse endereço é o que você pode usar no **AudioPlayer** do skill (ou testar com `curl -I` para ver se retorna `200` e `Content-Type: audio/mpeg`).

**Plano gratuito do ngrok:** às vezes há página de aviso para navegadores; se a Alexa não tocar, teste um túnel pago/domínio reservado ou outro serviço (Cloudflare Tunnel, etc.). **Não** use isso para republicar conteúdo do YouTube sem permissão — só arquivos que você pode hospedar.

## Teste pelo console (sem abrir o site Flask)

No terminal, com o venv ativado:

```bash
python cli.py
```

Digite o nome da música quando aparecer o prompt; o **primeiro resultado** da busca abre no **navegador padrão** e o YouTube começa a reproduzir.

Também pode passar o texto direto:

```bash
python cli.py bohemian rhapsody queen
```

Para abrir o 2º ou 3º resultado da lista:

```bash
python cli.py -n 2 nome da musica
```

## API JSON (Alexa / integrações)

`POST /api/search` com corpo JSON:

```json
{ "query": "nome da musica", "max_results": 10 }
```

Resposta de sucesso: `videoId`, `watchUrl`, `embedUrl`, etc. (igual ao modelo anterior).

### Aviso

Métodos informais dependem do comportamento do site; atualizações do YouTube podem exigir nova versão do `yt-dlp` (`pip install -U yt-dlp`). Use de acordo com os [Termos de Serviço do YouTube](https://www.youtube.com/static?template=terms).

### Limites: Alexa e áudio do YouTube

A Alexa (`AudioPlayer`) espera URLs de stream compatíveis. **Não** use URLs do YouTube como stream direto no skill: prefira **falar o resultado** e **cartão com link** (`watchUrl`), ou fontes de áudio permitidas pelas políticas da Amazon e do YouTube.
