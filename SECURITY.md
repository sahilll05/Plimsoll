# Security Policy

## Supported Versions

Only the latest release on `main` is currently supported with security updates.

## Reporting a Vulnerability

If you discover a security vulnerability (for example, expression-parser injection, YAML deserialization issues, XSS in HTML reports, or browser CSP bypasses):

1. **Do not** open a public issue with exploit details.
2. Report via GitHub Private Vulnerability Reporting on `https://github.com/sahilll05/ReleaseGate/security/advisories/new` (or reach out to maintainer Sahil Powar via GitHub).
3. Include steps to reproduce, affected version/commit, and potential impact.

## Security Design Guarantees

- Policy expressions use an explicit restricted parser (never `eval`/`exec`/`pandas.eval`).
- YAML policies are parsed exclusively with `yaml.safe_load`.
- HTML and Markdown reports escape all user-derived strings.
- The core library performs zero network requests and zero telemetry.
