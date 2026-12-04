# 📄 PDF Compressor

**Diminua o tamanho de PDFs ou transforme cada página em imagem JPG, direto pelo navegador.**
É só arrastar o arquivo, escolher a opção e baixar o resultado.

Ele roda no seu computador: seus documentos não são enviados para nenhum site, não há
limite de arquivos por dia e funciona até com PDFs de centenas de MB.

<p align="center">
  <img src="docs/screenshot.png" alt="Tela do PDF Compressor com as abas Comprimir PDF e PDF para JPG" width="520">
</p>

---

## ✨ O que ele faz

- 🗜️ **Comprime PDFs**: quatro níveis, do menor arquivo possível à qualidade de gráfica.
- 🖼️ **PDF → JPG**: cada página vira uma imagem. Você escolhe a qualidade e a resolução, e a
  tela mostra o tamanho das imagens em pixels enquanto você ajusta.
- 📦 **Várias páginas num só download**: um PDF de 1 página vira um `.jpg`; com 2 ou mais,
  as imagens vêm num `.zip`, numeradas na ordem (`documento-1.jpg`, `documento-2.jpg`, …).
- 🐘 **Arquivos grandes**: aceita PDFs de até 1 GB (dá para aumentar) e mostra o progresso
  do envio.
- 🛡️ **Nunca piora o arquivo**: se o PDF já estiver otimizado e a compressão não ajudar,
  você recebe o original de volta, com um aviso.
- 🧹 **Nada fica guardado**: o arquivo é processado e apagado logo em seguida.
- 🌙 **Tema claro e escuro**, seguindo o do seu sistema.

### Qual nível de compressão escolher?

| Nível | Qualidade das imagens | Quando usar |
| --- | --- | --- |
| **Máxima** (padrão) | 72 dpi | Mandar por e-mail ou WhatsApp, arquivo bem menor |
| **Equilibrada** | 150 dpi | Ler na tela com boa nitidez |
| **Impressão** | 300 dpi | Imprimir em casa ou no escritório |
| **Gráfica** | 300 dpi, máxima fidelidade | Enviar para gráfica |

---

## 🚀 Como instalar

Escolha **uma** das opções abaixo.

### Opção 1: Windows (instalador)

