#!/usr/bin/env python3
"""Backend do PDF Compressor SPA.

Usa apenas a biblioteca padrao do Python. Tudo e feito pelo Ghostscript:

  * compressao, com o mesmo comando da biblioteca WilliamSampaio/pdf-compressor:
        gs -sDEVICE=pdfwrite -dCompatibilityLevel=1.4 -dPDFSETTINGS=/screen \
           -dNOPAUSE -dQUIET -dBATCH -sOutputFile=<saida> <entrada>

  * conversao para JPG:
        gs -sDEVICE=jpeg -dJPEGQ=<1..100> -r<dpi> \
           -dNOPAUSE -dQUIET -dBATCH -sOutputFile=<saida-%04d.jpg> <entrada>

Uso: python3 server.py [--port 8000] [--host 127.0.0.1]
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')

# Presets do Ghostscript, do mais agressivo ao mais conservador.
QUALITIES = {
    'screen': '/screen',
    'ebook': '/ebook',
    'printer': '/printer',
    'prepress': '/prepress',
    'default': '/default',
}

# Limites da conversao para JPG.
JPG_QUALITY_MIN, JPG_QUALITY_MAX = 1, 100
JPG_DPI_MIN, JPG_DPI_MAX = 50, 600

MAX_MB = int(os.environ.get('PDF_MAX_MB', '1024'))
MAX_BYTES = MAX_MB * 1024 * 1024
GS_TIMEOUT = int(os.environ.get('PDF_GS_TIMEOUT', '900'))
# 0 desativa o limite de paginas por conversao.
MAX_PAGES = int(os.environ.get('PDF_MAX_PAGES', '0'))
CHUNK = 1024 * 1024


def gs_binary():
    return shutil.which('gs') or shutil.which('gswin64c') or shutil.which('gswin32c')


def run_gs(cmd):
    """Roda o Ghostscript. Retorna (ok, mensagem_de_erro)."""
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=GS_TIMEOUT)
    except subprocess.TimeoutExpired:
        return False, 'Tempo limite excedido ao processar o arquivo.'
    if proc.returncode != 0:
        err = (proc.stderr or b'').decode('utf-8', 'replace').strip()
        return False, err.splitlines()[-1] if err else 'Falha ao processar o PDF.'
    return True, ''


def compress(input_path, output_path, quality):
    gs = gs_binary()
    if not gs:
        return False, 'Ghostscript (gs) nao encontrado no servidor.'

    ok, err = run_gs([
        gs, '-sDEVICE=pdfwrite', '-dCompatibilityLevel=1.4',
        '-dPDFSETTINGS=' + QUALITIES[quality],
        '-dNOPAUSE', '-dQUIET', '-dBATCH', '-dSAFER',
        '-sOutputFile=' + output_path, input_path,
    ])
    if ok and not os.path.exists(output_path):
        return False, 'Falha ao processar o PDF.'
    return ok, err


def to_jpg(input_path, outdir, dpi, quality):
    """Renderiza cada pagina como JPG. Retorna (lista_de_arquivos, erro)."""
    gs = gs_binary()
    if not gs:
        return [], 'Ghostscript (gs) nao encontrado no servidor.'

    ok, err = run_gs([
        gs, '-sDEVICE=jpeg',
        '-dJPEGQ=%d' % quality,
        '-r%d' % dpi,
        # Suaviza texto e vetores: o custo e baixo e o ganho visual e grande.
        '-dTextAlphaBits=4', '-dGraphicsAlphaBits=4',
        '-dNOPAUSE', '-dQUIET', '-dBATCH', '-dSAFER',
        '-sOutputFile=' + os.path.join(outdir, 'pagina-%04d.jpg'),
        input_path,
    ])
    if not ok:
        return [], err

    # O Ghostscript passa a usar mais digitos depois da pagina 9999, entao a
    # ordenacao e feita pelo numero e nao pelo nome.
    names = [n for n in os.listdir(outdir) if n.endswith('.jpg')]
    names.sort(key=lambda n: int(re.search(r'(\d+)', n).group(1)))
    if not names:
        return [], 'Nenhuma pagina foi encontrada no PDF.'
    return [os.path.join(outdir, n) for n in names], ''


def safe_stem(name, fallback='documento'):
    """Nome de arquivo seguro, sem caminho e sem a extensao .pdf."""
    stem = os.path.basename(name or '').strip()
    stem = re.sub(r'\.pdf$', '', stem, flags=re.IGNORECASE)
    stem = re.sub(r'[^\w \-.()\[\]]', '_', stem, flags=re.UNICODE).strip(' .')
    return stem[:80] or fallback


def content_disposition(filename):
    """Content-Disposition com fallback ASCII (RFC 5987).

    Cabecalhos HTTP sao latin-1 no http.server: um nome com acento fora dessa
    tabela derrubaria a resposta inteira.
    """
    ascii_name = filename.encode('ascii', 'replace').decode('ascii').replace('"', '_')
    quoted = urllib.parse.quote(filename, safe='')
    return 'attachment; filename="%s"; filename*=UTF-8\'\'%s' % (ascii_name, quoted)


class Handler(SimpleHTTPRequestHandler):
    server_version = 'PDFCompressor/1.1'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WEB_DIR, **kwargs)

    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args), flush=True)

    # ---------------------------------------------------------------- helpers
    def send_json(self, status, payload):
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def drain(self, remaining):
        """Consome o corpo da requisicao para nao quebrar o keep-alive."""
        while remaining > 0:
            data = self.rfile.read(min(CHUNK, remaining))
            if not data:
                break
            remaining -= len(data)

    def receive_pdf(self, dest):
        """Grava o upload em disco em blocos. Retorna a mensagem de erro ou ''."""
        length = self.content_length
        received = 0
        with open(dest, 'wb') as fh:
            while received < length:
                data = self.rfile.read(min(CHUNK, length - received))
                if not data:
                    break
                fh.write(data)
                received += len(data)

        if received != length:
            return 'Upload interrompido.'
        with open(dest, 'rb') as fh:
            if fh.read(5) != b'%PDF-':
                return 'O arquivo nao e um PDF valido.'
        return ''

    def check_upload(self):
        """Valida tamanho e disponibilidade do gs. Retorna True se pode seguir."""
        try:
            self.content_length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            self.content_length = 0

        if self.content_length <= 0:
            self.send_json(400, {'error': 'Corpo da requisicao vazio.'})
            return False
        if self.content_length > MAX_BYTES:
            self.drain(self.content_length)
            self.send_json(413, {
                'error': 'Arquivo maior que o limite de %d MB.' % MAX_MB})
            return False
        if not gs_binary():
            self.drain(self.content_length)
            self.send_json(503, {
                'error': 'Ghostscript nao esta instalado no servidor. '
                         'Instale com: sudo apt-get install ghostscript'})
            return False
        return True

    def send_file(self, path, size, content_type, filename, extra_headers=()):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(size))
        self.send_header('Content-Disposition', content_disposition(filename))
        exposed = []
        for key, value in extra_headers:
            self.send_header(key, str(value))
            exposed.append(key)
        if exposed:
            self.send_header('Access-Control-Expose-Headers', ', '.join(exposed))
        self.end_headers()
        with open(path, 'rb') as fh:
            shutil.copyfileobj(fh, self.wfile, CHUNK)

    # -------------------------------------------------------------------- GET
    def do_GET(self):
        if self.path.split('?')[0] == '/api/health':
            gs = gs_binary()
            return self.send_json(200, {
                'ghostscript': bool(gs),
                'ghostscript_path': gs,
                'max_mb': MAX_MB,
                'max_pages': MAX_PAGES,
                'jpg_quality': [JPG_QUALITY_MIN, JPG_QUALITY_MAX],
                'jpg_dpi': [JPG_DPI_MIN, JPG_DPI_MAX],
            })
        if self.path == '/':
            self.path = '/index.html'
        return super().do_GET()

    # ------------------------------------------------------------------- POST
    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        if parsed.path == '/api/compress':
            return self.handle_compress(params)
        if parsed.path == '/api/to-jpg':
            return self.handle_to_jpg(params)
        return self.send_json(404, {'error': 'Rota nao encontrada.'})

    def handle_compress(self, params):
        quality = (params.get('quality') or ['screen'])[0]
        if quality not in QUALITIES:
            return self.send_json(400, {'error': 'Qualidade invalida.'})
        if not self.check_upload():
            return

        workdir = tempfile.mkdtemp(prefix='pdfcomp-')
        src = os.path.join(workdir, 'input.pdf')
        dst = os.path.join(workdir, 'output.pdf')
        try:
            err = self.receive_pdf(src)
            if err:
                return self.send_json(400, {'error': err})

            ok, err = compress(src, dst, quality)
            if not ok:
                return self.send_json(500, {'error': err})

            original = os.path.getsize(src)
            compressed = os.path.getsize(dst)

            # Se o Ghostscript nao ganhou nada, devolve o original sem inflar.
            if compressed >= original:
                send_path, result, final = src, 'original', original
            else:
                send_path, result, final = dst, 'compressed', compressed

            self.send_file(send_path, final, 'application/pdf', 'compressed.pdf', [
                ('X-Original-Size', original),
                ('X-Compressed-Size', compressed),
                ('X-Result', result),
            ])
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def handle_to_jpg(self, params):
        def number(key, default, low, high):
            try:
                value = int((params.get(key) or [default])[0])
            except ValueError:
                return None
            return value if low <= value <= high else None

        quality = number('quality', 85, JPG_QUALITY_MIN, JPG_QUALITY_MAX)
        if quality is None:
            return self.send_json(400, {
                'error': 'Qualidade deve estar entre %d e %d.' % (
                    JPG_QUALITY_MIN, JPG_QUALITY_MAX)})
        dpi = number('dpi', 150, JPG_DPI_MIN, JPG_DPI_MAX)
        if dpi is None:
            return self.send_json(400, {
                'error': 'Resolucao deve estar entre %d e %d dpi.' % (
                    JPG_DPI_MIN, JPG_DPI_MAX)})
        stem = safe_stem((params.get('name') or [''])[0])

        if not self.check_upload():
            return

        workdir = tempfile.mkdtemp(prefix='pdf2jpg-')
        pages_dir = os.path.join(workdir, 'pages')
        os.mkdir(pages_dir)
        src = os.path.join(workdir, 'input.pdf')
        try:
            err = self.receive_pdf(src)
            if err:
                return self.send_json(400, {'error': err})

            pages, err = to_jpg(src, pages_dir, dpi, quality)
            if err:
                return self.send_json(500, {'error': err})
            if MAX_PAGES and len(pages) > MAX_PAGES:
                return self.send_json(413, {
                    'error': 'O PDF tem %d paginas; o limite e %d.' % (
                        len(pages), MAX_PAGES)})

            original = os.path.getsize(src)
            headers = [
                ('X-Original-Size', original),
                ('X-Page-Count', len(pages)),
            ]

            # Uma pagina vira um JPG solto; varias paginas viram um ZIP.
            if len(pages) == 1:
                out = pages[0]
                name = '%s.jpg' % stem
                ctype = 'image/jpeg'
            else:
                out = os.path.join(workdir, 'pages.zip')
                # JPG ja e comprimido: ZIP_STORED evita gastar CPU a toa.
                with zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED) as zf:
                    width = len(str(len(pages)))
                    for i, page in enumerate(pages, 1):
                        zf.write(page, '%s-%0*d.jpg' % (stem, width, i))
                name = '%s-jpg.zip' % stem
                ctype = 'application/zip'

            size = os.path.getsize(out)
            headers.append(('X-Output-Size', size))
            headers.append(('X-Output-Type', 'zip' if len(pages) > 1 else 'jpg'))
            self.send_file(out, size, ctype, name, headers)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            shutil.rmtree(workdir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description='PDF Compressor SPA')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=8000)
    args = ap.parse_args()

    gs = gs_binary()
    if not gs:
        print('AVISO: Ghostscript nao encontrado. Instale com: '
              'sudo apt-get install ghostscript', flush=True)
    else:
        print('Ghostscript: %s' % gs, flush=True)

    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.daemon_threads = True
    print('Servindo em http://%s:%d  (limite: %d MB)' % (args.host, args.port, MAX_MB),
          flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\nEncerrando.', flush=True)
        httpd.shutdown()


if __name__ == '__main__':
    main()
