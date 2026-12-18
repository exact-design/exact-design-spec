# Security and evidence handling

Compiled bundles are evidence artifacts, not ordinary build output. They can contain:

- short-lived Figma MCP asset URLs;
- Figma node names, copy, screenshots, and reference code;
- local filesystem paths and MCP request identifiers;
- implementation screenshots and product-state fixtures.

`collect` and `compile` write a `.gitignore` containing `*` into their output directories (an existing `.gitignore` there is left alone), so `git add .` in your own repository does not pick the evidence up. This repository's `.gitignore` also covers `demo-output/`, raw MCP response names and report directories. Keep evidence in access-controlled storage and do not attach it to public issues or CI logs.

The Figma token is read from `~/.figma-token` or `FIGMA_TOKEN` and sent only to `api.figma.com`. Create it with the least privilege that works: the `file_content:read` scope is enough for `collect`. A token file that holds other services' secrets is refused rather than guessed at.

Run `vendor-assets` promptly, then treat the resulting files and hashes according to the source Figma file's confidentiality. A SHA-256 hash proves byte identity; it does not grant redistribution rights.

The harness rejects bundle paths that are absolute or escape their artifact root, including symlink escapes. Asset vendoring accepts only canonical HTTPS Figma MCP asset URLs, revalidates redirects, limits bytes, and checks common image signatures and active SVG content. These controls reduce the attack surface but do not make arbitrary JSON or image files trustworthy; use OS-level isolation for untrusted bundles.

Report suspected vulnerabilities privately to the repository owner. Do not include proprietary Figma evidence in the report.
