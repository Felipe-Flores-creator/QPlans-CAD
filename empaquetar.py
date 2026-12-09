"""Arma QPlaner-CAD.zip listo para subir a plugins.qgis.org.

Uso:  python empaquetar.py
Deja fuera las pruebas, las cachés de Python y los archivos ocultos, y revisa
que metadata.txt tenga los campos que exige el repositorio oficial.
"""
import configparser
import os
import sys
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
PLUGIN = 'qplaner_cad'
SALIDA = os.path.join(AQUI, 'QPlaner-CAD.zip')
EXCLUIR_DIRS = {'__pycache__', 'tests', '.git', '.idea', '.vscode', '__MACOSX'}
EXCLUIR_EXT = ('.pyc', '.pyo', '.bak', '.orig', '.log', '.gpkg-journal')
OBLIGATORIOS = ('name', 'qgisMinimumVersion', 'description', 'about', 'version',
                'author', 'email', 'repository')


def revisar_metadata(ruta):
    cp = configparser.ConfigParser(interpolation=None)
    with open(ruta, encoding='utf-8') as f:
        cp.read_file(f)
    g = cp['general']
    faltan = [k for k in OBLIGATORIOS if not g.get(k, '').strip()]
    for k in ('repository', 'tracker', 'homepage'):
        v = g.get(k, '').strip()
        if v and not v.startswith(('http://', 'https://')):
            faltan.append(k + ' (debe ser una URL)')
    return faltan


def main():
    raiz = os.path.join(AQUI, PLUGIN)
    for f in ('metadata.txt', '__init__.py', 'LICENSE'):
        if not os.path.isfile(os.path.join(raiz, f)):
            sys.exit('Falta %s/%s' % (PLUGIN, f))
    faltan = revisar_metadata(os.path.join(raiz, 'metadata.txt'))
    n = 0
    with zipfile.ZipFile(SALIDA, 'w', zipfile.ZIP_DEFLATED) as z:
        for d, dirs, files in os.walk(raiz):
            dirs[:] = sorted(x for x in dirs if x not in EXCLUIR_DIRS and not x.startswith('.'))
            for f in sorted(files):
                if f.startswith('.') or f.lower().endswith(EXCLUIR_EXT):
                    continue
                p = os.path.join(d, f)
                z.write(p, os.path.relpath(p, AQUI).replace(os.sep, '/'))
                n += 1
    with zipfile.ZipFile(SALIDA) as z:
        assert z.testzip() is None
    mb = os.path.getsize(SALIDA) / 1e6
    print('%s: %d archivos, %.2f MB' % (os.path.basename(SALIDA), n, mb))
    if faltan:
        print('AVISO: antes de subirlo complete en metadata.txt: ' + ', '.join(faltan))


if __name__ == '__main__':
    main()
