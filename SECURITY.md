# Security and evidence handling

Compiled bundles are evidence artifacts, not ordinary build output. They can contain:

- short-lived Figma MCP asset URLs;
- Figma node names, copy, screenshots, and reference code;
- local filesystem paths and MCP request identifiers;
- implementation screenshots and product-state fixtures.

`collect` and `compile` write a `.gitignore` containing `*` into their output directories, so `git add .` in your own repository does not pick the evidence up. An existing `.gitignore` there is never changed, and none is written when the output directory is itself the root of a git repository; in both cases the tool warns on stderr if the output is not ignored. This repository's `.gitignore` also covers `demo-output/`, raw MCP response names and report directories. Keep evidence in access-controlled storage and do not attach it to public issues or CI logs.

The Figma token is read from `~/.figma-token`, the file named with `--token-file`, or the `FIGMA_TOKEN` environment variable, and sent only to `api.figma.com`. Create it with the least privilege that works: the `file_content:read` scope is enough for `collect`.

- A token file may hold the bare token or a `FIGMA_TOKEN` / `FIGMA_..._TOKEN` assignment. In a file shared with other services, such as a `.env`, only that line is used and the others are ignored.
- A file with other assignments and no Figma entry is refused, because picking one would send another service's secret to Figma.
- Error messages never quote the file or the token.
- A response body that contains the token is not written to disk, and the collection manifest is scrubbed of it.

Run `vendor-assets` promptly, then treat the resulting files and hashes according to the source Figma file's confidentiality. A SHA-256 hash proves byte identity; it does not grant redistribution rights.

The tool rejects bundle paths that are absolute or escape their artifact root, including symlink escapes. The same holds for what it writes: if anything it is about to write in an output directory is a symlink to somewhere outside it, `collect`, `compile` and the exports refuse before writing. Rendered PNGs and MCP screenshots get a header check (signature, IHDR chunk, dimensions); their pixels are not decoded on the extract path. Asset vendoring accepts only canonical HTTPS Figma MCP asset URLs, revalidates redirects, limits bytes, and checks common image signatures and active SVG content. These controls reduce the attack surface but do not make arbitrary JSON or image files trustworthy; use OS-level isolation for untrusted bundles.

Report suspected vulnerabilities through [GitHub private vulnerability reporting](https://github.com/exact-design/exact-design-spec/security/advisories/new). Do not include proprietary Figma evidence in the report.
