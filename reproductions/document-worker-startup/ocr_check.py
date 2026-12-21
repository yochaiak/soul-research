"""Compare framed worker OCR on a disposable, generated scan."""
import argparse
from contextlib import closing
from pathlib import Path
import sys
import tempfile
import zlib

from check import files_at
from measure import ARMS, HERE, env_arguments, frames, request, stable


def pdf(objects):
    out = bytearray(b'%PDF-1.4\n%\x80\x81\x82\x83\n')
    positions = [0]
    for index, obj in enumerate(objects, 1):
        positions.append(len(out))
        out.extend(f'{index} 0 obj\n'.encode())
        out.extend(obj)
        out.extend(b'\nendobj\n')
    xref = len(out)
    out.extend(f'xref\n0 {len(positions)}\n0000000000 65535 f \n'.encode())
    for offset in positions[1:]:
        out.extend(f'{offset:010d} 00000 n \n'.encode())
    out.extend(f'trailer\n<< /Size {len(positions)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return out


def stream(payload, extra=b''):
    return f'<< /Length {len(payload)}'.encode() + extra + b' >>\nstream\n' + payload + b'\nendstream'


def scan(runtime, source):
    # Rasterize our generated text fixture. Only the image-only result enters
    # the worker grant. The intermediate PDF has no source content.
    sys.path.append(str(runtime))
    import pypdfium2

    catalog = b'<< /Type /Catalog /Pages 2 0 R >>'
    pages = b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>'
    page = b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 480 220] /Contents 4 0 R /Resources '
    font = b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'
    text = stream(b'BT /F1 22 Tf 42 150 Td (Clinical evidence notes) Tj '
                  b'0 -33 Td (Alpha and beta were measured.) Tj '
                  b'0 -33 Td (Records stayed consistent.) Tj ET')
    ink = pdf((catalog, pages, page + b'<< /Font << /F1 5 0 R >> >> >>', text, font))
    with pypdfium2.PdfDocument(bytes(ink)) as document, closing(document[0]) as raster:
        with closing(raster.render(scale=2.5, grayscale=True, may_draw_forms=False,
                                   draw_annots=False)) as bitmap:
            width, height, stride = bitmap.width, bitmap.height, bitmap.stride
            assert bitmap.n_channels == 1 and stride >= width
            gray = bytes(bitmap.buffer)
            pixels = b''.join(gray[offset:offset+width] for offset in range(0, stride*height, stride))
    description = (b' /Type /XObject /Subtype /Image /ColorSpace /DeviceGray '
                   + f'/Width {width} /Height {height} '.encode()
                   + b'/BitsPerComponent 8 /Filter /FlateDecode')
    image = stream(zlib.compress(pixels), description)
    draw = stream(b'q 480 0 0 220 0 0 cm /Im0 Do Q')
    source.write_bytes(pdf((catalog, pages, page + b'<< /XObject << /Im0 5 0 R >> >> >>', draw, image)))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--repo', type=Path, required=True)
    cli.add_argument('--runtime', type=Path, required=True)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        root = Path(name)
        source = root / 'source'
        source.mkdir()
        scan(args.runtime, source / 'scan.pdf')
        files = files_at(source)
        responses = []
        for arm in ARMS:
            directory = root / arm
            directory.mkdir()
            worker = env_arguments(args.repo, arm, directory, args.runtime, False, (source,))
            diagnostics = directory / 'worker.err'
            with diagnostics.open('wb') as errors:
                try:
                    fresh, _ = request(files, frames(files), *worker, directory, log=errors, words=('alpha', 'beta'))
                except ValueError as failure:
                    diagnostic = diagnostics.read_text(errors='replace')[-2000:]
                    raise ValueError(f'{arm} OCR failed: {diagnostic}') from failure
            warm, _ = request(files, frames(files), *worker, directory, words=('alpha', 'beta'))
            assert fresh['ocrDocuments'] == 1 and fresh['indexedFiles'] == 1
            assert fresh['frequency']['counts'] == [1, 1] and fresh['citations']
            assert all(proof.get('ocr') is True for proof in fresh['citations'])
            assert stable(fresh) == dict(stable(warm), cached=False, indexedFiles=1)
            responses.append(stable(fresh))
        assert responses[0] == responses[1], 'generated-scan OCR receipt changed'
    print('exact image-only PDF OCR, citation witness, and cached answer agree')


if __name__ == '__main__':
    main()
