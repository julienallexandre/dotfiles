# Universal Blue NVIDIA — manual recovery

## Scope and limitations

On 2026-12-15, a disposable Fedora Workstation 45 VM was forcibly powered off during a real initial RPM transaction. The interrupted RPM database contained mixed glibc and libzstd versions and a partially installed kernel. The dedicated rescue environment booted with Secure Boot and SELinux Enforcing. A writable snapshot of the saved root was used to restore the previous system without restoring a hypervisor snapshot. The restored system booted, DNF5 check passed, and rescue hashes matched.

This is a record of the tested VM procedure, not an automatic recovery command or a universal runbook. The test used unencrypted Btrfs, separate ext4 `/boot` and FAT EFI, an empty nested `var/lib/machines` subvolume and a separate `home` subvolume. Boot/EFI archives were readable and compared successfully apart from GRUB environment metadata; full re-extraction was not needed or tested. Do not copy VM device names onto physical hardware. A physical LUKS rescue boot and return to normal operation were validated on 2026-12-15, including unchanged rescue file hashes, signed NVIDIA modules and a clean DNF5 check. Full recovery on encrypted physical hardware remains unvalidated. Keep independent backups, boot media and local console access.

## 1. Boot the dedicated rescue environment

Select the dedicated rescue BLS entry in GRUB. If the main system is known to be safe and running normally, `sudo grub2-reboot ublue-rescue` schedules a one-time rescue boot. Do not rely on an interrupted system booting normally or on automatic fallback after power loss.

```bash
uname -r
findmnt -no SOURCE /
mokutil --sb-state
getenforce
lsblk -f
sudo btrfs subvolume list /
```

Confirm the root is `root-ublue-rescue`, not the damaged main root. If rescue cannot boot, use trusted recovery media and obtain expert assistance before writing to disk.

## 2. Inspect the interrupted root read-only

In the tested VM, `/dev/vda3` was the Btrfs filesystem. Determine the actual device first. On encrypted hardware the unlocked mapping is required instead; do not use the example device blindly.

```bash
sudo mkdir -p /mnt/ublue-main /mnt/ublue-home
sudo mount -o ro,subvol=root /dev/vda3 /mnt/ublue-main
sudo mount -o ro,subvol=home /dev/vda3 /mnt/ublue-home
findmnt /mnt/ublue-main
sudo cat /mnt/ublue-main/var/lib/ublue-nvidia/incomplete
sudo ls -lah /mnt/ublue-main/var/lib/ublue-nvidia/
```

Identify the exact journal directory from the marker. In the following examples replace `avant-EXAMPLE` with the actual directory name after checking it. Do not remove the marker or run an update to bypass it.

```bash
SAVE=/mnt/ublue-main/var/lib/ublue-nvidia/avant-EXAMPLE
sudo btrfs property get -ts "$SAVE/root" ro
sudo tar -tf "$SAVE/boot.tar" >/dev/null
sudo tar -tf "$SAVE/efi.tar" >/dev/null
sudo cat "$SAVE/default-kernel"
sudo rpm --root /mnt/ublue-main -q kernel-core kmod-nvidia nvidia-driver glibc zstd libzstd
sudo rpm --root "$SAVE/root" -q kernel-core kmod-nvidia nvidia-driver glibc zstd libzstd
```

The saved root must be read-only and archives must be readable. Compare the full RPM inventory with a pre-transaction inventory if available. Archive readability alone does not establish complete integrity.

## 3. Prepare a recovered root without deleting the original

The following records the tested layout only. Before changing anything, identify every nested subvolume and its required data, validate free space, and ensure the boot and EFI files match the saved root. Stop on any unexpected output or failure. Do not execute this section unattended.

```bash
sudo mkdir -p /mnt/ublue-top
sudo mount -o rw,subvolid=5 /dev/vda3 /mnt/ublue-top
sudo btrfs subvolume list /mnt/ublue-top
sudo btrfs subvolume get-default /mnt/ublue-top
```

The tested filesystem used default subvolume ID 5 and `subvol=root` in fstab and normal BLS entries. The destination names below must not already exist. Create a writable snapshot of the verified saved root (replace the example journal name):

```bash
sudo btrfs subvolume snapshot /mnt/ublue-top/root/var/lib/ublue-nvidia/avant-EXAMPLE/root /mnt/ublue-top/root-restored
sudo btrfs property get -ts /mnt/ublue-top/root-restored ro
sudo rpm --root /mnt/ublue-top/root-restored -qa --qf '%{NAME}-%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n' | sort
sudo cat /mnt/ublue-top/root-restored/etc/fstab
```

Btrfs snapshots do not recursively include nested subvolumes. In the test, `var/lib/machines` was empty and its original subvolume was snapshotted into the restored root after removing the empty placeholder with `rmdir`. Do not assume this holds on other systems. Preserve nested subvolume data and SELinux labels as appropriate.

## 4. Check boot and EFI before switching roots

Ensure the correct separate boot and EFI partitions are mounted. In the tested case:

```bash
sudo tar -df "$SAVE/boot.tar" -C /boot
sudo tar -df "$SAVE/efi.tar" -C /boot/efi
sudo sh -c 'grep -H "^options" /boot/loader/entries/*.conf'
sudo grubby --default-kernel
```

`tar -d` compares archived entries but does not detect additional files. Review extra files, GRUB environment changes, expected kernel/initramfs and rescue hashes separately. If boot contents do not match the saved root, stop: full boot/EFI restoration needs a separately reviewed procedure. Do not blindly extract archives over a live boot partition.

## 5. Switch roots (tested VM layout only)

Once the restored root and boot configuration are independently verified, unmount the read-only damaged-root mount. Preserve the interrupted root and journal rather than deleting them. Confirm neither destination exists before renaming.

```bash
sudo umount /mnt/ublue-main
sudo mv -T /mnt/ublue-top/root /mnt/ublue-top/root-interrupted
sudo mv -T /mnt/ublue-top/root-restored /mnt/ublue-top/root
sudo btrfs subvolume list /mnt/ublue-top
sudo btrfs property get -ts /mnt/ublue-top/root ro
sudo sync
```

If either rename fails, do not reboot until the root path is corrected. Confirm the normal entry uses `subvol=root` and the rescue entry uses `subvol=root-ublue-rescue`. The original journal remains under `root-interrupted`; the restored root predates the marker. Do not delete the original root or backups as part of this procedure.

## 6. Validate after normal boot

```bash
uname -r
findmnt -no SOURCE /
sudo btrfs subvolume show /
mokutil --sb-state
getenforce
rpm -q kernel-core kmod-nvidia nvidia-driver glibc zstd libzstd
sudo dnf5 check
sudo dnf5 offline status
systemctl --failed
```

Compare the RPM inventory, version locks and rescue hashes against pre-transaction records. For an already-installed NVIDIA system, also check `nvidia-smi` and `update-ublue-nvidia --verify`. The initial-install test restored a system without NVIDIA, so that last hardware check was not applicable. A known VM `mcelog.service` failure was present before and after the test. Investigate unexpected failures rather than ignoring them.
