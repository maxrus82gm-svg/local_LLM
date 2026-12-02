# Dev Test Manager Client

Permanent isolated development/testing workspace. Manager first; Client reserved for later.
Manager/Desktop is a byte-for-byte Git subtree snapshot of Manager_Ultra_LLM/Desktop at source commit 64c88236a9777ad2fd5cca3f242b11e71df911fa (196). The canonical source remains Manager_Ultra_LLM/Desktop for existing CI; each new test candidate must refresh this snapshot and SOURCE.json together. Do not merge unrelated GPT_2_local changes into main just to distribute a test candidate.

Windows x64: run Build-Test-Manager.ps1 then Start-Test-Manager.ps1. The build uses the upstream digest-pinned Electron archive and writes only into a new version-specific local runtime directory. The original package ZIP is retained; the unpacked dev runtime receives a minimal, separate bootstrap and distinct package identity. The dev launcher sets an isolated Electron userData/sessionData path before loading the unchanged Manager source. Local runtime/profile data are ignored by Git. The launcher never provisions a production Manager connection or creates/overwrites an existing shortcut. No server ports are opened by this default UI. Live Manager connection and model actions require separate approval. Never copy production configuration, history, credentials or runtime into this folder.

CI source and desktop QA succeeded for the source pin; the local dev overlay, build, GUI and isolation are not accepted until verified separately.
