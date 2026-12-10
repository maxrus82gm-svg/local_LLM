param([string]$TaskRoot)
$ErrorActionPreference='Stop'
$desktop=Join-Path $PWD 'Manager_Ultra_LLM\Desktop'
$files=@(Get-ChildItem $desktop -Recurse -File -Include *.ps1)+@(Get-Item Dev_Test_manager_client/Build-Test-Manager.ps1,Dev_Test_manager_client/Start-Test-Manager.ps1)
foreach($file in $files){
    $tokens=$null;$errors=$null
    [void][Management.Automation.Language.Parser]::ParseFile($file.FullName,[ref]$tokens,[ref]$errors)
    if($errors.Count){throw 'PowerShell syntax'}
}
"PowerShell parser PASS $($files.Count)"
$js=@(Get-ChildItem $desktop -Recurse -File -Include *.js,*.cjs,*.mjs)
foreach($file in $js){& node --check $file.FullName;if($LASTEXITCODE){throw 'JS syntax'}}
"JS syntax PASS $($js.Count)"
& python -B -c "from pathlib import Path; files=list(Path('Manager_Ultra_LLM/Desktop').rglob('*.py'))+[Path('Manager_Ultra_LLM')/x for x in ('live_manager.py','windows_process.py')];[compile(p.read_bytes(),str(p),'exec') for p in files];print('Python syntax PASS',len(files))"
if($LASTEXITCODE){throw 'Python syntax'}
foreach($arch in 'amd64','arm64'){
    $binary=Join-Path $TaskRoot "assets\python-$arch\python.exe"
    $sig=Get-AuthenticodeSignature $binary
    if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation'){throw 'CPython publisher'}
    "$arch $($sig.Status) $($sig.SignerCertificate.Subject) $((Get-FileHash $binary).Hash)"
}
$os=Get-CimInstance Win32_OperatingSystem
"$($os.Caption) $($os.Version), $($os.OSArchitecture), PowerShell $($PSVersionTable.PSVersion)"
& node --version
(Get-Item 'C:\Program Files\Google\Chrome\Application\chrome.exe').VersionInfo.ProductVersion
& 'C:\Program Files\Git\usr\bin\openssl.exe' version
if($LASTEXITCODE){throw 'OpenSSL'}
