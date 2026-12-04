# PDF Compressor — SPA

Aplicação de página única para enviar um PDF grande e:

- **comprimi-lo**, baixando um PDF menor; ou
- **convertê-lo em JPG**, uma imagem por página (uma página vira um `.jpg`; duas ou
  mais vêm num `.zip`), com qualidade e resolução ajustáveis.

A compressão usa a mesma abordagem da biblioteca
[WilliamSampaio/pdf-compressor](https://github.com/WilliamSampaio/pdf-compressor):
o Ghostscript com `-sDEVICE=pdfwrite -dPDFSETTINGS=/screen`. Como o Ghostscript é um
binário nativo, ele não roda no navegador — por isso a SPA fala com um backend local
mínimo (só biblioteca padrão do Python, sem `pip install`). A conversão para JPG usa o
mesmo Ghostscript (`-sDEVICE=jpeg`) e o `zipfile` da biblioteca padrão — nenhuma
dependência nova.

## Requisitos

- **Com Docker:** só Docker + plugin Compose.
- **Sem Docker:** Python 3.8+ e Ghostscript:

```bash
sudo apt-get install ghostscript   # Ubuntu/Debian/WSL
brew install ghostscript           # macOS
```

## Como rodar

### Docker (recomendado)

O Ghostscript já vem na imagem — nada para instalar na máquina.

```bash
docker compose up -d --build
```

Abra **http://127.0.0.1:8000**, escolha a aba (**Comprimir PDF** ou **PDF → JPG**),
arraste o arquivo, ajuste as opções e confirme.

```bash
docker compose logs -f     # acompanhar
docker compose ps          # status + healthcheck
docker compose down        # parar
```

Ajustes por variável de ambiente (ou num arquivo `.env` ao lado do `docker-compose.yml`):

| Variável         | Padrão | Descrição                              |
|------------------|--------|----------------------------------------|
| `PDF_PORT`       | `8000` | Porta publicada no host                |
| `PDF_MAX_MB`     | `1024` | Tamanho máximo aceito no upload (MB)   |
| `PDF_GS_TIMEOUT` | `900`  | Tempo limite do Ghostscript (segundos) |
| `PDF_MAX_PAGES`  | `0`    | Máx. de páginas por conversão em JPG (`0` = sem limite) |

```bash
PDF_PORT=9000 PDF_MAX_MB=4096 docker compose up -d
```

O compose publica em `127.0.0.1` (só a própria máquina). Para expor na rede local, troque
a linha de `ports` para `"${PDF_PORT:-8000}:8000"` — lembrando que não há autenticação
nem limite de requisições.

O container roda como usuário sem privilégios (`app`, uid 10001) e os PDFs em
processamento ficam no volume `pdf-work` montado em `/tmp`, apagados ao fim de cada
requisição.

### Sem Docker

Requer Ghostscript instalado localmente (veja acima).

```bash
python3 server.py                  # http://127.0.0.1:8000
python3 server.py --port 9000      # outra porta
```

## Níveis de compressão

| Nível        | `-dPDFSETTINGS` | Uso                                  |
|--------------|-----------------|--------------------------------------|
| Máxima       | `/screen`       | 72 dpi — menor arquivo (padrão)      |
| Equilibrada  | `/ebook`        | 150 dpi — bom custo/benefício        |
| Impressão    | `/printer`      | 300 dpi — impressão comum            |
| Gráfica      | `/prepress`     | 300 dpi — máxima fidelidade          |

## Conversão para JPG

Na aba **PDF → JPG** cada página é renderizada como uma imagem:

| Controle           | Faixa       | Padrão | Efeito                                             |
|--------------------|-------------|--------|----------------------------------------------------|
| Compressão JPEG    | 1 – 100     | `85`   | `-dJPEGQ`: quanto maior, mais nítido e mais pesado |
| Resolução          | 50 – 600dpi | `150`  | `-r`: define o tamanho em pixels da imagem         |

A resolução é o que determina as dimensões: uma página A4 sai com ~1240 × 1754 px a
150 dpi e ~2480 × 3508 px a 300 dpi (a interface mostra a estimativa enquanto você
arrasta o controle).

O download depende do número de páginas:

- **1 página** → o próprio `.jpg`.
- **2 ou mais** → um `.zip` com as imagens numeradas na ordem das páginas
  (`documento-1.jpg`, `documento-2.jpg`, …). O ZIP usa `ZIP_STORED`, já que JPG
  não comprime mais.

Atenção com PDFs longos em alta resolução: 300 páginas a 600 dpi geram centenas de MB
e podem estourar o `PDF_GS_TIMEOUT`. Use `PDF_MAX_PAGES` para impor um teto.

## Arquivos grandes

- O upload é enviado como corpo binário puro (sem `multipart`) e gravado em disco em
  blocos de 1 MB: o servidor nunca carrega o PDF inteiro na memória.
- A barra mostra o progresso real do upload (via `XMLHttpRequest`) e depois indica a
  etapa de compressão (ou de conversão).
- Limite padrão: **1024 MB**. Ajuste com variáveis de ambiente:

```bash
PDF_MAX_MB=4096 PDF_GS_TIMEOUT=1800 python3 server.py
```

Se o Ghostscript gerar um arquivo maior que o original (acontece com PDFs já otimizados),
o servidor devolve o original e a interface avisa, em vez de entregar um PDF inflado.

## Estrutura

```
server.py           backend: estáticos + POST /api/compress + POST /api/to-jpg + GET /api/health
web/index.html      a SPA
web/app.js          seleção/drag-drop, upload com progresso, download
web/styles.css      estilos (tema claro e escuro)
Dockerfile          python:3.12-slim + ghostscript, sem dependências pip
docker-compose.yml  serviço, portas, limites e healthcheck
```

## API

| Rota                            | Descrição                                                                 |
|---------------------------------|---------------------------------------------------------------------------|
| `GET /api/health`               | `{ ghostscript, ghostscript_path, max_mb, max_pages, jpg_quality, jpg_dpi }` |
| `POST /api/compress?quality=..` | Corpo = bytes do PDF. Responde o PDF comprimido + headers `X-Original-Size`, `X-Compressed-Size`, `X-Result` |
| `POST /api/to-jpg?quality=..&dpi=..&name=..` | Corpo = bytes do PDF. Responde `image/jpeg` (1 página) ou `application/zip` (2+) + headers `X-Original-Size`, `X-Page-Count`, `X-Output-Size`, `X-Output-Type` |

`quality` (1–100) e `dpi` (50–600) são validados; fora da faixa retorna `400`. `name` é
opcional e só define o nome do download e das entradas do ZIP (sanitizado no servidor).

O PDF enviado é gravado em um diretório temporário e apagado ao fim de cada requisição.
O servidor escuta em `127.0.0.1` por padrão; ao expor na rede, lembre que não há
autenticação nem limite de requisições.
