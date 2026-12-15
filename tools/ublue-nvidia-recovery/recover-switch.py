#!/usr/bin/env python3
"""VM-only exchange of two independently validated Btrfs roots."""
import argparse
import ctypes
import os
from pathlib import Path
import sys
from recovery_helpers import mount, require, run, inventory


def exchange(top, candidate):
    libc = ctypes.CDLL(None, use_errno=True)
    fn = libc.renameat2
    fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    fn.restype = ctypes.c_int
    fd = os.open(top, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if fn(fd, b'root', fd, os.fsencode(candidate), 2):
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error))
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate', choices=['root-recovery-auto-candidate','root-before-auto-switch'], required=True)
    p.add_argument('--current-id', type=int, required=True)
    p.add_argument('--candidate-id', type=int, required=True)
    p.add_argument('--apply', action='store_true')
    a = p.parse_args()
    require(os.geteuid() == 0, 'Root required')
    require(run('systemd-detect-virt', '--vm') != 'none', 'VM required')
    top = Path('/mnt/ublue-top')
    require(top.resolve() == top, 'Invalid top-level path')
    rescue, t = mount('/'), mount(top)
    require(rescue['fsroot'] == '/root-ublue-rescue' and rescue['fstype'] == t['fstype'] == 'btrfs', 'Dedicated rescue required')
    require(t['fsroot'] == '/' and t['uuid'] and t['uuid'] == rescue['uuid'] and 'rw' in t['options'].split(','), 'Invalid top-level mount')
    require(a.current_id != a.candidate_id, 'Distinct IDs required')
    def rootid(path):
        require(path.is_dir() and not path.is_symlink() and path.stat().st_ino == 256, 'Not a Btrfs subvolume root')
        require(run('btrfs','property','get','-ts',path,'ro') == 'ro=false', 'Read-only root')
        return int(run('btrfs','inspect-internal','rootid',path))
    def check():
        require(rootid(top/'root') == a.current_id and rootid(top/a.candidate) == a.candidate_id, 'Root IDs changed; inspect before retrying')
    check()
    require(inventory(top/'root') == inventory(top/a.candidate), 'RPM inventories differ; manual review required')
    require((top/'root/etc/fstab').read_bytes() == (top/a.candidate/'etc/fstab').read_bytes(), 'fstab differs')
    print(f'[PLAN] root {a.current_id} <-> {a.candidate} {a.candidate_id}')
    print('[INFO] Only independently validated roots; no boot/EFI modification.')
    if not a.apply:
        return
    require(sys.stdin.isatty() and input('Type SWITCH: ') == 'SWITCH', 'Confirmation refused')
    check()
    exchange(top, a.candidate)
    run('btrfs','filesystem','sync',top)
    require(rootid(top/'root') == a.candidate_id and rootid(top/a.candidate) == a.current_id, 'Post-exchange IDs unexpected')
    print('[OK] Exchange synchronized; previous root retained. Reboot manually.')

if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, ValueError, KeyError) as e:
        print('[REFUSED]', e, file=sys.stderr)
        print('Inspect actual subvolume IDs before retrying; exchange may already have occurred.', file=sys.stderr)
        sys.exit(1)
