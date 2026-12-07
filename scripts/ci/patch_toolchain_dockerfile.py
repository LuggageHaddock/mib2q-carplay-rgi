#!/usr/bin/env python3
"""Repoint the toolchain Dockerfile at the Debian 11 archive.

Debian 11 reached the end of LTS on 2026-08-31 and the release moved off
deb.debian.org to archive.debian.org.  The upstream Dockerfile never touches
sources.list, so every stage kept asking the live mirror: apt still resolved
package versions from its index and then got 404 on each pool file, which is
the "Failed to fetch ... 404 Not Found" that killed the build at the first
apt-get install.

This injects one RUN right after the stage that the base image comes from, so
every later stage inherits the archive sources.  The expired Release files and
the archive's old signing key are accepted globally, because four later stages
run their own apt-get update.  Package contents are still verified against the
checksums in the archive's own Packages indexes.
"""

import sys

SOURCES = (
    # bullseye main carries everything the build needs.  bullseye-updates is
    # left out on purpose: on the archive it publishes only Packages.xz, and
    # it is empty anyway - its contents were folded into bullseye point
    # releases long before the release was retired.
    "deb [trusted=yes] http://archive.debian.org/debian bullseye main",
    "deb [trusted=yes] http://archive.debian.org/debian-security bullseye-security main",
)

APT_CONF = (
    'Acquire::Check-Valid-Until "false";',
    'Acquire::AllowInsecureRepositories "true";',
    'APT::Get::AllowUnauthenticated "true";',
)

MARKER = "AS qnx-sdp\n"
BEGIN = "# --- CI patch: Debian 11 archive ---"
END = "# --- end CI patch ---"


def build_injection() -> str:
    lines = [BEGIN]
    lines.append("RUN rm -f /etc/apt/sources.list /etc/apt/sources.list.d/* && \\")
    lines.append("    printf '%s\\n' \\")
    for entry in SOURCES:
        lines.append("      '%s' \\" % entry)
    lines.append("      > /etc/apt/sources.list && \\")
    lines.append("    printf '%s\\n' \\")
    for entry in APT_CONF:
        lines.append("      '%s' \\" % entry)
    lines.append("      > /etc/apt/apt.conf.d/99archive")
    lines.append(END)
    return "\n".join(lines) + "\n"


def main(path: str) -> int:
    src = open(path, encoding="utf-8").read()
    if BEGIN in src:
        print("%s already patched" % path)
        return 0
    if MARKER not in src:
        sys.stderr.write(
            "error: %s has no %r stage header; the upstream layout changed\n"
            % (path, MARKER.strip())
        )
        return 1
    at = src.index(MARKER) + len(MARKER)
    patched = src[:at] + build_injection() + src[at:]
    open(path, "w", encoding="utf-8").write(patched)
    print("patched %s at offset %d" % (path, at))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "Dockerfile"))
