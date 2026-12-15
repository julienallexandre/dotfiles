# Assisted NVIDIA recovery — validation status

The four existing maintenance scripts are unchanged. These standalone recovery tools are VM-only and are not installed or invoked automatically. Run them from a root-owned directory, not directly from user-writable source. The candidate tool requires the test journal and independent RPM inventory; it is not a general production recovery command.

## Observed results

- Interrupted transaction: read-only Btrfs backup, matching inventory of 1,987 RPMs, candidate preparation including empty nested machines subvolume, and normal boot after switching roots.
- Atomic Btrfs exchange: tested with nested subvolumes on an isolated filesystem and between previously validated VM roots; normal boot, Secure Boot and SELinux enforcing retained.
- Boot/EFI: full archive extraction onto isolated ext4 and FAT32 filesystems; targeted live partition restoration and subsequent boot, including initramfs, BLS and GRUB EFI executable. GNU tar preserved sampled SELinux labels, ownership and permissions.
- LUKS2: isolated Btrfs snapshot, restoration and atomic exchange on a BIOS-mode encrypted VM; SELinux enforcing.

## Limits

The Python exchange wrapper still needs its own VM execution test. It is intentionally restricted to roots with identical RPM inventories and fstab. It is not a complete recovery workflow. No automatic live boot/EFI restoration is provided. Archives are not authenticated. Full live boot/EFI reconstruction after corruption, interruption during recovery, complete encrypted-root recovery and boot with combined LUKS/UEFI/Secure Boot, and a real nonempty signed NVIDIA update remain unvalidated. Do not deploy these tools for physical-system recovery without further work.
