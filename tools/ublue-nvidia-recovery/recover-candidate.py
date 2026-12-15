#!/usr/bin/env python3
"""VM-only preparation of a fresh recovery root, including empty machines subvolume."""
import argparse
import importlib
import os
from pathlib import Path
import sys
from recovery_helpers import inspect, inventory, mount, require, run, safe_path

boot = importlib.import_module('recover-boot')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepare', action='store_true', help='Create candidate after interactive confirmation')
    args = p.parse_args()
    require(run('systemd-detect-virt', '--vm') != 'none', 'VM requise')
    main = Path('/mnt/ublue-main')
    top = Path('/mnt/ublue-top')
    saved, root, damaged = inspect(main)
    t = mount(top)
    require(t['fstype'] == 'btrfs' and t['fsroot'] == '/' and t['uuid'] == damaged['uuid'] and 'rw' in t['options'].split(','), 'Montage top-level incorrect')
    require(damaged['fsroot'] == '/root-interrupted', 'Test limité à root-interrupted')
    h = mount('/mnt/ublue-home')
    require(h['uuid'] == t['uuid'] and h['fsroot'] == '/home' and 'ro' in h['options'].split(','), 'Montage home en lecture seule requis')
    ref = Path('/mnt/ublue-home/julien/rpm-before-interruption.txt')
    rows = inventory(root)
    require(rows == sorted(ref.read_text().splitlines()), 'Inventaire RPM différent')
    require(not run('btrfs', 'subvolume', 'list', '-o', root), 'Sous-volumes inattendus dans la sauvegarde')
    machines = safe_path(main, 'var', 'lib', 'machines', directory=True)
    require(not list(machines.iterdir()), 'Machines non vide : traitement manuel requis')
    run('btrfs', 'subvolume', 'show', machines)
    # The interrupted root also contains the saved root itself; reject other nested subvolumes.
    nested = run('btrfs', 'subvolume', 'list', '-o', main)
    paths = [line.split(' path ', 1)[1] for line in nested.splitlines()]
    expected = {'root-interrupted/var/lib/machines', 'root-interrupted/' + str(root.relative_to(main))}
    require(set(paths) == expected, f'Sous-volumes imbriqués inattendus : {paths}')
    dest = top / 'root-recovery-auto-candidate'
    require(not os.path.lexists(dest), 'Candidat déjà présent')
    run('btrfs', 'subvolume', 'show', top / 'root')
    for name, live, efi in [('boot.tar', Path('/boot'), False), ('efi.tar', Path('/boot/efi'), True)]:
        require(mount(live)['fstype'] == ('vfat' if efi else 'ext4'), 'Partition inattendue')
        expected = boot.archive_index(saved / name, efi)
        actual = boot.tree_index(live, not efi)
        missing, extra, changed = boot.differences(expected, actual)
        boot.report(str(live), expected, actual)
        # grubenv may be changed by one-shot boot; never overwrite here.
        require(not missing and set(changed) <= ({'grub2/grubenv'} if not efi else set()), 'Fichiers boot à réparer avant préparation')
    print(f'[OK] {len(rows)} RPM identiques, machines vide, fichiers boot contrôlés')
    print('[PLAN] Création de', dest, 'sans bascule ni écriture boot/EFI')
    if not args.prepare:
        return
    require(sys.stdin.isatty() and input('Saisir PREPARE : ') == 'PREPARE', 'Confirmation refusée')
    run('btrfs', 'subvolume', 'snapshot', root, dest)
    placeholder = safe_path(dest, 'var', 'lib', 'machines', directory=True)
    require(not list(placeholder.iterdir()), 'Placeholder machines non vide')
    placeholder.rmdir()
    run('btrfs', 'subvolume', 'snapshot', machines, placeholder)
    require(run('stat', '-c', '%a %u:%g %C', machines) == run('stat', '-c', '%a %u:%g %C', placeholder), 'Métadonnées machines différentes')
    require(inventory(dest) == rows, 'Inventaire candidat différent')
    run('sync')
    print('[OK] Candidat préparé :', dest)
    print('[INFO] Racine actuelle conservée, aucune bascule effectuée.')

if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, ValueError, KeyError, IndexError) as e:
        print('[REFUS]', e, file=sys.stderr)
        sys.exit(1)
