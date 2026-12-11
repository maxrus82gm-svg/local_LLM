param([int]$WindowPid,[int]$CorePid)
$ErrorActionPreference='Stop'
$processes=Get-CimInstance Win32_Process
$ids=@($WindowPid,$CorePid)
do {
    $children=@($processes|Where-Object { $_.ParentProcessId -in $ids -and $_.ProcessId -notin $ids })
    $ids+=@($children|ForEach-Object ProcessId)
} while ($children.Count)
$measurements=@(foreach($pidValue in $ids) {
    $process=Get-Process -Id $pidValue -ErrorAction SilentlyContinue
    if($process){[pscustomobject]@{pid=$pidValue;name=$process.ProcessName;cpu_s=$process.CPU;working_set=$process.WorkingSet64;private_bytes=$process.PrivateMemorySize64;window=($process.MainWindowHandle -ne 0)}}
})
[pscustomobject]@{utc=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds();processes=$measurements}|ConvertTo-Json -Compress -Depth 4
