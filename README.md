Check one saved Discord snowflake and report its four fields.

![Checks](https://github.com/bde-labs/discord-snowflake-check/actions/workflows/checks.yml/badge.svg) Python 3.9+ · zero dependencies · MIT

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/discord-snowflake-check discord-snowflake-check samples/clean.txt
pipx install git+https://github.com/bde-labs/discord-snowflake-check
python3 -B -m discord_snowflake_check samples/clean.txt
```

```text
snowflake 4194304
timestamp_ms 1420070400001
worker 0
process 0
increment 0
```

## What it checks

The file contains one canonical decimal integer from 0 through the maximum 64-bit value, 18446744073709551615. The timestamp in milliseconds is `(n >> 22) + 1420070400000`. Worker is `(n & 0x3E0000) >> 17`, process is `(n & 0x1F000) >> 12`, and increment is `n & 0xFFF`.

## Scope and non-goals

The tool is offline. It does not look up a live ID or format a clock time. It does not check pagination, uniqueness, or gateway encoding.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
