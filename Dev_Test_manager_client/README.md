# Dev Test Manager Client

The default scripts build the current canonical Manager_Ultra_LLM/Desktop and the standalone Manager runtime together. The same ZIP is exercised in CI and locally, without rewriting the entry point after hashing. Build with Windows PowerShell or pwsh and a build-host Python 3.12+ on PATH. The packaged application needs neither a separate Python nor Node. Colibri and models are selected explicitly in Settings.

Run Build-Test-Manager.ps1 and then Start-Test-Manager.ps1 on Windows x64. For repeatable tests supply a new -OutputDirectory when building, the same -BuildDirectory when starting and a separate -ProfileDirectory under the task scratch. Optional -ElectronArchive and -PythonArchive accept locally cached official ZIPs with pinned digests. Preserve build.json, the ZIP hash and SHA256SUMS.txt. Never publish the runtime or a private profile. Closing the window leaves a started core running. Reopen the same profile and stop it explicitly before retiring the test build.

## Historical build 196

The options -Legacy196 select the original frozen Manager/Desktop and SOURCE.json pin below. They preserve the old test environment. Current builds use a single source tree to avoid shipping an obsolete UI or a different core.

Only the historical version uses a dev overlay. Never copy production configuration, history, credentials or runtime into this folder.

CI source and desktop QA succeeded for the source pin; the local dev overlay, build, GUI and isolation are not accepted until verified separately.
