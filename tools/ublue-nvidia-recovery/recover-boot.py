#!/usr/bin/env python3
"""VM-only boot archive inspection and isolated extraction; no live restore."""
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from recovery_helpers import inspect, mount, require, run


def digest(f):
    h = hashlib.sha256()
    for block in iter(lambda: f.read(1024 * 1024), b''):
        h.update(block)
    return h.hexdigest()


def archive_index(path, efi=False):
    result = {}
    with tarfile.open(path, 'r:') as t:
        for m in t:
            p = PurePosixPath(m.name)
            require(not p.is_absolute() and '..' not in p.parts, f'Chemin dangereux : {m.name}')
            name = p.as_posix()
            if name == '.':
                require(m.isdir(), 'Racine archive invalide')
                continue
            require(name not in result, f'Entrée dupliquée : {name}')
            require(efi or name == 'efi' or not name.startswith('efi/'), 'EFI incluse dans boot.tar')
            if name == 'efi' and not efi:
                require(m.isdir(), 'Point de montage EFI invalide')
            if m.isdir():
                value = ('dir', None)
            elif m.isreg():
                with t.extractfile(m) as f:
                    value = ('file', digest(f))
            elif m.issym() and not efi:
                # Fedora boot symvers can point to /lib/modules. Compare link text only.
                value = ('link', m.linkname)
            else:
                raise RuntimeError(f'Type non pris en charge : {name}')
            result[name] = value
    for name in result:
        for parent in PurePosixPath(name).parents:
            if str(parent) != '.':
                require(result.get(str(parent), ('',))[0] == 'dir', f'Parent absent ou non répertoire : {name}')
    require(result, 'Archive vide')
    return result


def tree_index(root, skip_efi=False):
    result = {}
    dev = root.stat().st_dev
    def walk(directory):
        for p in sorted(directory.iterdir()):
            name = p.relative_to(root).as_posix()
            s = p.lstat()
            if skip_efi and name == 'efi':
                require(stat.S_ISDIR(s.st_mode), 'Point EFI invalide')
                result[name] = ('dir', None)
                continue
            require(s.st_dev == dev, f'Montage imbriqué inattendu : {p}')
            if stat.S_ISDIR(s.st_mode):
                result[name] = ('dir', None)
                walk(p)
            elif stat.S_ISREG(s.st_mode):
                with p.open('rb') as f:
                    result[name] = ('file', digest(f))
            elif stat.S_ISLNK(s.st_mode):
                result[name] = ('link', os.readlink(p))
            else:
                result[name] = ('special', None)
    walk(root)
    return result


def differences(expected, actual):
    return (sorted(expected.keys() - actual.keys()), sorted(actual.keys() - expected.keys()),
            sorted(k for k in expected.keys() & actual.keys() if expected[k] != actual[k]))


def report(label, expected, actual):
    diff = differences(expected, actual)
    for title, items in zip(('Manquants', 'Supplémentaires', 'Contenu/type différent'), diff):
        print(f'[INFO] {label} — {title} : {len(items)}')
        for item in items:
            print('  ', item)
    return not any(diff)


def prepare(archive, dest, expected):
    dest.mkdir(mode=0o700)
    # No live destination. All ancestors in archive must be real directories.
    run('tar', '--extract', '--file', archive, '--directory', dest,
        '--no-same-owner', '--no-same-permissions', '--delay-directory-restore')
    require(report(str(dest), expected, tree_index(dest)), 'Extraction différente de l’archive')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--plan-boot', action='store_true')
    modes.add_argument('--prepare-boot', action='store_true')
    p.add_argument('--main', type=Path, default=Path('/mnt/ublue-main'))
    args = p.parse_args()
    try:
        require(os.geteuid() == 0, 'sudo requis')
        require(run('systemd-detect-virt', '--vm') != 'none', 'VM requise')
        saved, _, _ = inspect(args.main)
        require(mount('/boot')['fstype'] == 'ext4', 'Montage /boot inattendu')
        require(mount('/boot/efi')['fstype'] == 'vfat', 'Montage EFI inattendu')
        pairs = [(saved / 'boot.tar', Path('/boot'), False), (saved / 'efi.tar', Path('/boot/efi'), True)]
        indexes = []
        for archive, live, efi in pairs:
            expected = archive_index(archive, efi)
            indexes.append(expected)
            report(str(live), expected, tree_index(live, not efi))
        print('[INFO] Comparaison contenu SHA-256, types et liens ; métadonnées et authenticité non garanties.')
        if args.prepare_boot:
            require(shutil.disk_usage('/var/tmp').free > sum(a.stat().st_size for a, _, _ in pairs) * 2 + 256*1024**2, 'Espace temporaire insuffisant')
            workspace = Path(tempfile.mkdtemp(prefix='ublue-boot-test-', dir='/var/tmp'))
            print('[INFO] Espace isolé :', workspace, flush=True)
            for (archive, _, efi), expected in zip(pairs, indexes):
                prepare(archive, workspace / ('efi' if efi else 'boot'), expected)
            print('[OK] Extraction isolée et contenu conforme aux archives :', workspace)
        print('[INFO] Aucune modification de /boot, EFI ou GRUB. Aucun fichier de démarrage restauré.')
        return 0
    except (RuntimeError, OSError, ValueError, tarfile.TarError, KeyError) as e:
        print('[REFUS]', e, file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
