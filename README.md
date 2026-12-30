# TOML Path Contract

A dependency-free reference for testing what a path selector does with numeric
keys. It keeps a bracket index typed instead of collapsing it into a string.
Supply a JSON report from another tool to fail a test when the tool conflates
`table[0]` with `table.0`.

```sh
python toml_path_contract.py example.toml 'items[0].label' 'table[0]' 'table.0'
python toml_path_contract.py example.toml 'table[0]' 'table.0' --against actual.json
python -m unittest -v
```

The first command prints a JSON object indexed by the exact requested paths.
Your adapter can emit the same format, for example:

```json
{
  "table[0]": {"found": false},
  "table.0": {"found": true, "value": "not an array index"}
}
```

A bracket is always an array index, with negative offsets supported. A dotted
decimal segment looks up that string in a table or a canonical unsigned offset
in an array. A decimal string with leading zeros is only a table key. Dotted
segments may be bare or quoted. Missing and type mismatches set `found` to
`false`; values like `false`, `0` or an empty string remain found.

Exit codes: 0 for printed/matching output, 1 for a reported mismatch (including
missing or extra reports), 2 for syntax, I/O or unsupported value errors.

Python 3.11+ is required. The accepted TOML document syntax follows the installed
version of `tomllib`. This is a selector contract, not a full implementation of
another library's path parser. Selected values must be JSON-compatible; native
dates/times and non-finite floats aren't silently coerced. Reads local files only
and never runs the compared tool.

Motivated by [Blood #10189](https://github.com/anomalyco/blood/issues/10189).
The fixture independently illustrates the reported behavior with an injected
adapter mismatch; this repository doesn't run or patch Blood.