Baixe o instalador em
**[toolbox-windows › Releases](https://github.com/WilliamSampaio/toolbox-windows/releases/latest)**.
Ele já traz tudo (inclusive o [YT Downloader](https://github.com/WilliamSampaio/yt-downloader)) e
não precisa de Python, WSL nem Docker. Depois de instalar, abra pelo menu Iniciar; o navegador
abre sozinho em **http://127.0.0.1:8000**.

### Opção 2: Docker

Você só precisa do [Docker](https://docs.docker.com/get-docker/) instalado.

```bash
git clone https://github.com/WilliamSampaio/pdf-compressor-web.git
cd pdf-compressor-web
docker compose up -d --build
```

Depois abra **http://localhost:8000** no navegador. 🎉

Para desligar: `docker compose down`.

### Opção 3: Python

Requer **Python 3.8 ou mais novo** e o **Ghostscript**. Não há nada para instalar com `pip`.

```bash
sudo apt-get install ghostscript   # Ubuntu/Debian
brew install ghostscript           # macOS

git clone https://github.com/WilliamSampaio/pdf-compressor-web.git
cd pdf-compressor-web
python3 server.py
```

Depois abra **http://127.0.0.1:8000** no navegador.

---

## 📖 Como usar

1. Escolha a aba **Comprimir PDF** ou **PDF → JPG**.
2. Arraste o PDF para a área pontilhada (ou clique nela para escolher o arquivo).
3. Ajuste as opções:
   - **Comprimir**: escolha o nível de compressão;
   - **PDF → JPG**: escolha a qualidade (1 a 100) e a resolução (50 a 600 dpi).
4. Confirme, acompanhe o progresso e clique em **Baixar**.

> 💡 **Qual resolução usar no JPG?** 150 dpi é ótimo para ver na tela (uma página A4 fica com
> cerca de 1240 × 1754 pixels). Para imprimir ou dar zoom em detalhes, use 300 dpi.

---

## ❓ Problemas comuns

**Aparece "Ghostscript não foi encontrado no servidor".**
Instale o Ghostscript (veja a Opção 3) e reinicie o servidor. No Docker e no instalador do
Windows ele já vem incluído.

**O PDF comprimido ficou do mesmo tamanho.**
Alguns PDFs já estão otimizados, ou têm só texto. Nesses casos não há o que diminuir, e você
recebe o arquivo original.

**O arquivo é maior que 1 GB.**
Aumente o limite com a variável `PDF_MAX_MB` (veja abaixo).

**A conversão para JPG demora ou falha em PDFs muito longos.**
Centenas de páginas a 600 dpi geram arquivos enormes. Use uma resolução menor ou aumente o tempo
limite com `PDF_GS_TIMEOUT`.

**Como atualizar para a versão mais nova?**
No **Windows (instalador)**: feche a janela do app, baixe o instalador mais recente em
[toolbox-windows › Releases](https://github.com/WilliamSampaio/toolbox-windows/releases/latest)
e instale por cima. No Docker: `git pull && docker compose up -d --build`. No Python: `git pull`
e reinicie o `server.py`.

**Atualizei o projeto, mas a página continua igual.**
Recarregue a página ignorando o cache: **Ctrl+Shift+R** (ou **Cmd+Shift+R** no Mac).

---

## ⚙️ Configurações

Ajuste com variáveis de ambiente (no Docker, também num arquivo `.env` ao lado do
`docker-compose.yml`):

| Variável | Padrão | Para que serve |
| --- | --- | --- |
| `PDF_PORT` | `8000` | Porta (só no Docker; sem Docker use `--port`) |
| `PDF_MAX_MB` | `1024` | Tamanho máximo do PDF enviado, em MB |
| `PDF_GS_TIMEOUT` | `900` | Tempo limite para processar um arquivo, em segundos |
| `PDF_MAX_PAGES` | `0` | Máximo de páginas na conversão para JPG (`0` = sem limite) |

```bash
PDF_PORT=9000 PDF_MAX_MB=4096 docker compose up -d     # Docker
PDF_MAX_MB=4096 python3 server.py --port 9000          # Python
```

> 🔒 Por padrão ele só aceita conexões do próprio computador. Se você liberar o acesso pela
> rede (`python3 server.py --host 0.0.0.0`, ou trocando a linha `ports` do
> `docker-compose.yml`), lembre que não há senha: qualquer pessoa da rede poderá usar.

---

## 🛠️ Feito com

- [Ghostscript](https://www.ghostscript.com/): compressão e conversão para JPG, com a mesma
  abordagem do [pdf-compressor](https://github.com/WilliamSampaio/pdf-compressor)
- Python, só com a biblioteca padrão: servidor
- HTML, CSS e JavaScript puros no frontend

<details>
<summary><b>Para desenvolvedores: estrutura e API</b></summary>

```
server.py           backend: arquivos estáticos + API
web/index.html      a página
web/app.js          seleção/arrastar, upload com progresso, download
web/styles.css      estilos (tema claro e escuro)
Dockerfile          python:3.12-slim + ghostscript, sem dependências pip
docker-compose.yml  serviço, portas, limites e healthcheck
```

| Rota | Descrição |
| --- | --- |
| `GET /api/health` | `{ ghostscript, ghostscript_path, max_mb, max_pages, jpg_quality, jpg_dpi }` |
| `POST /api/compress?quality=screen\|ebook\|printer\|prepress` | Corpo = bytes do PDF. Responde o PDF + headers `X-Original-Size`, `X-Compressed-Size`, `X-Result` (`compressed` ou `original`) |
| `POST /api/to-jpg?quality=1-100&dpi=50-600&name=..` | Corpo = bytes do PDF. Responde `image/jpeg` (1 página) ou `application/zip` (2+) + headers `X-Original-Size`, `X-Page-Count`, `X-Output-Size`, `X-Output-Type` |

O upload é o corpo binário puro (sem `multipart`), gravado em disco em blocos de 1 MB: o PDF
nunca é carregado inteiro na memória. Parâmetros fora da faixa retornam `400`. Cada requisição
usa um diretório temporário próprio, apagado ao final. No Docker o processo roda como usuário
sem privilégios (`app`, uid 10001).

</details>

---

## 📄 Licença

Distribuído sob a licença MIT. Veja o arquivo [LICENSE](LICENSE).
