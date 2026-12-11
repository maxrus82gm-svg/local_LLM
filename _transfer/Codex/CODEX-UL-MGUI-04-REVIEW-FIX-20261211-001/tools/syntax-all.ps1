New-Item -ItemType Directory -Force Test/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ci-extra,$env:TEMP,$env:APPDATA,$env:LOCALAPPDATA | Out-Null
git rev-parse HEAD
node --version
foreach ($file in (Get-ChildItem Manager_Ultra_LLM/Desktop -Recurse -File -Include *.cjs,*.js)) {
  node --check $file.FullName
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
