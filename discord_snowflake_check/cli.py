import os
import stat
import sys

USAGE = "usage: discord-snowflake-check <file>\n"
MAXIMUM = b"18446744073709551615"


def main():
    args = sys.argv[1:]
    if len(args) == 1 and args[0] in ("-h", "--help"):
        sys.stdout.write(USAGE + "Check one saved Discord snowflake.\n")
        return 0
    if (len(args) != 1 or (args[0].startswith("-") and args[0] != "-")
            or "\n" in args[0] or "\r" in args[0]):
        sys.stderr.write(USAGE)
        return 2
    try:
        if stat.S_ISLNK(os.lstat(args[0]).st_mode):
            return error("symlink")
        fd = os.open(args[0], os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            data = os.read(fd, 65)
        finally:
            os.close(fd)
    except OSError:
        return error("unreadable")
    if len(data) > 64:
        return error("too-large")
    if data.endswith(b"\n"):
        data = data[:-1]
    if not data:
        return error("bad-shape")
    if any(byte < 48 or byte > 57 for byte in data):
        return error("bad-char")
    if len(data) > 1 and data[0] == 48:
        return error("bad-shape")
    if len(data) > 20 or (len(data) == 20 and data > MAXIMUM):
        return error("too-big")
    n = int(data)
    sys.stdout.write("snowflake {}\ntimestamp_ms {}\nworker {}\nprocess {}\nincrement {}\n".format(
        data.decode("ascii"), (n >> 22) + 1420070400000,
        (n & 0x3E0000) >> 17, (n & 0x1F000) >> 12, n & 0xFFF))
    return 0


def error(code):
    sys.stdout.write("error " + code + "\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
