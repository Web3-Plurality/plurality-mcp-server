# [1.8.0](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.7.0...v1.8.0) (2026-12-23)


### Bug Fixes

* **tools:** page reads while processing, clearer errors, owner in access list ([2f1c8e3](https://github.com/Web3-Plurality/plurality-mcp-server/commit/2f1c8e339a44334d4bb8225df2c22e047b0835c2))


### Features

* **mcp:** server instructions, "Start here" tool hints, system prompt in README ([aef2501](https://github.com/Web3-Plurality/plurality-mcp-server/commit/aef2501607b1553282b4ce6b54c4448a19232d31))
* prepare mcp server for submission to claude and chatgpt directory ([f0e96b8](https://github.com/Web3-Plurality/plurality-mcp-server/commit/f0e96b8e31da607b969633895bd83f1bece25346))
* **tools:** remove save_conversation, shorter bucket list, guidance for empty accounts ([7af7598](https://github.com/Web3-Plurality/plurality-mcp-server/commit/7af7598339af45fe272c40edffcd3dfdead57832))

# [1.7.0](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.6.0...v1.7.0) (2026-12-19)


### Features

* **tools:** version numbers, large edits via backend, reads while processing ([9946d30](https://github.com/Web3-Plurality/plurality-mcp-server/commit/9946d304bd9a5a92169e548adf2fda97e18fe38d))

# [1.6.0](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.5.3...v1.6.0) (2026-12-08)


### Features

* **server:** add unauthenticated /health endpoint and improve tools docs + save metadata handling ([7363737](https://github.com/Web3-Plurality/plurality-mcp-server/commit/73637378221ac54f8b1958a7c47b333ffb705195))

## [1.5.3](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.5.2...v1.5.3) (2026-12-06)


### Bug Fixes

* **copy_context:** report the new context id ([5ce5cf3](https://github.com/Web3-Plurality/plurality-mcp-server/commit/5ce5cf31d3d43a4f6cd531f162fd6aeb81f098b4))

## [1.5.2](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.5.1...v1.5.2) (2026-08-30)


### Bug Fixes

* use GITHUB_TOKEN instead of GHCR_TOKEN PAT for GHCR publish workflows ([a3bc6d7](https://github.com/Web3-Plurality/plurality-mcp-server/commit/a3bc6d76a13a96bc16f1afca6bcf7f1402fc68ea))
* **workflows:** open version-bump pr on release, pin actions, and emit release version ([1c0aca9](https://github.com/Web3-Plurality/plurality-mcp-server/commit/1c0aca90b73939f3113410fb1372ca29e93e247b))

## [1.5.1](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.5.0...v1.5.1) (2026-06-09)


### Bug Fixes

* **tools:** clarify language limits of semantic search and recommend manual retrieval for non-english queries ([b2e5933](https://github.com/Web3-Plurality/plurality-mcp-server/commit/b2e59333daa4eb5125f05ce9a0a60ec7b9ab5ee7))

# [1.5.0](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.4.1...v1.5.0) (2026-06-06)


### Features

* **tools:** replace tools module with expanded, robust memory-management mcp tools ([866d562](https://github.com/Web3-Plurality/plurality-mcp-server/commit/866d56265fbee9f89c0a4cd5dad293ea4e704d47))

## [1.4.1](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.4.0...v1.4.1) (2026-05-13)


### Bug Fixes

* **tools:** fallback to file upload when saving large raw text memories ([8f6f726](https://github.com/Web3-Plurality/plurality-mcp-server/commit/8f6f726aac7c748b96734f8cddb20e21d331594d))

# [1.4.0](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.3.1...v1.4.0) (2026-04-30)


### Features

* **auth:** add personal access token (pat) support and docs ([528966d](https://github.com/Web3-Plurality/plurality-mcp-server/commit/528966d27b0f0215b667311b4e77adbbe452a1d6))

## [1.3.1](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.3.0...v1.3.1) (2026-04-28)


### Bug Fixes

* **hydra:** accept `offline` scope alias for Perplexity MCP ([e6ea0ee](https://github.com/Web3-Plurality/plurality-mcp-server/commit/e6ea0eef385dac94f9ed860d1b8ff6e3e229dd8e))

# [1.3.0](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.2.0...v1.3.0) (2026-04-18)


### Features

* **tools:** accept optional title when saving memories and conversations ([e2cbfa3](https://github.com/Web3-Plurality/plurality-mcp-server/commit/e2cbfa3c80b1058952f0281f949a2bb8d125e4ab))

# [1.2.0](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.1.3...v1.2.0) (2026-03-10)


### Features

* **tools:** adds owned/shared bucket info and editability flag ([346c957](https://github.com/Web3-Plurality/plurality-mcp-server/commit/346c957e53a07f495c7f8217e5e33ca855e11e29))

## [1.1.3](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.1.2...v1.1.3) (2026-02-24)


### Bug Fixes

* **app:** adds http logging and drops transport security ([733ff5c](https://github.com/Web3-Plurality/plurality-mcp-server/commit/733ff5cf6cb354718881a1566b479846f90e49da))

## [1.1.2](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.1.1...v1.1.2) (2026-02-24)


### Bug Fixes

* **mcp:** disable dns rebinding protection ([3211d8b](https://github.com/Web3-Plurality/plurality-mcp-server/commit/3211d8bcc45c374e9a00e89a680e12fadf1a3470))

## [1.1.1](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.1.0...v1.1.1) (2026-02-22)


### Bug Fixes

* **auth:** prewarm jwks cache on startup ([0f6dc9f](https://github.com/Web3-Plurality/plurality-mcp-server/commit/0f6dc9f302442065047224eee4a0e7bca6d3acd0))

# [1.1.0](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.0.4...v1.1.0) (2026-02-22)


### Features

* **mcp:** route oauth via backend and add memory tools ([7a3870b](https://github.com/Web3-Plurality/plurality-mcp-server/commit/7a3870bc0b680f9a3601b3ebc6dba3f5e1f74d72))

## [1.0.4](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.0.3...v1.0.4) (2026-02-20)


### Bug Fixes

* **server:** add transport security and container-friendly settings to mcp app ([69f408d](https://github.com/Web3-Plurality/plurality-mcp-server/commit/69f408d4452a60a88498477a5fcc695c73dbebd0))

## [1.0.3](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.0.2...v1.0.3) (2026-02-19)


### Bug Fixes

* **release:** separate docker build into prepare and publish ([bb601fa](https://github.com/Web3-Plurality/plurality-mcp-server/commit/bb601fae01bed8233c60abc909ff970483ab377d))

## [1.0.2](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.0.1...v1.0.2) (2026-02-19)


### Bug Fixes

* **workflows:** adds disk cleanup before docker steps ([714f033](https://github.com/Web3-Plurality/plurality-mcp-server/commit/714f033b3d110ee867f38be0439254f6461828a5))

## [1.0.1](https://github.com/Web3-Plurality/plurality-mcp-server/compare/v1.0.0...v1.0.1) (2026-02-19)


### Bug Fixes

* **dockerfile:** includes readme when copying deps ([f6ea2a5](https://github.com/Web3-Plurality/plurality-mcp-server/commit/f6ea2a515ef332a55027e67546a9a5fdcc16fdac))

# 1.0.0 (2026-02-19)


### Features

* add Authntication in mcp ([b181cdf](https://github.com/Web3-Plurality/plurality-mcp-server/commit/b181cdfd2bacdcae48d314086bfcb42ab869ed67))
* change the postion of function ([f26d993](https://github.com/Web3-Plurality/plurality-mcp-server/commit/f26d993614cab462a55b6c07d7aa2ac1988158da))
* **ghcr:** add semantic-release and manual promote workflows ([75310b4](https://github.com/Web3-Plurality/plurality-mcp-server/commit/75310b41285b757474ddab4006c57d1e0096a58e))
* **mcp:** scaffold packaged mcp server with hydra/traefik infra ([1b6dc71](https://github.com/Web3-Plurality/plurality-mcp-server/commit/1b6dc718b165b242731feb3e959ff130a91cf9e9))
