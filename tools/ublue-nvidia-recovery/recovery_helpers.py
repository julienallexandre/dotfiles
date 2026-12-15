#!/usr/bin/env python3
"""Read-only inspection of an interrupted Universal Blue NVIDIA transaction."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(*args):
    p = subprocess.run([str(x) for x in args], text=True, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, env={**os.environ, 'LC_ALL': 'C'}, check=False)
    if p.returncode:
        raise RuntimeError(f'{args[0]}: {p.stderr.strip() or p.stdout.strip()} (code {p.returncode})')
    return p.stdout.strip()


def mount(path):
    data = json.loads(run('findmnt', '--json', '--mountpoint', path, '-o', 'TARGET,SOURCE,FSTYPE,FSROOT,UUID,OPTIONS'))
    rows = data.get('filesystems', [])
    require(len(rows) == 1, f'Montage non unique : {path}')
    return rows[0]


def safe_path(base, *parts, directory=False):
    p = base
    for part in parts:
        p = p / part
        s = p.lstat()
        require(not stat.S_ISLNK(s.st_mode), f'Lien symbolique refusé : {p}')
        require(s.st_uid == 0, f'Propriétaire non root : {p}')
        require(not s.st_mode & 0o022, f'Permissions non sûres : {p}')
    require(p.is_dir() if directory else p.is_file(), f'Type inattendu : {p}')
    return p


def journal_name(value):
    m = re.fullmatch(r'/var/lib/ublue-nvidia/(avant-[A-Za-z0-9_-]+)', value.strip())
    require(m is not None, 'Marqueur incomplete invalide')
    return m.group(1)


def inspect(main):
    require(os.geteuid() == 0, 'Exécuter avec sudo depuis le secours')
    require(main.is_absolute() and main.resolve() == main and main != Path('/'), 'Chemin de montage absolu sans lien requis')
    rescue, damaged = mount('/'), mount(main)
    require(rescue['fstype'] == damaged['fstype'] == 'btrfs', 'Btrfs requis')
    require(rescue['fsroot'] == '/root-ublue-rescue', 'Le système démarré doit être le secours dédié')
    require(damaged['fsroot'] in ('/root', '/root-interrupted'), 'Le montage inspecté doit être root ou root-interrupted')
    require(rescue['uuid'] and rescue['uuid'] == damaged['uuid'], 'UUID Btrfs différents')
    require('ro' in damaged['options'].split(','), 'Le sous-volume principal doit être monté en lecture seule')
    print('[OK] Secours dédié et racine principale en lecture seule, même UUID')
    marker = safe_path(main, 'var', 'lib', 'ublue-nvidia', 'incomplete')
    require(marker.stat().st_size <= 4096, 'Marqueur trop volumineux')
    name = journal_name(marker.read_text())
    saved = safe_path(main, 'var', 'lib', 'ublue-nvidia', name, directory=True)
    root = safe_path(saved, 'root', directory=True)
    run('btrfs', 'subvolume', 'show', root)
    require(run('btrfs', 'property', 'get', '-ts', root, 'ro') == 'ro=true', 'Snapshot non protégé en lecture seule')
    print('[OK] Journal :', saved)
    print('[OK] Snapshot Btrfs en lecture seule')
    default = safe_path(saved, 'default-kernel')
    require(default.stat().st_size <= 4096, 'Noyau par défaut : fichier trop volumineux')
    kernel = default.read_text().strip()
    require(re.fullmatch(r'/boot/vmlinuz-[A-Za-z0-9_.+-]+', kernel), 'Chemin du noyau enregistré invalide')
    print('[INFO] Noyau enregistré :', kernel)
    for name in ('boot.tar', 'efi.tar'):
        archive = safe_path(saved, name)
        # Listing only, no extraction and no temporary files on target volumes.
        p = subprocess.run(['tar', '-tf', str(archive)], stdout=subprocess.DEVNULL, check=False)
        require(p.returncode == 0, f'Archive illisible : {name}')
        print('[OK] Archive lisible :', name)
    locks = safe_path(saved, 'versionlock.toml')
    print('[OK] Sauvegarde des verrous présente :', locks.stat().st_size, 'octets')
    print('[INFO] Sous-volumes :')
    print(run('btrfs', 'subvolume', 'list', main))
    print('[INFO] Aucun fichier restauré. Les archives ne sont pas authentifiées par ce contrôle.')
    print('[INFO] Intégrité RPM, partitions boot/EFI et sous-volumes imbriqués à examiner avant toute restauration.')
    return saved, root, damaged


def inventory(root):
    # Query only; the saved subvolume remains read-only.
    output = run('rpm', '--root', root, '-qa', '--qf',
                 '%{NAME}-%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n')
    rows = sorted(output.splitlines())
    require(bool(rows), 'Inventaire RPM vide')
    return rows


def compare_archive(archive, target):
    info = mount(target)
    expected = 'ext4' if str(target) == '/boot' else 'vfat'
    require(info['fstype'] == expected, f'Partition inattendue : {target}')
    p = subprocess.run(['tar', '-df', str(archive), '-C', str(target)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                       env={**os.environ, 'LC_ALL': 'C'}, check=False)
    require(p.returncode in (0, 1), f'Comparaison tar impossible : {p.stderr}')
    print(f'[INFO] Comparaison {target} : code {p.returncode}')
    if p.stdout or p.stderr:
        print((p.stdout + p.stderr).strip())
    print('[INFO] Les fichiers supplémentaires ne sont pas détectés par tar -d.')
    return p.returncode


def plan(main, reference=None):
    saved, root, damaged = inspect(main)
    rows = inventory(root)
    print(f'[OK] Inventaire RPM sauvegardé lisible : {len(rows)} entrées')
    if reference is not None:
        require(reference.is_file(), 'Inventaire de référence absent')
        require(rows == sorted(reference.read_text().splitlines()),
                'Inventaire RPM différent de la référence')
        print('[OK] Inventaire identique à la référence avant transaction')
    else:
        print('[INFO] Pas de référence indépendante : intégrité RPM non démontrée')
    print('[INFO] Sous-volumes imbriqués dans le snapshot :')
    print(run('btrfs', 'subvolume', 'list', '-o', root) or '(aucun listé)')
    print('[INFO] Sous-volumes imbriqués dans la racine interrompue :')
    print(run('btrfs', 'subvolume', 'list', '-o', main) or '(aucun listé)')
    compare_archive(saved / 'boot.tar', Path('/boot'))
    compare_archive(saved / 'efi.tar', Path('/boot/efi'))
    print('[INFO] Plan : créer un snapshot inscriptible distinct, sans basculer root.')
    print('[INFO] Sous-volumes imbriqués et boot/EFI à traiter avant tout démarrage du candidat.')
    return root, damaged, rows


def prepare(main, top, reference):
    require(run('systemd-detect-virt', '--vm') != 'none', 'VM requise')
    require(reference is not None, 'Inventaire de référence obligatoire')
    require(top.is_absolute() and top.resolve() == top and top != Path('/'), 'Montage top-level invalide')
    root, damaged, rows = plan(main, reference)
    info = mount(top)
    require(info['fstype'] == 'btrfs' and info['fsroot'] == '/' and
            info['uuid'] == damaged['uuid'] and 'rw' in info['options'].split(','),
            'Montage Btrfs top-level inscriptible du même UUID requis')
    require(damaged['fsroot'] == '/root-interrupted', 'Test limité à root-interrupted')
    run('btrfs', 'subvolume', 'show', top / 'root')
    dest = top / 'root-recovery-candidate'
    require(not os.path.lexists(dest), 'Le candidat existe déjà : aucune modification')
    require(sys.stdin.isatty(), 'Terminal interactif requis')
    print('[PLAN] Création uniquement :', dest)
    require(input('Saisir PREPARE pour confirmer : ') == 'PREPARE', 'Confirmation refusée')
    run('btrfs', 'subvolume', 'snapshot', root, dest)
    require(run('btrfs', 'property', 'get', '-ts', dest, 'ro') == 'ro=false', 'Candidat non inscriptible')
    require(inventory(dest) == rows, 'Inventaire du candidat différent : conserver pour examen')
    print('[OK] Candidat créé et inventaire identique :', dest)
    print('[INFO] Aucun renommage, aucune restauration boot/EFI, aucun changement GRUB.')
    print('[INFO] Candidat incomplet : ne pas démarrer dessus. Sous-volumes imbriqués à traiter.')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--recover', action='store_true', help='Diagnostic uniquement')
    modes.add_argument('--plan', action='store_true', help='Plan sans restauration')
    modes.add_argument('--prepare', action='store_true', help='VM uniquement : créer un candidat distinct')
    parser.add_argument('--reference', type=Path, help='Inventaire RPM avant transaction')
    parser.add_argument('--top', type=Path, default=Path('/mnt/ublue-top'))
    parser.add_argument('--main', type=Path, default=Path('/mnt/ublue-main'), help='Racine principale déjà montée en lecture seule')
    args = parser.parse_args()
    try:
        if args.prepare:
            prepare(args.main, args.top, args.reference)
        elif args.plan:
            plan(args.main, args.reference)
        else:
            inspect(args.main)
    except (RuntimeError, OSError, ValueError, KeyError) as e:
        print(f'[REFUS] {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
